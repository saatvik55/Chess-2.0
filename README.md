# Chess 2.0: Gilded Gambit

A fast-paced party-game fusion of **chess** (`python-chess` + Stockfish) and a **Momentum-based draft-and-bluff card game**, served by FastAPI + WebSockets with a zero-build vanilla HTML/CSS/JS frontend.

## Features
- **Single source of truth:** `python-chess` + local Stockfish UCI (`depth=10`, graceful material fallback if missing).
- **Momentum Economy (0–5):** +1 move, +1 minor/pawn capture (+2 Q/R capture), +1 Comeback Spark for defender.
- **4 Card Families / 8 Cards:** Time (`tax_collector`, `double_tap`), Space (`panic_button`, `bodyguard`), Vision (`smoke_bomb`, `x_ray`), Bluff (`gaslight_signal`, `loaded_dice`).
- **Face-Down Trap Slot:** Spend 1 Momentum to set a trap that flips automatically on capture or center crossing.
- **Balanced AI Broadcast Commentary:** `gemini-3.5-flash-lite` → `gemini-3.8-flash` → local canned JSON bank (capped at ≤10 LLM calls/game) + optional free `edge-tts` voice audio.
- **Verdict Poster:** 1080×1920 vertical PNG summary card at `GET /api/poster/{room_id}`.

## Local Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # add GEMINI_API_KEY (optional)
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000** in two browser tabs (White & Black) using the same room code!

## Running Tests

```bash
pytest
```

## Deploy to Railway (Free Tier)

1. Push this repository to GitHub (make sure `.env` is gitignored — never commit secrets).
2. In Railway, create a **New Project → Deploy from GitHub Repo**. Railway will detect `Dockerfile` automatically (which installs `stockfish` and runs `uvicorn` on `${PORT}`).
3. Under **Variables**, add `GEMINI_API_KEY` (optional — app falls back cleanly without it). Open the generated Railway URL!
