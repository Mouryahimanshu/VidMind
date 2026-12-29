"""Offline contract tests. All API keys and responses are synthetic."""
import json
import os
import unittest
from unittest.mock import patch

import httpx
from streamlit.testing.v1 import AppTest

from providers import PROVIDERS, Tutor, ProviderError, default_provider
from test_app import button
from test_studio import select


HOSTS = {'Groq': 'api.groq.com', 'OpenAI': 'api.openai.com', 'Claude': 'api.anthropic.com',
         'Gemini': 'generativelanguage.googleapis.com', 'Grok': 'api.grok.com'}
KEYS = {spec.prefix + '_API_KEY': 'test-' + name for name, spec in PROVIDERS.items()}
EMPTY = {k: '' for k in [*KEYS, 'CLAUDE_API_KEY', 'GOOGLE_API_KEY', 'GROK_API_KEY', 'VIDMIND_PROVIDER']}
EMPTY.update({spec.prefix + '_MODEL': '' for spec in PROVIDERS.values()})


def response(name, text):
    if name == 'Groq':
        return {'choices': [{'message': {'content': text, 'reasoning': 'ignore'}, 'finish_reason': 'stop'}]}
    if name in ('OpenAI', 'Grok'):
        return {'status': 'completed', 'output': [
            {'type': 'reasoning'}, {'type': 'message', 'content': [{'type': 'output_text', 'text': text}]}]}
    if name == 'Claude':
        return {'content': [{'type': 'thinking', 'thinking': 'ignore'}, {'type': 'text', 'text': text}]}
    return {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [
        {'thought': True, 'text': 'ignore'}, {'text': text}]}}]}


def tutor(name):
    return Tutor(name, 'test-' + name, PROVIDERS[name].models[0])


class AdapterTests(unittest.TestCase):
    @patch.dict(os.environ, EMPTY)
    def test_settings(self):
        self.assertEqual(default_provider(), 'Groq')
        os.environ.update(GOOGLE_API_KEY='test', GEMINI_MODEL='models/custom')
        self.assertEqual(default_provider(), 'Gemini')
        self.assertEqual(PROVIDERS['Gemini'].choices()[0], 'models/custom')
        os.environ.update(GEMINI_API_KEY='primary', VIDMIND_PROVIDER='xai')
        self.assertEqual(PROVIDERS['Gemini'].key(), 'primary')
        self.assertEqual(default_provider(), 'Grok')

    @patch('httpx.post')
    def test_text_and_slides(self, post):
        for name in HOSTS:
            for image in [None, ('image/png', b'abc')]:
                with self.subTest(provider=name, slide=bool(image)):
                    client = tutor(name)
                    post.return_value = httpx.Response(200, json=response(name, ' नमस्ते [2] '))
                    answer = client.complete('Rules', 'Question', image=image)
                    self.assertEqual(answer, 'नमस्ते [2]')
                    args, kwargs = post.call_args
                    self.assertEqual(httpx.URL(args[0]).host, HOSTS[name])
                    self.assertFalse(kwargs['follow_redirects'])
                    body = kwargs['json']
                    self.assertIn('Rules', str(body))
                    self.assertIn('Question', str(body))
                    self.assertIn(client.model, str(body) + args[0])
                    self.assertNotIn(client.key, repr(client) + str(body) + args[0])
                    headers = kwargs['headers']
                    if name == 'Gemini':
                        self.assertEqual(headers, {'x-goog-api-key': client.key})
                        self.assertTrue(args[0].endswith(':generateContent'))
                        if image:
                            self.assertEqual(body['contents'][0]['parts'][1]['inlineData']['data'], 'YWJj')
                    elif name == 'Claude':
                        self.assertEqual(headers['x-api-key'], client.key)
                        self.assertEqual(headers['anthropic-version'], '2023-06-01')
                        self.assertEqual(body['system'], 'Rules')
                        if image:
                            self.assertEqual(body['messages'][0]['content'][0]['source']['data'], 'YWJj')
                    else:
                        self.assertEqual(headers, {'Authorization': 'Bearer ' + client.key})
                        if name == 'Groq':
                            self.assertTrue(args[0].endswith('/chat/completions'))
                            if image:
                                self.assertIn('image_url', body['messages'][1]['content'][1])
                        else:
                            self.assertTrue(args[0].endswith('/responses'))
                            self.assertFalse(body['store'])
                            if image:
                                self.assertEqual(body['input'][1]['content'][1]['type'], 'input_image')
                    self.assertEqual('YWJj' in str(body), bool(image))

    @patch('httpx.post')
    def test_errors_are_safe(self, post):
        for code in [302, 400, 401, 403, 404, 413, 429, 503]:
            post.return_value = httpx.Response(code, text='test-Gemini')
            with self.assertRaisesRegex(ProviderError, str(code)) as raised:
                tutor('Gemini').complete('system', 'private question')
            self.assertNotIn('test-Gemini', str(raised.exception))
        post.side_effect = httpx.ReadTimeout('private question')
        with self.assertRaisesRegex(ProviderError, 'timed out'):
            tutor('Grok').complete('system', 'private question')
        self.assertEqual(post.call_count, 9)

    @patch('httpx.post')
    def test_empty_and_incomplete(self, post):
        for name in HOSTS:
            for data in [response(name, ' '), {}, {'status': 'incomplete'}]:
                post.return_value = httpx.Response(200, json=data)
                with self.assertRaises(ProviderError):
                    tutor(name).complete('system', 'question')
        post.return_value = httpx.Response(200, text='not JSON')
        with self.assertRaises(ProviderError):
            tutor('OpenAI').complete('system', 'question')

    @patch('httpx.post')
    def test_model_validation(self, post):
        for bad in ('', '../wrong', 'x?key=abc', 'https://example.com', 'a/b'):
            with self.assertRaises(ProviderError):
                tutor('Gemini').complete('system', 'question', model=bad)
        post.assert_not_called()

    @patch('httpx.post')
    def test_audio(self, post):
        post.return_value = httpx.Response(200, json={'text': 'test speech'})
        for name in ('Groq', 'OpenAI'):
            client = tutor(name)
            self.assertEqual(client.transcribe(PROVIDERS[name].speech, 'clip.wav', b'wav'), 'test speech')
            self.assertEqual(httpx.URL(post.call_args.args[0]).host, HOSTS[name])
            self.assertEqual(post.call_args.kwargs['files']['file'], ('clip.wav', b'wav'))
        for name in ('Claude', 'Gemini', 'Grok'):
            with self.assertRaises(ProviderError):
                tutor(name).transcribe('invalid', 'clip.wav', b'wav')
        self.assertEqual(post.call_count, 2)


