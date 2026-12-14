"""Chat tests. No real LLM is called: a scripted fake model plays the provider's part,
so these run offline, for free, and the same way every time.

    uv run python manage.py test assistant
"""

import json
from datetime import date, timedelta
from decimal import Decimal

from django.test import Client, TestCase, override_settings

from assistant import agent
from assistant.llm import LLMClient, LLMNotConfigured, get_llm
from assistant.llm.anthropic_llm import to_messages
from assistant.llm.base import AssistantTurn, ToolCall, ToolResult, ToolResults, UserText
from assistant.llm.gemini_llm import to_steps
from assistant.llm.openai_llm import to_input
from assistant.tools import ToolError, get_price_history, resolve_sector, resolve_stock, screen_stocks
from market.models import Candle, Stock


def make_market():
    """Three stocks, 10 weekdays. Over the last 5 trading days: INFY -5%, TCS -2%, RELIANCE +4%."""
    days = [date(2026, 11, 9) + timedelta(d) for d in range(14) if (date(2026, 11, 9) + timedelta(d)).weekday() < 5]
    paths = {
        ('INFY', 'Infosys Ltd.', 'Information Technology'): [100] * 5 + [100, 99, 98, 96, 95],
        ('TCS', 'Tata Consultancy Services Ltd.', 'Information Technology'): [200] * 5 + [200, 199, 198, 197, 196],
        ('RELIANCE', 'Reliance Industries Ltd.', 'Oil Gas & Consumable Fuels'): [50] * 5 + [50, 51, 51, 52, 52],
    }
    for (sym, name, sector), closes in paths.items():
        s = Stock.objects.create(symbol=sym, name=name, sector=sector, history_start=days[0])
        Candle.objects.bulk_create(
            Candle(stock=s, date=d, open=Decimal(c), high=Decimal(c), low=Decimal(c), close=Decimal(c), volume=1000)
            for d, c in zip(days, closes))
    return days


class FakeLLM(LLMClient):
    """Replays a fixed script of turns and records what it was sent."""
    provider, model = 'fake', 'fake-1'

    def __init__(self, turns):
        self.turns = list(turns)
        self.seen = []

    def complete(self, system, conversation, tools):
        self.seen.append(list(conversation))
        return self.turns.pop(0)


def call(name, **args):
    return AssistantTurn(text='', tool_calls=[ToolCall(f'id-{name}', name, args)], stop='tool_calls', provider='fake')


class ToolTests(TestCase):
    def setUp(self):
        self.days = make_market()

    def test_it_stocks_that_fell_over_3pct_this_week(self):
        r = screen_stocks(sector='IT', max_change_pct=-3, period_days=5)
        self.assertEqual([m['symbol'] for m in r['matches']], ['INFY'])
        self.assertEqual(r['matches'][0]['change_pct'], -5.0)
        self.assertEqual(r['date_range'], {'from': str(self.days[-6]), 'to': str(self.days[-1])})
        self.assertEqual(r['stocks_checked'], 2)

    def test_sector_words(self):
        self.assertEqual(resolve_sector('information technology'), 'Information Technology')
        self.assertEqual(resolve_sector('oil'), 'Oil Gas & Consumable Fuels')
        with self.assertRaises(ToolError):
            resolve_sector('crypto')

    def test_stock_by_symbol_or_name(self):
        self.assertEqual(resolve_stock('tcs').symbol, 'TCS')
        self.assertEqual(resolve_stock('Reliance').symbol, 'RELIANCE')
        with self.assertRaises(ToolError):
            resolve_stock('Apple')

    def test_price_history(self):
        r = get_price_history('INFY', days=3)
        self.assertEqual([c['close'] for c in r['candles']], [98, 96, 95])
        self.assertEqual(r['candles'][0]['change_pct'], -1.01)  # 99 -> 98
        # The change runs from the close 3 trading days before the last day: 99 -> 95.
        # The date range starts on that same day, so the % and its starting price always match.
        self.assertEqual(r['change'], {'from_date': str(self.days[-4]), 'from_close': 99.0,
                                       'to_date': str(self.days[-1]), 'to_close': 95.0, 'pct': -4.04})
        self.assertEqual(r['date_range'], {'from': str(self.days[-4]), 'to': str(self.days[-1])})

    def test_date_outside_data_says_so(self):
        r = get_price_history('TCS', end_date='2019-01-01')
        self.assertEqual(r['candles'], [])
        self.assertIn('No data for 2019-01-01', r['note'])


