"""LangGraph study workflow. Each run is bound to the active Streamlit session."""
import json
import re
from typing import TypedDict
from collections import defaultdict
import numpy as np
from langgraph.graph import StateGraph, START, END
from rank_bm25 import BM25Okapi
from engine import Index, parse_quiz

def tokens(text):
    return re.findall(r'[\w\u0900-\u097f]+', text.casefold())


def structured(text):
    return json.loads(re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}$', '', text.strip()))


def semantic(rows, encoder):
    """Merge adjacent caption windows until topic change, time or size cap."""
    if len(rows) < 2:
        return rows
    vectors = encoder.encode([x for _, x in rows], normalize_embeddings=True)
    out = [rows[0]]
    for j, (t, text) in enumerate(rows[1:], 1):
        start, previous = out[-1]
        if (vectors[j-1] @ vectors[j] >= .46 and len(previous)+len(text)<600
                and (t is None or (start is not None and t-start < 65))):
            out[-1] = (start, previous+' '+text)
        else:
            out.append((t, text))
    return out


class Corpus:
    def __init__(self, sources, encoder=None, reranker=None):
        self.docs, self.origin, self.groups = [], [], []
        self.sources = sources
        for i, source in enumerate(sources):
            rows = semantic(source['rows'], encoder) if encoder else source['rows']
            self.groups.append(list(range(len(self.docs),len(self.docs)+len(rows))))
            self.docs.extend(rows)
            self.origin.extend([i]*len(rows))
        self.idx = Index(self.docs, encoder)
        self.bm = BM25Okapi([tokens(x) or ['_'] for _,x in self.docs])
        self.reranker = reranker

    def retrieve(self, queries, k, compare=False):
        fused = defaultdict(float)
        for q in queries:
            terms = tokens(q)
            bm = self.bm.get_scores(terms)
            candidates = [int(i) for i in np.argsort(-bm) if any(t in self.bm.doc_freqs[i] for t in terms)]
            for ranks in (candidates, self.idx.search(q, 30)):
                for rank, i in enumerate(ranks[:30]):
                    fused[i] += 1/(60+rank+1)
        if not fused:
            return []
        best = sorted(fused, key=fused.get, reverse=True)[:24]
        if self.reranker is not None:
            scores = self.reranker.predict([(queries[0], self.docs[i][1]) for i in best])
            best = [best[int(i)] for i in np.argsort(-np.asarray(scores).reshape(-1))]
        selected = []
        if compare:
            for group in self.groups:
                matches = [i for i in best if i in group]
                if matches:
                    selected.append(matches[0])
        # MMR penalizes near-duplicate passages in the candidate list.
        matrix = self.idx.matrix
        while best and len(selected)<k:
            choices = [i for i in best if i not in selected]
            if not choices:
                break
            def utility(i):
                similarity = (matrix[i] @ matrix[selected].T).max() if selected else 0
                return .7/(1+best.index(i)*.12)-.3*similarity
            selected.append(max(choices, key=utility))
        return selected

    def sample(self):
        n = 18//len(self.groups)
        return [g[i] for g in self.groups for i in np.linspace(0,len(g)-1,min(n,len(g)),dtype=int)]


class State(TypedDict, total=False):
    q: str
    task: str
    queries: list
    hits: list
    retry: bool
    good: bool
    result: object
    trace: list
    status: str


TASKS = {
    'Tutor':'Explain the requested concept with examples found in the evidence.',
    'Compare':'Compare each source in a Markdown table. Attribute each claim. Mark lectures without retrieved evidence as gaps. Never infer their contents.',
    'Notes':'Prepare structured revision notes grouped by topic with definitions and review questions.',
    'Quiz':'Return ONLY JSON array of up to 5 objects with question, options (4 distinct strings), answer (zero-based integer), explanation, source (integer passage ID).',
    'Cards':'Return ONLY JSON array of up to 8 objects with front, back (strings) and source (integer passage ID).',
    'Graph':'Return ONLY JSON array of up to 12 relationships with from, relation, to (short strings) and source (integer passage ID).',
    'Visual':'Explain the supplied frame description and contextualize it using the transcript. Distinguish visual observations from speech.'
}


