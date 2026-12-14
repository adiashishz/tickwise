"""OpenAI via the official SDK's Responses API (required for tool calling on current models)."""

import json

import openai

from .base import (
    AssistantTurn, Entry, LLMClient, LLMError, LLMNotConfigured, ToolCall, ToolResults, ToolSpec,
    UserText,
)

DEFAULT_MODEL = 'gpt-6.2-astra'


def to_input(conversation: list[Entry], replay) -> list:
    """Neutral conversation -> Responses API `input` items."""
    out = []
    for e in conversation:
        if isinstance(e, UserText):
            out.append({'role': 'user', 'content': e.text})
        elif isinstance(e, AssistantTurn):
            raw = replay(e)
            if raw is not None:
                out.extend(raw)  # the model's own output items (reasoning, function_call, message)
            elif e.text:
                out.append({'role': 'assistant', 'content': e.text})
        elif isinstance(e, ToolResults):
            out.extend({'type': 'function_call_output', 'call_id': r.call_id, 'output': r.content}
                       for r in e.results)
    return out


def to_tools(tools: list[ToolSpec]) -> list[dict]:
    return [{'type': 'function', 'name': t.name, 'description': t.description, 'parameters': t.parameters}
            for t in tools]


class OpenAILLM(LLMClient):
    provider = 'openai'

    def __init__(self, model: str | None = None):
        self.model = model or DEFAULT_MODEL
        try:
            self.client = openai.OpenAI()  # reads OPENAI_API_KEY
        except openai.OpenAIError as e:
            raise LLMNotConfigured('Set OPENAI_API_KEY in .env to use OpenAI.') from e

    def complete(self, system, conversation, tools):
        try:
            resp = self.client.responses.create(
                model=self.model, instructions=system,
                input=to_input(conversation, self._raw_for_me), tools=to_tools(tools),
            )
        except openai.AuthenticationError as e:
            raise LLMError('OpenAI rejected the API key.') from e
        except openai.RateLimitError as e:
            raise LLMError('OpenAI rate limit reached; try again shortly.') from e
        except openai.APIStatusError as e:
            raise LLMError(f'OpenAI API error {e.status_code}: {e.message}') from e
        except openai.APIConnectionError as e:
            raise LLMError('Could not reach the OpenAI API.') from e
        except openai.OpenAIError as e:
            raise LLMError(f'OpenAI request failed: {e}') from e

        calls, refused = [], False
        for item in resp.output:
            if item.type == 'function_call':
                calls.append(ToolCall(item.call_id, item.name, json.loads(item.arguments or '{}')))
            elif item.type == 'message':
                refused = refused or any(getattr(c, 'type', '') == 'refusal' for c in item.content)

        if calls:
            stop = 'tool_calls'
        elif refused:
            stop = 'refused'
        elif resp.status == 'incomplete':
            stop = 'truncated'
        else:
            stop = 'done'
        return AssistantTurn(text=resp.output_text or '', tool_calls=calls, stop=stop,
                             raw=list(resp.output), provider=self.provider)
