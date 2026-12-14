"""Gemini via the official google-genai SDK's Interactions API, in stateless mode
(store=False: we send the full history each time, like the other providers)."""

import os

from google import genai

from .base import (
    AssistantTurn, Entry, LLMClient, LLMError, LLMNotConfigured, ToolCall, ToolResults, ToolSpec,
    UserText,
)

DEFAULT_MODEL = 'gemini-3.5-flash-lite'  # stable; Google's suggested default for new projects
INPUT_STEP_TYPES = {'user_input', 'function_result', 'system_input'}


def to_steps(conversation: list[Entry], replay) -> list[dict]:
    """Neutral conversation -> Interactions API `input` steps."""
    out = []
    for e in conversation:
        if isinstance(e, UserText):
            out.append({'type': 'user_input', 'content': [{'type': 'text', 'text': e.text}]})
        elif isinstance(e, AssistantTurn):
            raw = replay(e)
            if raw is not None:
                out.extend(raw)  # the model's own steps (thoughts, function_call, model_output)
            elif e.text:
                out.append({'type': 'model_output', 'content': [{'type': 'text', 'text': e.text}]})
        elif isinstance(e, ToolResults):
            out.extend({'type': 'function_result', 'call_id': r.call_id, 'name': r.name,
                        'result': r.content, **({'is_error': True} if r.is_error else {})}
                       for r in e.results)
    return out


def to_tools(tools: list[ToolSpec]) -> list[dict]:
    return [{'type': 'function', 'name': t.name, 'description': t.description, 'parameters': t.parameters}
            for t in tools]


class GeminiLLM(LLMClient):
    provider = 'gemini'

    def __init__(self, model: str | None = None):
        self.model = model or DEFAULT_MODEL
        if not (os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY')):
            raise LLMNotConfigured('Set GEMINI_API_KEY in .env to use Gemini.')
        self.client = genai.Client()  # reads GEMINI_API_KEY

    def complete(self, system, conversation, tools):
        try:
            inter = self.client.interactions.create(
                model=self.model, input=to_steps(conversation, self._raw_for_me),
                tools=to_tools(tools), system_instruction=system, store=False,
            )
        except Exception as e:  # the SDK raises several error types; surface them as one
            raise LLMError(f'Gemini API error: {type(e).__name__}: {e}') from e

        if inter.status == 'failed':
            raise LLMError(f'Gemini could not complete the request: {inter.errors}')

        # Keep only what the model produced this time: the steps after the last input step.
        # (Works whether or not the response echoes the input history back.)
        steps = list(inter.steps or [])
        last_input = max((i for i, s in enumerate(steps) if s.type in INPUT_STEP_TYPES), default=-1)
        new_steps = steps[last_input + 1:]
        calls = [ToolCall(s.id, s.name, dict(s.arguments or {})) for s in new_steps if s.type == 'function_call']
        if calls:
            stop = 'tool_calls'
        elif inter.status == 'incomplete':
            stop = 'truncated'
        else:
            stop = 'done'
        raw = [s.model_dump(mode='json', by_alias=True, exclude_none=True) for s in new_steps]
        return AssistantTurn(text=inter.output_text or '', tool_calls=calls, stop=stop,
                             raw=raw, provider=self.provider)
