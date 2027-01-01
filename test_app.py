import unittest
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from engine import video_id, passages, stamp, Index, parse_quiz


def button(app, text):
    next(b for b in app.button if b.label == text).click().run()
    assert not app.exception, app.exception


def open_sample():
    """The production UI starts empty. Load the fixture through the real paste form."""
    from sample import SAMPLE
    app = AppTest.from_file('app.py', default_timeout=25).run()
    next(r for r in app.radio if r.label == 'Source').set_value('Paste text').run()
    text = '\n'.join(f'{i:02}:00 {line}' for i, line in enumerate(SAMPLE))
    app.text_area(key="text_standalone").set_value(text)
    button(app, "Open lecture")
    assert len(app.session_state['index'].docs) == len(SAMPLE)
    return app


class Tests(unittest.TestCase):
    def test_index(self):
        for path in ('youtu.be/pSVk-5WemQ0?t=2','youtube.com/shorts/pSVk-5WemQ0',
                     'https://www.youtube.com/watch?v=pSVk-5WemQ0&list=test'):
            self.assertEqual(video_id(path),'pSVk-5WemQ0')
        with self.assertRaises(ValueError):
            video_id('https://bad.example/watch?v=pSVk-5WemQ0')
        docs = passages([(0, 'linear'), (4, 'regression'), (49.9,'gradient descent')])
        self.assertEqual(docs, [(0,'linear regression'), (49.9,'gradient descent')])
        self.assertEqual(Index(docs).search('gradient')[0], 1)
        self.assertEqual(stamp(3661), '1:01:01')
        with self.assertRaises(ValueError):
            parse_quiz('[{}]', [0])

    @patch.dict('os.environ', VIDMIND_PROVIDER='Groq', GROQ_API_KEY='')
    def test_local(self):
        a = open_sample()
        a.chat_input[0].set_value('hybrid retrieval').run()
        self.assertEqual(a.session_state['turns'][0]['hits'][0], 5)
        button(a,'Collect key excerpts')
        self.assertIn('Generative', a.session_state['notes'])
        button(a,'Create quiz')
        for x in a.text_input:
            if x.label=='Missing word':
                x.set_value(a.session_state['quiz'][int(x.key.split('_')[-1])]['answer'])
        a.run()
        button(a,'Check answers')
        self.assertEqual(a.metric[0].value,'5 / 5')
        button(a,'Try again')
        a.text_area[0].set_value('Attention helps models use context.').run()
        button(a,'Open lecture')
        self.assertFalse(a.session_state['turns'])
        self.assertFalse(a.session_state['quiz'])
        self.assertFalse(a.session_state['notes'])
        with patch('engine.fetch', return_value=('Hindi', [(42,'यह एक उदाहरण है')])):
            next(r for r in a.radio if r.label == 'Source').set_value('YouTube').run()
            next(w for w in a.text_input if w.label == 'Video URL or ID').set_value('pSVk-5WemQ0')
            button(a,'Fetch video and transcript')
            self.assertEqual(a.session_state['index'].docs[0][0],42)
        with patch('engine.fetch',side_effect=ValueError('No captions')):
            button(a,'Fetch video and transcript')
            self.assertTrue(a.error)
            self.assertEqual(a.session_state['index'].docs[0][0],42)

    @patch.dict('os.environ', VIDMIND_PROVIDER='Groq', GROQ_API_KEY='fake')
    def test_ai(self):
        with patch('providers.Tutor.complete',return_value='From the lecture [1]') as mock:
            a = open_sample()
            a.chat_input[0].set_value('How does RAG work?').run()
            self.assertEqual(a.session_state['turns'][0]['a'],'From the lecture [1]')
            button(a,'Generate notes')
            mock.return_value='[{"question":"Choose","options":["a","b","c","d"],"answer":0,"source":1,"explanation":"Reason"}]'
            button(a,'Create quiz')
            next(r for r in a.radio if r.label == 'Choose one').set_value('a').run()
            button(a,'Check answers')
            self.assertEqual(a.metric[0].value,'1 / 1')
            mock.side_effect=TimeoutError()
            a.chat_input[0].set_value('retrieval').run()
            self.assertTrue(a.session_state['turns'][-1]['excerpts'])
