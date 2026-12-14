"""Claude via the official Anthropic SDK (Messages API, manual tool loop)."""

import anthropic

from .base import (
    AssistantTurn, Entry, LLMClient, LLMError, LLMNotConfigured, ToolCall, ToolResults, ToolSpec, UserText,
)

DEFAULT_MODEL = 'claude-opus-5-5'
MAX_TOKENS = 16000
# Models that accept server-side refusal fallbacks (fallbacks="default").
FALLBACK_MODELS = {'claude-opus-5-5', 'claude-opus-5', 'claude-fable-5-2', 'claude-fable-5-1', 'claude-sonnet-5-5'}


def to_messages(conversation: list[Entry], replay) -> list[dict]:
    """Neutral conversation -> Anthropic `messages`."""
    out = []
    for e in conversation:
        if isinstance(e, UserText):
            out.append({'role': 'user', 'content': e.text})
        elif isinstance(e, AssistantTurn):
            # Claude's own content blocks (thinking, text, tool_use) go back unchanged.
            out.append({'role': 'assistant', 'content': replay(e) or e.text})
        elif isinstance(e, ToolResults):
            # All results for one turn go back in a SINGLE user message.
            out.append({'role': 'user', 'content': [
                {'type': 'tool_result', 'tool_use_id': r.call_id, 'content': r.content,
                 **({'is_error': True} if r.is_error else {})}
                for r in e.results
            ]})
    return out


def to_tools(tools: list[ToolSpec]) -> list[dict]:
    return [{'name': t.name, 'description': t.description, 'input_schema': t.parameters} for t in tools]


class AnthropicLLM(LLMClient):
    provider = 'anthropic'

    def __init__(self, model: str | None = None):
        self.model = model or DEFAULT_MODEL
        # Zero-arg client: reads ANTHROPIC_API_KEY (from .env) or an `ant auth login` profile.
        try:
            self.client = anthropic.Anthropic()
        except Exception as e:
            raise LLMNotConfigured('Set ANTHROPIC_API_KEY in .env (or run `ant auth login`) to use Claude.') from e

    def complete(self, system, conversation, tools):
        messages = to_messages(conversation, self._raw_for_me)
        extra = {}
        if self.model in FALLBACK_MODELS:
            # If a safety classifier declines, the API retries on a fallback model in the same call.
            extra = {'betas': ['server-side-fallback-2026-07-01'], 'fallbacks': 'default'}
        try:
            while True:
                resp = self.client.beta.messages.create(
                    model=self.model, max_tokens=MAX_TOKENS, system=system,
                    tools=to_tools(tools), messages=messages, **extra,
                )
                if resp.stop_reason != 'pause_turn':
                    break
                messages.append({'role': 'assistant', 'content': resp.content})
        except anthropic.AuthenticationError as e:
            raise LLMError(f'Anthropic rejected the API key: {e.message}') from e
        except anthropic.RateLimitError as e:
            raise LLMError('Anthropic rate limit reached; try again shortly.') from e
        except anthropic.APIStatusError as e:
            raise LLMError(f'Anthropic API error {e.status_code}: {e.message}') from e
        except anthropic.APIConnectionError as e:
            raise LLMError('Could not reach the Anthropic API.') from e
        except Exception as e:  # e.g. no key or sign-in found when the request is built
            raise LLMError(f'Anthropic request failed: {type(e).__name__}: {e}') from e

        text = ''.join(b.text for b in resp.content if b.type == 'text')
        calls = [ToolCall(b.id, b.name, dict(b.input)) for b in resp.content if b.type == 'tool_use']
        stop = {
            'tool_use': 'tool_calls', 'refusal': 'refused', 'max_tokens': 'truncated',
        }.get(resp.stop_reason, 'done')
        return AssistantTurn(text=text, tool_calls=calls, stop=stop, raw=resp.content, provider=self.provider)
