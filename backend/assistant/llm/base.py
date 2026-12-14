"""Provider-neutral pieces of an LLM conversation with tools.

The chat logic (assistant/agent.py) only ever sees these types. Each provider adapter
(anthropic_llm.py, openai_llm.py, gemini_llm.py) translates them to and from its own
SDK's format, so switching provider never touches the business logic.

A conversation is a list of entries, in order:
    UserText       a question from the person
    AssistantTurn  what the model said: text and/or tool calls
    ToolResults    what our tools returned for those calls
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class ToolSpec:
    """A tool the model may call. `parameters` is a JSON Schema object."""
    name: str
    description: str
    parameters: dict


@dataclass(frozen=True)
class ToolCall:
    id: str  # the provider's ID for this call; results are matched back by it
    name: str
    args: dict[str, Any]


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    name: str
    content: str  # JSON text
    is_error: bool = False


@dataclass(frozen=True)
class UserText:
    text: str


@dataclass
class AssistantTurn:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    # tool_calls: run the tools and call again; done: final answer;
    # refused: the provider declined; truncated: hit the output limit
    stop: Literal['tool_calls', 'done', 'refused', 'truncated'] = 'done'
    # The provider's own response items, replayed unchanged on the next call to the SAME
    # provider. Some providers require this (e.g. Claude's thinking blocks, OpenAI's
    # reasoning items). None for turns that came from elsewhere (e.g. earlier chat history).
    raw: Any = None
    provider: str = ''


@dataclass(frozen=True)
class ToolResults:
    results: list[ToolResult]


Entry = UserText | AssistantTurn | ToolResults


class LLMError(Exception):
    """Any provider failure (bad key, rate limit, network, bad request), in one type."""


class LLMNotConfigured(LLMError):
    """The chosen provider has no API key or SDK set up."""


class LLMClient(ABC):
    provider: str
    model: str

    @abstractmethod
    def complete(self, system: str, conversation: list[Entry], tools: list[ToolSpec]) -> AssistantTurn:
        """Send the whole conversation; return the model's next turn."""

    def _raw_for_me(self, turn: AssistantTurn):
        """Replay a turn's raw items only if this same provider produced them."""
        return turn.raw if turn.raw is not None and turn.provider == self.provider else None