class AgentTests(TestCase):
    def setUp(self):
        make_market()

    def test_tool_loop_and_trace(self):
        llm = FakeLLM([
            call('screen_stocks', sector='Information Technology', max_change_pct=-3, period_days=5),
            AssistantTurn(text='INFY fell 5.00%.', stop='done', provider='fake'),
        ])
        out = agent.answer('which IT stocks fell over 3% this week?', llm=llm)
        self.assertEqual(out['answer'], 'INFY fell 5.00%.')
        [t] = out['tools_used']
        self.assertTrue(t['ok'])
        self.assertEqual(t['stocks_checked'], 2)
        self.assertEqual(t['table']['rows'][0][0], 'INFY')
        self.assertEqual(t['summary'], 'Checked Information Technology stocks for a fall of at least 3% '
                                       'over the last 5 trading days. 1 match.')
        # The second model call got the tool result, matched to the call's ID.
        results = llm.seen[1][-1]
        self.assertIsInstance(results, ToolResults)
        self.assertEqual(results.results[0].call_id, 'id-screen_stocks')
        self.assertEqual(json.loads(results.results[0].content)['matches'][0]['symbol'], 'INFY')

    def test_bad_arguments_go_back_to_the_model(self):
        llm = FakeLLM([
            call('screen_stocks', sector='crypto'),
            AssistantTurn(text="I don't have that.", stop='done', provider='fake'),
        ])
        out = agent.answer('crypto stocks?', llm=llm)
        self.assertFalse(out['tools_used'][0]['ok'])
        self.assertIn('Unknown sector', out['tools_used'][0]['error'])
        self.assertTrue(llm.seen[1][-1].results[0].is_error)

    def test_step_cap(self):
        llm = FakeLLM([call('screen_stocks')] * agent.MAX_STEPS)
        out = agent.answer('loop forever', llm=llm)
        self.assertEqual(out['stop'], 'max_steps')


class ProviderFormatTests(TestCase):
    """The same neutral conversation, in each provider's own format."""
    conv = [
        UserText('q'),
        AssistantTurn(text='', tool_calls=[ToolCall('c1', 'screen_stocks', {})], stop='tool_calls'),
        ToolResults([ToolResult('c1', 'screen_stocks', '{"x": 1}', is_error=True)]),
    ]

    def test_anthropic(self):
        m = to_messages(self.conv, lambda t: None)
        self.assertEqual([x['role'] for x in m], ['user', 'assistant', 'user'])
        self.assertEqual(m[2]['content'][0], {'type': 'tool_result', 'tool_use_id': 'c1', 'content': '{"x": 1}', 'is_error': True})

    def test_openai(self):
        items = to_input(self.conv, lambda t: [{'type': 'function_call', 'call_id': 'c1'}] if t.tool_calls else None)
        self.assertEqual(items[1], {'type': 'function_call', 'call_id': 'c1'})  # raw replayed as-is
        self.assertEqual(items[2], {'type': 'function_call_output', 'call_id': 'c1', 'output': '{"x": 1}'})

    def test_gemini(self):
        steps = to_steps(self.conv, lambda t: None)
        self.assertEqual(steps[0]['type'], 'user_input')
        self.assertEqual(steps[1]['type'], 'function_result')  # empty assistant text is skipped
        self.assertEqual(steps[1]['call_id'], 'c1')
        self.assertTrue(steps[1]['is_error'])

    def test_raw_only_replayed_to_the_same_provider(self):
        llm = FakeLLM([])
        self.assertIsNone(llm._raw_for_me(AssistantTurn(text='', raw=['x'], provider='gemini')))
        self.assertEqual(llm._raw_for_me(AssistantTurn(text='', raw=['x'], provider='fake')), ['x'])


class EndpointTests(TestCase):
    def setUp(self):
        make_market()
        self.client = Client(HTTP_HOST='localhost')

    @override_settings(LLM_PROVIDER='nope')
    def test_unknown_provider_is_503(self):
        r = self.client.post('/api/chat', {'question': 'hi'}, content_type='application/json')
        self.assertEqual(r.status_code, 503)
        with self.assertRaises(LLMNotConfigured):
            get_llm()

    def test_empty_question_is_400(self):
        r = self.client.post('/api/chat', {'question': ''}, content_type='application/json')
        self.assertEqual(r.status_code, 400)
