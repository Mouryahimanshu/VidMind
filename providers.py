"""Small, stateless adapters for VidMind. Never send a key to a user-supplied URL."""
from base64 import b64encode
from dataclasses import dataclass, field
import os
import re

import httpx


@dataclass(frozen=True)
class Provider:
    prefix: str
    models: tuple[str, ...]
    key_alias: str = ''
    vision: str = ''
    speech: str = ''

    def key(self):
        for name in (self.prefix + '_API_KEY', self.key_alias):
            if name and (value := os.getenv(name, '').strip()):
                return value
        return ''

    def choices(self):
        custom = os.getenv(self.prefix + '_MODEL', '').strip()
        return list(dict.fromkeys(([custom] if custom else []) + list(self.models)))


PROVIDERS = {
    'Groq': Provider('GROQ', ('openai/gpt-oss-120b', 'openai/gpt-oss-20b', 'qwen/qwen3.8-27b'),
                     vision='qwen/qwen3.8-27b', speech='whisper-large-v3'),
    'OpenAI': Provider('OPENAI', ('gpt-5.4-mini', 'gpt-5.4'),
                       speech='gpt-transcribe'),
    'Claude': Provider('ANTHROPIC', ('claude-haiku-5-5', 'claude-sonnet-5-6', 'claude-opus-5-6'),
                       key_alias='CLAUDE_API_KEY'),
    'Gemini': Provider('GEMINI', ('gemini-3.5-flash-lite', 'gemini-3.8-flash', 'gemini-3.6-flash'),
                       key_alias='GOOGLE_API_KEY'),
    'Grok': Provider('XAI', ('grok-4.3', 'grok-4.7'), key_alias='GROK_API_KEY'),
}


def default_provider():
    wanted = os.getenv('VIDMIND_PROVIDER', '').strip().casefold()
    for name, spec in PROVIDERS.items():
        if wanted in (name.casefold(), spec.prefix.casefold()):
            return name
    return next((name for name, spec in PROVIDERS.items() if spec.key()), 'Groq')


class ProviderError(Exception):
    """Safe for display. Do not include HTTP bodies, prompts, URLs or credentials."""


def _post(url, headers, **kwargs):
    try:
        response = httpx.post(url, headers=headers, timeout=httpx.Timeout(90, connect=10),
                              follow_redirects=False, **kwargs)
    except httpx.TimeoutException:
        raise ProviderError('Request timed out. Try a shorter input or a faster model.') from None
    except (httpx.HTTPError, ValueError, OSError):
        raise ProviderError('Connection failed. Check your network, proxy and API key format.') from None
    if not response.is_success:
        status = response.status_code
        if status in (401, 403):
            reason = 'Check the API key and model access for this provider.'
        elif status == 429:
            reason = 'Rate limit or quota reached. Check usage and wait before retrying.'
        elif status == 402:
            reason = 'Check the API billing balance.'
        elif status in (400, 404, 422):
            reason = 'Check the model ID, API key, input length and supported media.'
        elif status == 413:
            reason = 'Use a smaller file or shorter input.'
        else:
            reason = 'Service unavailable. Try again later.'
        raise ProviderError(f'HTTP {status}. {reason}')
    try:
        obj = response.json()
        if isinstance(obj, dict):
            return obj
    except ValueError:
        pass
    raise ProviderError('Invalid service response. Try again later.')


def _answer(provider, obj):
    """Read only finished assistant text, ignoring reasoning and tool blocks."""
    try:
        if provider in ('OpenAI', 'Grok'):
            if obj.get('status', 'completed') != 'completed':
                raise ProviderError('Generation did not finish. Try a shorter request.')
            texts = [part['text'] for message in obj['output'] if message.get('type') == 'message'
                     for part in message['content'] if part.get('type') == 'output_text']
        elif provider == 'Claude':
            if obj.get('stop_reason') in ('max_tokens', 'refusal', 'model_context_window_exceeded'):
                raise ProviderError('Generation stopped. Try a shorter or different request.')
            texts = [part['text'] for part in obj['content'] if part.get('type') == 'text']
        elif provider == 'Gemini':
            candidate = obj['candidates'][0]
            if candidate.get('finishReason', 'STOP') != 'STOP':
                raise ProviderError('Generation stopped. Try a shorter or different request.')
            texts = [p['text'] for p in candidate['content']['parts'] if 'text' in p and not p.get('thought')]
        else:
            choice = obj['choices'][0]
            if choice.get('finish_reason') not in ('stop', None):
                raise ProviderError('Generation stopped. Try a shorter or different request.')
            texts = [choice['message']['content']]
        answer = ''.join(texts).strip()
        if answer:
            return answer
    except (KeyError, TypeError, AttributeError, IndexError):
        pass
    raise ProviderError('No usable text returned. Check the model or rephrase the request.')


