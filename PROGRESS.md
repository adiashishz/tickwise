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

### 2026-12-05: Day 4, train and test
- **Built:**
  - `ml/train.py`: logistic regression (log-squashed ratios, scaled inputs, one-hot weekday) and random forest (300 trees, at least 100 days per leaf).
  - `train_model` command: the model is chosen on a validation slice (the last 6 months of training) before the test year is touched; both models are then refit on the full training period and scored once on the test year.
  - Model saved to `ml/artifacts/model_v1.joblib` (git-ignored); scores in `ml/results/model_results.json`.
  - `Prediction` model (`predictions` table) and a `predict` command (safe to re-run).
  - `GET /api/predictions[?symbol=]`.
  - Terminal: model bars in the watchlist, model card in the right panel.
  - 5 tests pass.
- **Results (test year, 19 Nov 2025 → 19 Nov 2026, 40.4% "yes"):**

  | | accuracy | precision | recall | AUC | precision at 40.3% yes rate |
  |---|---|---|---|---|---|
  | Always "no" | 59.6% | 0% | 0% | 0.500 | – |
  | Tomorrow like today | 53.4% | 42.3% | 42.2% | 0.516 | 42.3% |
  | Logistic regression | 59.8% | 51.5% | 5.5% | 0.589 | 47.6% |
  | **Random forest (chosen)** | 60.1% | 53.4% | 9.6% | 0.591 | **48.2%** |

  - Validation AUC: logistic regression 0.577, random forest 0.588. The forest was chosen there, before the test year was looked at.
  - Levels on the test year: quiet 32.2% big-move rate, small chance 42.5%, possible 46.6%, likely 52.3%.
  - Small, real skill: better ranking than the dumb guesses, but far from certain.
- **Learned:** validation vs test, why a 0.5 cut-off makes the model say yes rarely, AUC, comparing at the same yes rate, and reading feature weights. Lesson 4 in `~/Documents/tickwise/tickwise-lessons.md`.
- **Changed from plan:**
  - AUC and "precision at the same yes rate" were added to the report, because accuracy and precision at a 0.5 cut-off can't compare models that say yes at very different rates.
  - The "badge" is the DESIGN.md model bars plus model card.
  - Chart overlays (past calls, usual-range band) are deferred.
  - Left panel widened to 300px.
  - All lessons now live in one file, `~/Documents/tickwise/tickwise-lessons.md`, instead of one file per day.
- **Open questions:** none.
- **Next:** Day 5. `get_price_history` and `screen_stocks` tools, `/api/chat`, and the chat panel.

### 2026-12-04: Day 3, model inputs and dumb guesses
- **Built:** `ml` app.
  - `features.py` computes the 8 inputs from PLAN.md section 7, the usual move (average size of the last 20 daily moves), and the target: is tomorrow's move bigger than today's usual move?
  - `features` table: 59,295 rows, 39.4% "yes".
  - `dataset.py`: time split with a one-day gap at the boundary. Train 21 Dec 2021 → 17 Nov 2025 (46,845 rows); test is the final year, 19 Nov 2025 → 19 Nov 2026 (12,350 rows).
  - `evaluate.py`: the scores used for every model.
  - Commands `build_features` and `score_baselines`.
  - Tests proving no input reads the future (`manage.py test ml`, 3 passing).
- **Dumb-guess scores (test year):**
  - Always "no": 59.6% accuracy, 0% precision, 0% recall.
  - Tomorrow like today: 53.4% accuracy, 42.3% precision, 42.2% recall.
  - For comparison, 40.4% of test days are "yes".
  - Saved in `backend/ml/results/baselines.json`.
- **Learned:** features vs target, why most days are below the average move, time split and the boundary gap, and why accuracy alone misleads. Lesson 3 in `~/Documents/tickwise/tickwise-lessons.md`.
- **Changed from plan:**
  - The inputs are a tested module instead of a notebook.
  - Found Yahoo placeholder rows (volume 0, flat) on non-trading days: 108 dropped in `load_prices`. That leaves 9 real stock-days with no data, recorded as `KNOWN_MISSING` in `market/corrections.py`, and `check_data` reports them separately. Candles are now 60,345.
  - From today the ML and LLM code is generated and Aditya reviews it afterwards (CLAUDE.md updated).
- **Open questions:** none.
- **Next:** Day 4. Train logistic regression, then random forest; compare them with the dumb guesses on the test year; save the model; `/api/predictions`; prediction badge on the terminal.

### 2026-12-04: Day 2, terminal screen
- **Built:** `/api/stocks` (watchlist with latest close and day's change, one SQL query) and `/api/candles?symbol=&from=&to=`. Next.js 16 frontend in `frontend/` with a `/api` rewrite proxy to Django (so no CORS setup). Three-panel layout per DESIGN.md: command bar, watchlist with All/Up/Down chips, lightweight-charts v5 candles with a separate volume pane, range buttons, stats strip (volume vs 20-day average, usual daily move), status bar, keyboard navigation, stacked layout under 900px. TradingView logo kept on, plus a footer link and `THIRD_PARTY_NOTICES.md`.
- **Learned:** how browser, Next proxy, Django, and Postgres pass a request along. Lesson 2 in `~/Documents/tickwise/tickwise-lessons.md`.
- **Changed from plan:** the model column and right-panel content wait for Days 4–5, with neutral placeholders until then (recorded in DESIGN.md). Git workflow from Day 2: one `feature/` branch per day, one-line lowercase commits, push and PR only when asked (written into CLAUDE.md).
- **Open questions:** under the build-first approach, is the ML (Days 3–4) and LLM (Days 5–6) code still written by Aditya, or generated and explained?
- **Next:** Day 3, model inputs and dumb-guess scores.

### 2026-12-04: Day 1, setup and data (started 2026-11-22)
- **Built:** Postgres 18 in Docker (port 5433), Django 6.1 + DRF backend managed with uv (Python 3.13), `market` app with `Stock` and `Candle` models. Management commands: `load_stocks` (official niftyindices.com CSV), `download_prices` (one batched yfinance call, saved to `data/raw/*.parquet`, refuses to re-download), `load_prices` (safe to re-run, applies `market/corrections.py`), `check_data` (rows, start date, gaps, duplicates, >25% one-day moves). Result: 50 stocks, 60,452 candles, 22 Nov 2021 to 20 Nov 2026, 0 gaps, 0 duplicates.
- **Learned:** candles, volume ratio, splits/bonuses, and why the raw file is never hand-edited. Lesson 1 in `~/Documents/tickwise/tickwise-lessons.md`.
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
