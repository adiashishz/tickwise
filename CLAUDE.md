# Project instructions for Claude Code

This repo is a learn-and-build project. Read `PLAN.md` first; it is the source of truth for scope, design, and the day-by-day schedule. Read `PROGRESS.md` to see where things stand.

## Who is doing what

- Aditya is a full-stack engineer (Django/DRF, Next.js, PostgreSQL) learning AI engineering through this project.
- **Claude writes all the code** (from 4 Dec 2026), including the ML code (`backend/ml/`) and the LLM code (`backend/assistant/`). Comment the reasoning behind each modelling choice in the code.
- **Aditya reviews** each day's code once it's done. The explanations and takeaways go into that day's lesson notes (see below), along with a short list of what to review first.

## How to teach

- Explain in plain, everyday language with a small example first. Introduce a technical term only after the idea it names is clear.
- Keep explanations short. One idea at a time.
- Build first, learn alongside (from 4 Dec 2026). Do not hold up the build waiting for answers in chat. After each lesson-worthy step, add a new "Lesson N (Day N)" section, with a contents entry, to the single notes file `~/Documents/project/tickwise/tickwise-lessons.md`: the lesson, what we found in our own data, what to review in the code, and two or three check-questions with answers. Aditya reads it later and brings questions back, or says "proceed".
- If his approach is wrong, say so directly and explain why.

## Project rules

- Follow the current day in `PLAN.md` section 11. Do not build ahead or add features outside the plan without asking.
- Never commit price data or secrets. `data/` and `.env` stay in `.gitignore`.
- Download price data once, save it under `data/`, and load the database from that file. Do not re-download in loops.
- No real orders, ever. No public hosting of market data.
- Keep the TradingView attribution logo visible on the chart.
- Results go in the README as they are, good or bad.
- Before building or changing any UI, read `DESIGN.md` and follow its layout, colours, type, and component rules. If a design decision changes, update `DESIGN.md` in the same commit.

## Keeping progress in sync

At the end of every working session:

1. Tick the finished boxes in `PLAN.md`.
2. Add a dated entry to `PROGRESS.md`: what was built, what Aditya learned, any decisions that differ from the plan, open questions, and what comes next.
3. Commit on that day's `feature/<name>` branch: one line, lowercase, imperative (`add X; update Y`), no body, no co-author trailer. Never commit to or push `main` directly.
4. Push, and open a PR, only when Aditya asks. Before pushing, check the remote and scan the diff for secrets and price data. No AI-tool mentions in commits, committed files, or PR text.