def _model(value):
    value = value.strip()
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.:/-]{0,179}', value) or '..' in value:
        raise ProviderError('Enter a valid model ID for this provider.')
    return value


@dataclass(frozen=True)
class Tutor:
    provider: str
    key: str = field(repr=False)
    model: str

    def __post_init__(self):
        if self.provider not in PROVIDERS or not self.key.strip():
            raise ProviderError('Select a provider and enter its API key.')

    @property
    def label(self):
        return f'{self.provider} · {self.model}'

    def complete(self, system, prompt, *, image=None, model=None):
        name = self.provider
        model = _model(self.model if model is None else model)
        headers = {'Authorization': 'Bearer ' + self.key}
        if image:
            mime, data = image
            if mime not in ('image/jpeg', 'image/png') or not data:
                raise ProviderError('Use a JPEG or PNG frame.')
            encoded = b64encode(data).decode('ascii')
            url = f'data:{mime};base64,{encoded}'

        if name in ('OpenAI', 'Grok'):
            endpoint = ('https://api.openai.com/v1/responses' if name == 'OpenAI'
                        else 'https://api.grok.com/v1/responses')
            parts = [{'type': 'input_text', 'text': prompt}]
            if image:
                parts.append({'type': 'input_image', 'image_url': url})
            body = dict(model=model, store=False, input=[
                dict(role='system', content=system), dict(role='user', content=parts)])
        elif name == 'Claude':
            endpoint = 'https://api.anthropic.com/v1/messages'
            headers = {'x-api-key': self.key, 'anthropic-version': '2023-06-01'}
            parts = []
            if image:
                parts.append(dict(type='image', source=dict(type='base64', media_type=mime, data=encoded)))
            parts.append(dict(type='text', text=prompt))
            body = dict(model=model, system=system, max_tokens=4096,
                        messages=[dict(role='user', content=parts)])
        elif name == 'Gemini':
            model = model.removeprefix('models/')
            if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]*', model):
                raise ProviderError('Enter a Gemini model ID without a URL or path.')
            endpoint = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
            headers = {'x-goog-api-key': self.key}
            parts = [{'text': prompt}]
            if image:
                parts.append(dict(inlineData=dict(mimeType=mime, data=encoded)))
            body = dict(systemInstruction=dict(parts=[dict(text=system)]),
                        contents=[dict(role='user', parts=parts)])
        else:
            endpoint = 'https://api.groq.com/openai/v1/chat/completions'
            content = prompt
            if image:
                content = [dict(type='text', text=prompt), dict(type='image_url', image_url=dict(url=url))]
            body = dict(model=model, messages=[dict(role='system', content=system),
                                               dict(role='user', content=content)])
        return _answer(name, _post(endpoint, headers, json=body))

    def transcribe(self, model, filename, data):
        endpoints = {'Groq': 'https://api.groq.com/openai/v1/audio/transcriptions',
                     'OpenAI': 'https://api.openai.com/v1/audio/transcriptions'}
        if self.provider not in endpoints:
            raise ProviderError('Select Groq or OpenAI to transcribe audio in VidMind.')
        if not 0 < len(data) <= 20_000_000:
            raise ProviderError('Choose a nonempty audio clip up to 20 MB.')
        response = _post(endpoints[self.provider], {'Authorization': 'Bearer ' + self.key},
                         data={'model': _model(model)}, files={'file': (filename, data)})
        text = response.get('text')
        if not isinstance(text, str) or not text.strip():
            raise ProviderError('No speech returned. Check your file and speech model.')
        return text.strip()
