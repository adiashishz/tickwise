# Tickwise: UI design

The agreed look for the terminal screen. Build the UI to match this. It will be refined as the real screen takes shape, so update this file when a design decision changes.

Chosen direction: **D, three-panel light** (structure of a classic dense terminal, in a light, calm theme). Decided 16 Nov 2026.

## Principles

1. **Dense, like a real terminal.** Three panels visible at once, hairline borders, no decorative whitespace.
2. **One colour means "the AI is talking".** Indigo is used only for the model's output and the chat's working. Everything else is neutral.
3. **Never colour alone for up and down.** Every change shows an arrow (▲ ▼) as well as a colour.
4. **Keyboard first.** A command bar at the top: type a symbol to open it, `/` to ask a question.
5. **Honest by design.** The model's past calls are shown on the chart, hits and misses. Chat answers show which function was called and the dates covered.
6. **Original.** Inspired by classic terminals, not a copy of any. No amber-on-black.

## Layout (desktop, 1440 wide)

```
┌──────────────────────────────────────────────────────────────────────┐
│ tickwise   [> command bar ...............  / ]   NIFTY 50   date     │
├──────────────┬───────────────────────────────────┬───────────────────┤
│ WATCHLIST    │ RELIANCE  Reliance Industries      │ MODEL · TOMORROW  │
│ filter chips │ 1,482.35  ▲ 18.90 (1.29%)  1M 3M.. │ verdict + % bar   │
│ Symbol Last  │ ┌───────────────────────────────┐ │ what it looks at  │
│ Day  Model   │ │ candlesticks                  │ │ test-year scores  │
│ ...rows...   │ │ volume                        │ ├───────────────────┤
│              │ │ model calls (dots)   tomorrow │ │ ASK THE DATA      │
│              │ └───────────────────────────────┘ │ question, answer, │
│ legend       │ Open  High  Low  Volume  Usual move│ working, input    │
├──────────────┴───────────────────────────────────┴───────────────────┤
│ status: data notes · paper only · keyboard hints · chart attribution │
└──────────────────────────────────────────────────────────────────────┘
```

- Left panel about 300px (widened from 280 on Day 4 to fit the model column), right panel about 340px, chart takes the rest.
- Below about 900px wide the panels stack: chart, then watchlist, then AI.

## Colours

| Token | Hex | Use |
|---|---|---|
| `ground` | `#F3F5F7` | Page background |
| `panel` | `#FFFFFF` | Panels, chart, header, footer |
| `hairline` | `#D9DEE5` | Panel and table borders |
| `border` | `#C9D0DA` | Inputs, inactive buttons, empty model bars |
| `soft` | `#EEF1F4` | Row dividers, chat question bubble, chart grid lines |
| `text` | `#12161C` | Primary text |
| `text-2` | `#3A4352` | Secondary text |
| `muted` | `#5B6676` | Labels, captions |
| `ai` | `#4338CA` | Model output, chat working, active state, primary button |
| `ai-tint` | `#EEF0FF` | Model card background, selected row, active chip |
| `ai-tint-border` | `#C7CBF5` | Model card border |
| `up` | `#0B7A75` | Price up (always with ▲) |
| `down` | `#C2410C` | Price down (always with ▼) |

Teal and orange are used instead of green and red so the two stay distinguishable for colour-blind viewers. All text colours meet 4.5:1 contrast on their backgrounds.

## Type

- **Inter** for everything, including numbers. Weights 400, 500, 600, 700.
- Turn on fixed-width digits so price columns align: `font-variant-numeric: tabular-nums`.
- Base size 13px. Section labels 10 to 11px, uppercase, letter-spacing 0.08em, `muted`.
- Stock name heading 26px/700. Current price 40px/600.

## Components

**Command bar.** A `>` prompt in `ai`, a text input, and a `/` key hint. 44px tall.

**Watchlist row.** 44px tall. Columns: symbol (600 weight), last price, day change with arrow, model bars. The selected row has an `ai-tint` background and a 2px `ai` left edge.