@patch.dict(os.environ, EMPTY)
class InterfaceTests(unittest.TestCase):
    @patch('httpx.post')
    def test_manual_key_and_local(self, post):
        a = AppTest.from_file('app.py', default_timeout=20).run()
        select(a, 'AI provider', 'OpenAI')
        self.assertTrue(a.toggle[0].disabled)
        next(x for x in a.text_input if x.label == 'OpenAI API key').set_value('test-OpenAI').run()
        post.return_value = httpx.Response(200, json=response('OpenAI', 'OK'))
        button(a, 'Test connection')
        self.assertTrue(a.success)
        self.assertNotIn('passages', str(post.call_args.kwargs['json']))
        select(a, 'AI provider', 'Grok')
        self.assertTrue(a.toggle[0].disabled)
        button(a, 'How does RAG work?')
        self.assertEqual(post.call_count, 1)
        self.assertEqual(a.session_state['turns'][0]['origin'], 'Local')

    @patch.dict(os.environ, KEYS)
    @patch('httpx.post')
    def test_both_studios_every_provider(self, post):
        a = AppTest.from_file('app.py', default_timeout=20).run()
        quiz = [dict(question='Choose', options=list('abcd'), answer=0, explanation='Why', source=1)]
        for name, host in HOSTS.items():
            with self.subTest(provider=name):
                select(a, 'AI provider', name)
                post.reset_mock()
                post.side_effect = [httpx.Response(200, json=response(name, msg)) for msg in
                                    ['private-' + name + ' [1]', 'Review [1]', json.dumps(quiz),
                                     'research-' + name + ' [1]', 'PASS']]
                a.chat_input[0].set_value('Explain generative AI').run()
                self.assertEqual(a.session_state['turns'][-1]['a'], 'private-' + name + ' [1]')
                button(a, 'Generate notes')
                self.assertEqual(a.session_state['notes'], 'Review [1]')
                button(a, 'Create quiz')
                self.assertEqual(a.session_state['quiz_origin'], tutor(name).label)
                select(a, 'Workspace', 'Research studio')
                select(a, 'Agent', 'Notes')
                button(a, 'Run workflow')
                self.assertFalse(a.error, [x.value for x in a.error])
                run = a.session_state['run_result']
                self.assertEqual(run['result'], 'research-' + name + ' [1]')
                self.assertEqual(run['calls'], 2)
                self.assertEqual(post.call_count, 5)
                for call in post.call_args_list:
                    self.assertEqual(httpx.URL(call.args[0]).host, host)
                    self.assertIn('test-' + name, str(call.kwargs['headers']))
                    for other in HOSTS.keys() - {name}:
                        self.assertNotIn('private-' + other, str(call.kwargs['json']))
                        self.assertNotIn('research-' + other, str(call.kwargs['json']))
                select(a, 'Workspace', 'Lecture studio')

    @patch.dict(os.environ, KEYS)
    @patch('httpx.post')
    def test_quota_falls_back_to_local(self, post):
        post.return_value = httpx.Response(429, text='test-Gemini')
        a = AppTest.from_file('app.py', default_timeout=20).run()
        select(a, 'AI provider', 'Gemini')
        button(a, 'Explain hybrid retrieval')
        turn = a.session_state['turns'][-1]
        self.assertTrue(turn['excerpts'])
        self.assertIn('429', turn['failure'])
        self.assertNotIn('test-Gemini', turn['failure'])
        post.assert_called_once()
