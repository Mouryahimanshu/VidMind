import json
import os
import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from agents import Corpus, workflow
from test_app import button


def select(a,label,value):
    next(w for w in a.selectbox if w.label==label).set_value(value).run()
    assert not a.exception, a.exception


class StudioTests(unittest.TestCase):
    def test_graph(self):
        sources=[dict(name='a',rows=[(0,'vector search'),(9,'deep learning')]),
                 dict(name='b',rows=[(45,'search keywords')])]
        c=Corpus(sources)
        self.assertEqual(len(c.retrieve(['search'],2,True)),2)
        def invoke(replies):
            answers=iter(replies)
            return workflow(c,lambda i,d:next(answers),'Advanced','English',3,[]).invoke({'q':'search','task':'Auto'})
        out=invoke(['Compare','[]','NO','["search"]','YES','Search [1] and [3]','PASS'])
        self.assertTrue(out['retry'])
        self.assertTrue(out['result'])
        self.assertIsNone(invoke(['Tutor','[]','NO','[]','NO'])['result'])
        self.assertIsNone(invoke(['Tutor','[]','YES','Example [200]'])['result'])
        self.assertIsNone(invoke(['Tutor','[]','YES','Example [1]','FAIL'])['result'])

    def test_compare_missing_evidence(self):
        c = Corpus([dict(name='first', rows=[(0, 'abcdef')]),
                    dict(name='other', rows=[(0, 'xyz')])])
        requests = []
        responses = iter(['[]', 'YES.', 'Found [1]', 'PASS with errors'])
        def call(instructions, payload):
            requests.append(payload)
            return next(responses)
        out = workflow(c, call, 'Advanced', 'English', 2, []).invoke({'q':'abcdef','task':'Compare'})
        self.assertEqual(out['hits'], [0])
        self.assertEqual(requests[2]['lectures_without_retrieved_evidence'], [2])
        self.assertIsNone(out['result'])

    def test_auto_compare_requires_two(self):
        corpus = Corpus([dict(name='only', rows=[(0, 'retrieval')])])
        graph = workflow(corpus, lambda *_: 'Compare', 'Advanced', 'English', 2, [])
        with self.assertRaisesRegex(ValueError, 'second lecture'):
            graph.invoke({'task':'Auto','q':'Compare the lectures'})

    @patch.dict(os.environ,GROQ_API_KEY='fake',VIDMIND_PROVIDER='Groq')
    def test_studio(self):
        a=AppTest.from_file('app.py',default_timeout=25).run()
        select(a,'Workspace','Research studio')
        select(a,'Add a source','Text transcript')
        next(w for w in a.text_input if w.label=='Lecture title').set_value('Lecture 2')
        next(w for w in a.text_area if w.label=='Lecture text').set_value('Retrieval methods include keyword search.')
        button(a,'Add to collection')
        self.assertEqual(len(a.session_state['collection']),2)
        next(w for w in a.text_area if w.label=='Question or focus').set_value('retrieval').run()
        button(a,'Search only')
        self.assertTrue(a.session_state['run_result']['hits'])
        for task,data in [('Graph',[{'from':'AI','to':'text','relation':'produces','source':1}]),
                          ('Cards',[{'front':'What is AI?','back':'Example','source':1}]),
                          ('Quiz',[{'question':'Pick','answer':0,'options':list('abcd'),'explanation':'ok','source':1}])]:
            select(a,'Agent',task)
            next(w for w in a.text_area if w.label=='Question or focus').set_value('').run()
            with patch('providers.Tutor.complete',side_effect=[json.dumps(data),'PASS']):
                button(a,'Run workflow')
                self.assertFalse(a.error,[x.value for x in a.error])
                self.assertEqual(a.session_state['run_result']['result'],data)
        button(a,'Grade quiz')
        self.assertEqual(len(a.session_state['scores']),1)
