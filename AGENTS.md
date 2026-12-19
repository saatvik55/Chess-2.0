# AGENTS.md — Chess 2.0: Unhinged

## Architecture & Module Boundaries
Keep changes strictly scoped to the relevant module. Do not refactor unrelated files.
- `app/main.py` — FastAPI app, routes, WebSocket endpoint (`/ws/{room_id}`).
- `app/models.py` — Pydantic schemas for WebSocket payloads, cards, personas, and LLM JSON output.
- `app/game_manager.py` — In-memory room registry, turns, tilt scores, spectator events.
- `app/engine.py` — `python-chess` + local Stockfish UCI subprocess (depth 10–12). **Single source of truth for legal moves & evals.**
- `app/cards.py` — Rule Breaker card handlers (`tax_collector`, `gaslight_signal`, `panic_button`). Must keep board states legal.
- `app/commentator.py` — Deterministic trigger gate + `google-genai` wrapper + SQLite/LRU cache + local JSON fallback bank.
- `app/voice.py` — `edge-tts` MP3 generator with temp file cache.
- `app/poster.py` — Post-game 1080×1920 PNG summary card (`chess.svg` + `cairosvg` + `Pillow`).
- `static/` — Vanilla HTML/JS/CSS frontend + royalty-free SFX.

## Hard Rules (Zero Exceptions)
- **Never let an LLM pick, suggest, or validate chess moves.** All legality lives in `python-chess` / Stockfish.
- **Keep commentary balanced:** Equal weight on hype/tactics (good sacrifices, forks, comebacks, smart card plays) and banter/blunders, plus occasional referee self-roasts. Respect per-match `tone` (`hype_coach`, `banter`, `gaslight_chaos`) and mute toggles.
- **Minimize LLM usage:** Trigger commentary only on key events (blunder `eval_drop >= 2.0`, major capture, check, card play, game over, or ~every 4th move). Cap at **≤10 API calls per game**. Always return structured Pydantic JSON.
- **Fallback resilience:** On HTTP `429` or timeout, fall back `gemini-3.5-flash-lite` → `gemini-3.8-flash` → local canned JSON bank. Never crash or stall the game loop.
- **Secrets:** Read `GEMINI_API_KEY` from environment / `.env` only. Never hardcode or log keys.

## Coding Standards
- Python 3.11+, async-first (`FastAPI` + `asyncio`), strict type hints on all functions.
- Validate all WebSocket and API inputs/outputs with Pydantic.
- Keep functions small and pure where possible; keep unit tests deterministic (mock Stockfish and Gemini calls).

## Verification Commands
Run only the relevant check after editing:
- Lint & format: `ruff check . && ruff format --check .`
- Type check: `mypy app`
- Tests: `pytest`
- Run dev server: `uvicorn app.main:app --reload`

## Token-Saving Workflow
- Read only the files named in the task—do not scan `static/` or tests unless needed.
- Output targeted diffs or changed functions instead of rewriting entire unchanged files.
- Before adding a dependency, check `pyproject.toml` first.