def workflow(corpus, call, style, language, k, history, visual=''):
    def context(ids):
        return [{'id':i+1, 'lecture': corpus.origin[i]+1, 'text':corpus.docs[i][1]} for i in ids]

    def route(s):
        task = s['task']
        if task=='Auto':
            task = call('Classify this request. Return just one word: Tutor, Compare, Notes, Quiz, Cards, Graph, Visual.',s['q']).strip()
            if task not in TASKS:
                task='Tutor'
        if task=='Compare' and len(corpus.groups)<2:
            raise ValueError('Add a second lecture under Sources.')
        if task=='Visual' and not visual:
            raise ValueError('Use the Media panel to describe a frame first.')
        return dict(task=task, trace=['Router → '+task], retry=False)

    def retrieve(s):
        if s['task'] in ('Notes','Quiz','Cards','Graph') and not s['q'].strip():
            return dict(hits=corpus.sample(),trace=s['trace']+['Sample across sources'],queries=[])
        prompt = ('Write two alternative search queries, including a translation into the caption language if useful. '
                  'Resolve follow-ups using history. Return only a JSON array of strings.')
        if s['retry']:
            prompt += ' Broaden the terms and avoid previous alternatives.'
        raw = call(prompt,dict(question=s['q'], history=history, prior=s.get('queries',[]),
                               sample=[corpus.docs[g[0]][1][:90] for g in corpus.groups]))
        try:
            alt = structured(raw)
        except ValueError:
            alt = []
        queries = [s['q'] or 'main ideas'] + ([x[:300] for x in alt if isinstance(x,str)][:2] if isinstance(alt,list) else [])
        hits = corpus.retrieve(queries,k,s['task']=='Compare')
        return dict(hits=hits, queries=queries, trace=s['trace']+['Rewrite + retrieve' if s['retry'] else 'Multi-query retrieval'])

    def grade(s):
        good = not s['queries'] or bool(s['task']=='Visual' and visual)
        if not good and s['hits']:
            grade = call('Is there useful evidence for the question? Return YES or NO only.',
                         dict(q=s['q'], history=history, evidence=context(s['hits'])))
            good = grade.strip().upper().rstrip('.!') == 'YES'
        return dict(good=good, trace=s['trace']+['Evidence check'])

    def compose(s):
        task = s['task']
        data=dict(request=s['q'], history=history, evidence=context(s['hits']))
        if task=='Compare':
            covered = {corpus.origin[i] for i in s['hits']}
            data['lectures_without_retrieved_evidence'] = [
                i+1 for i in range(len(corpus.groups)) if i not in covered]
        if task=='Visual':
            data['frame']=visual
        raw=call(TASKS[task] + ' Write in '+language+'. Style: '+style+
                 '. Use only supplied evidence. History is for resolving references only. '
                 'For prose cite passage IDs as [1], [2] etc. Cite frame observations as [Frame]. Do not invent IDs.', data)
        result=raw
        if task=='Quiz':
            result=parse_quiz(raw,s['hits'])
        if task in ('Cards','Graph'):
            fields=('front','back') if task=='Cards' else ('from','relation','to')
            result=structured(raw)
            if not isinstance(result,list) or not result or len(result)>20:
                raise ValueError('Invalid list')
            for row in result:
                if not (isinstance(row,dict) and all(isinstance(row.get(f),str) and row[f] for f in fields)
                        and type(row.get('source')) is int and row['source']-1 in s['hits']):
                    raise ValueError('Invalid source')
        return dict(result=result,trace=s['trace']+[task+' agent'])

    def verify(s):
        answer=s['result']
        if isinstance(answer,str):
            refs={int(x)-1 for x in re.findall(r'\[(\d+)\]',answer)}
            if refs-set(s['hits']) or not (refs or (s['task']=='Visual' and '[Frame]' in answer)):
                return dict(result=None,status='Missing or invalid citations. Inspect retrieved passages.',trace=s['trace']+['Citation rejection'])
        verdict=call('Check factual claims and citation alignment against evidence. For a quiz check correct answers, not distractors. Return only PASS or FAIL.',
                     dict(answer=answer,evidence=context(s['hits']),frame=visual if s['task']=='Visual' else ''))
        passed=verdict.strip().upper().rstrip('.!') == 'PASS'
        return dict(result=answer if passed else None, status='Passed model review' if passed else 'Model review flagged unsupported content. Inspect sources.',
                    trace=s['trace']+['Verification'])

    graph=StateGraph(State)
    for name,fn in [('route',route),('retrieve',retrieve),('grade',grade),('compose',compose),('verify',verify)]:
        graph.add_node(name,fn)
    graph.add_node('rewrite',lambda s:dict(retry=True))
    graph.add_node('abstain',lambda s:dict(result=None,status='Insufficient evidence after one retry.'))
    graph.add_edge(START,'route')
    graph.add_edge('route','retrieve')
    graph.add_edge('retrieve','grade')
    graph.add_conditional_edges('grade', lambda s:'compose' if s['good'] else ('abstain' if s['retry'] else 'rewrite'))
    graph.add_edge('rewrite','retrieve')
    graph.add_edge('compose','verify')
    graph.add_edge('verify',END)
    graph.add_edge('abstain',END)
    return graph.compile()