**Model bars.** Three small bars of rising height (6, 10, 14px; 4px wide). Filled `ai` bars show how likely the model thinks a bigger-than-usual move is tomorrow: 0 quiet, 1 small chance, 2 possible, 3 likely. Unfilled bars are `border`.

**Chart.** Candlesticks in `up` / `down`, volume bars beneath at 38% opacity. Use TradingView `lightweight-charts` v5 and keep its attribution logo visible. Two additions drawn over it:
- **Model calls row** under the volume: a filled `ai` dot where the model called a big move and it happened, a hollow `ai` ring where it called one and it did not.
- **Tomorrow's usual range** at the right edge: a translucent `ai` band of the stock's usual daily move around the last close, with a dashed outline at about twice that.

**Stats strip.** Open, High, Low, Volume vs 20-day average, Usual daily move.

**Model card** (`ai-tint` background). Plain-language verdict ("Bigger move than usual is likely"), a probability bar and percentage, one line saying it does not predict direction, the inputs it is looking at, and the model's test-year score next to the dumb-guess score.

**Ask the data.** User question right-aligned in a `soft` bubble. Answer left-aligned, with results as a small table. Under every answer, in `ai` on `ai-tint`: the function called with its arguments, the date range, and how many stocks were checked. Input plus a solid `ai` Ask button. Footnote: answers come only from this project's data; no buy or sell advice.

**Status bar.** Data freshness, "paper only, no orders", keyboard hints, chart attribution.

## Build status (Day 5, 5 Dec 2026)

Built: top bar with command bar, watchlist with model bars, chart with volume pane and range buttons (1M 3M 6M 1Y 5Y; 6M default), stats strip, model card, Ask the data chat panel, status bar, and narrow-screen stacking.

Decisions made while building:
- **Watchlist filter chips** are All / ▲ Up / ▼ Down (day's change). Typing in the command bar also filters the list; Enter opens the first match.
- **Model bar levels** come from where the probability falls among training-period scores: 0 = bottom 40% of days, 1 = 40th–70th percentile, 2 = 70th–90th, 3 = top 10%. A legend under the watchlist explains the bars.
- **Model card** shows the verdict, the probability bar with a marker for a typical day (the test-year share of big-move days), "says nothing about direction", four of today's inputs in plain words, and a test-year table of how often a big move actually came at each level, next to the dumb-guess comparison. This is how the "honest by design" principle shows up until the chart overlays exist.
- **Ask the data** (Day 5): the question is a right-aligned `soft` bubble and the answer is plain text. Under it, one `ai`-on-`ai-tint` box per tool call. It opens with a plain-English sentence saying what was looked up ("Checked Information Technology stocks for a fall of at least 3% over the last 5 trading days. 1 match."), then the date range and the number of stocks checked. A small results table follows, on white inside the box: % columns use ▲ ▼ and colour, and prices always show two decimals. Last comes a "Show call" toggle that reveals the exact function and arguments in monospace, so the answer can still be checked. Then a muted provider · model line. While waiting, a "Working…" line in the same AI style. The input is 36px with a solid `ai` Ask button, then the footnote. Typing `/question` in the command bar and pressing Enter asks it in this panel. Errors (no key, provider down) show as the answer text in `down`.
- **Deferred (not in PLAN.md's Day 4 scope):** the model calls row and the tomorrow's-usual-range band on the chart. Candidates for Week 2.

## Rules for building

- Use real `<button>`, `<a>`, `<input>` with `<label>` elements. Touch and click targets at least 44px where practical.
- Do not introduce new colours. If something needs emphasis, use weight or the existing tokens.
- Indigo never marks anything that is not AI output or the primary action.
- Corners: 6 to 8px on cards, chart, and buttons; table rows stay square.

## Reference

The visual mockups (four directions: A, B, C, and the chosen D) live on a Claude design canvas titled "Tickwise terminal design" in Aditya's Claude account. A PNG export of direction D can be added at `design/terminal-d.png` for reference.
