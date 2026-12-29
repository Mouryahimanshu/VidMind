"""Small, deterministic retrieval check for the built-in sample. No model or network."""
from agents import Corpus
from sample import SAMPLE

CASES = [
    ('How does RAG work?', 3),
    ('Why keep timestamps?', 4),
    ('Explain hybrid retrieval', 6),
    ('What do embeddings represent?', 5),
    ('How can we evaluate retrieval?', 7),
    ('What should happen if evidence is missing?', 8),
    ('Does the lecture discuss quantum computers?', None),
    ('What is the capital of France?', None),
    ('Who won the World Cup?', None),
]


def evaluate():
    corpus = Corpus([dict(name='Sample', rows=[(None, line) for line in SAMPLE])])
    for name, search in [('Lecture', lambda q: corpus.idx.search(q, 5)),
                         ('Research', lambda q: corpus.retrieve([q], 5))]:
        print(name)
        first = top5 = unmatched = answered = absent = 0
        for question, expected in CASES:
            hits = [i + 1 for i in search(question)]
            if expected is None:
                absent += 1
                unmatched += int(not hits)
            else:
                answered += 1
                first += int(hits[:1] == [expected])
                top5 += int(expected in hits)
            print(f'  {question}  expected={expected}  retrieved={hits}')
        print(f'Hit@1 {first}/{answered}  Hit@5 {top5}/{answered}  '
              f'No hits on out-of-scope queries {unmatched}/{absent}')


if __name__ == '__main__':
    evaluate()
