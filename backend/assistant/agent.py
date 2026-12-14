"""The tool-use loop. Provider-agnostic: it only uses the neutral types from llm/base.py.

    1. Send the conversation and the tool list to the model.
    2. If it asks for tools, run them and send the results back. Repeat.
    3. When it answers in words, return the answer plus a trace of every tool call,
       so the UI can show exactly where the numbers came from.
"""

import json
from datetime import date

from assistant.llm import LLMClient, get_llm
from assistant.llm.base import AssistantTurn, Entry, ToolResult, ToolResults, UserText
from assistant.prompts import system_prompt
from assistant.tools import Tool, ToolError, build_tools, latest_data_date

# Model calls per question. Two tools plus a final answer need about 3; the cap stops a
# confused model from looping (and spending) forever.
MAX_STEPS = 6
MAX_HISTORY_TURNS = 10  # earlier messages sent along for follow-up questions


def _json_default(o):
    if isinstance(o, date):
        return str(o)
    raise TypeError(type(o).__name__)


def run_tool(tools: dict[str, Tool], name: str, args: dict) -> tuple[dict, bool]:
    """Run one tool call. Returns (result, is_error). Never raises: errors go back to the model."""
    tool = tools.get(name)
    if tool is None:
        return {'error': f'No tool named {name}. Available: {", ".join(tools)}.'}, True
    try:
        return tool.fn(**args), False
    except ToolError as e:
        return {'error': str(e)}, True
    except TypeError as e:  # unexpected or missing argument names
        return {'error': f'Bad arguments for {name}: {e}'}, True


def history_to_conversation(history: list[dict]) -> list[Entry]:
    """Earlier chat messages from the UI. Plain text only: no tool calls are replayed,
    so the model must call tools again for any number it needs (rule 1)."""
    conv: list[Entry] = []
    for m in history[-MAX_HISTORY_TURNS:]:
        if m['role'] == 'user':
            conv.append(UserText(m['text']))
        elif m['role'] == 'assistant':
            conv.append(AssistantTurn(text=m['text']))
    return conv


def answer(question: str, history: list[dict] | None = None, llm: LLMClient | None = None) -> dict:
    llm = llm or get_llm()
    tools = build_tools()
    specs = [t.spec for t in tools.values()]
    system = system_prompt(latest_data_date())
    conversation = history_to_conversation(history or []) + [UserText(question)]
    trace = []

    for _ in range(MAX_STEPS):
        turn = llm.complete(system, conversation, specs)
        conversation.append(turn)

        if turn.stop != 'tool_calls':
            text = turn.text.strip()
            if turn.stop == 'refused':
                text = text or 'The model declined to answer this question.'
            elif turn.stop == 'truncated':
                text = (text + '\n\n(Answer cut short.)').strip()
            return _result(text or 'No answer was returned.', trace, llm, turn.stop)

        results = []
        for call in turn.tool_calls:
            result, is_error = run_tool(tools, call.name, call.args)
            results.append(ToolResult(call.id, call.name, json.dumps(result, default=_json_default), is_error))
            trace.append({
                'summary': (f'Could not run {call.name}: {result["error"]}' if is_error
                            else tools[call.name].describe(result)),
                'tool': call.name,
                'args': call.args,
                'ok': not is_error,
                'error': result.get('error') if is_error else None,
                'date_range': None if is_error else result.get('date_range'),
                'stocks_checked': None if is_error else result.get('stocks_checked'),
                'table': None if is_error else tools[call.name].display(result),
            })
        conversation.append(ToolResults(results))

    return _result('Stopped: the model kept calling tools without answering. Try rephrasing.',
                   trace, llm, 'max_steps')


def _result(text, trace, llm, stop):
    return {'answer': text, 'tools_used': trace, 'provider': llm.provider, 'model': llm.model, 'stop': stop}
