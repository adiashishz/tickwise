# Progress log

Newest entry at the top. One entry per working session.

## Template

### YYYY-MM-DD: Day N
- **Built:**
- **Learned:**
- **Changed from plan:**
- **Open questions:**
- **Next:**

---

### 2026-12-04: Day 1, setup and data (started 2026-11-22)
- **Built:** Postgres 18 in Docker (port 5433), Django 6.1 + DRF backend managed with uv (Python 3.13), `market` app with `Stock` and `Candle` models. Management commands: `load_stocks` (official niftyindices.com CSV), `download_prices` (one batched yfinance call, saved to `data/raw/*.parquet`, refuses to re-download), `load_prices` (safe to re-run, applies `market/corrections.py`), `check_data` (rows, start date, gaps, duplicates, >25% one-day moves). Result: 50 stocks, 60,452 candles, 22 Nov 2021 to 20 Nov 2026, 0 gaps, 0 duplicates.
- **Learned:** candles, volume ratio, splits/bonuses, and why the raw file is never hand-edited. Lesson: `~/Documents/tickwise/01-day1-candles-volume-splits.md`.
- **Changed from plan:**
  - Postgres runs on port 5433, because the system Postgres already uses 5432.
  - Repo root is `tickwise/`, not `trading-terminal/`.
  - TRENT: Yahoo only partly corrected a 1.5× bonus, so prices before 2026-01-01 are divided by 1.5 in `corrections.py`.
  - TMPV: history kept only from 2025-10-14 (the Tata Motors demerger), Aditya's decision. JIOFIN starts 2023-08-21, when it listed.
  - Way of working: build first. Lessons and Q&A go to MD files in `~/Documents/tickwise/` instead of blocking in chat.
- **Open questions:** with the build-first approach, is the ML (Days 3–4) and LLM (Days 5–6) code still written by Aditya, or generated and explained? Confirm before Day 3.
- **Next:** Day 2, terminal screen (`/api/stocks`, `/api/candles`, watchlist and candlestick chart per DESIGN.md).

### 2026-11-15: Planning
- **Built:** `PLAN.md` (revision 2, after research), `CLAUDE.md`, this file
- **Learned:** what a trading terminal is made of; why the model predicts the size of a move, not its direction
- **Changed from plan:** nothing yet
- **Open questions:** does the free price download work from this network (answered on Day 1)
- **Next:** Day 1, setup and data
