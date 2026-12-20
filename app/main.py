"""FastAPI app, health endpoint, and WebSocket game router for Chess 2.0: Gilded Gambit."""

from __future__ import annotations

import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from app.commentator import Commentator
from app.engine import ChessEngine
from app.game_manager import GameManager
from app.models import (
    AudioPrefsPayload,
    CardId,
    ColorSide,
    DraftPickPayload,
    MovePayload,
    PersonaId,
    PlayCardPayload,
    SetTrapPayload,
    ToneMode,
)
from app.poster import generate_verdict_poster
from app.voice import VoiceService

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Additional WebSocket client payloads matching main.py dispatch contract
# ---------------------------------------------------------------------------


class PickDraftAliasPayload(BaseModel):
    """Client draft pick message using `pick_draft` type."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["pick_draft"] = "pick_draft"
    offer_id: str = Field(min_length=1, max_length=64)
    chosen_card: CardId
    discard_card: CardId | None = None


class SetTonePayload(BaseModel):
    """Client request to update commentary tone mode."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["set_tone"] = "set_tone"
    tone: ToneMode


class SetPersonaPayload(BaseModel):
    """Client request to update commentator persona."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["set_persona"] = "set_persona"
    persona: PersonaId


class ToggleMutePayload(BaseModel):
    """Client request to toggle commentary mute/text-only mode."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["toggle_mute"] = "toggle_mute"
    muted: bool
    text_only: bool | None = None


class SpectatorSfxPayload(BaseModel):
    """Spectator sound-effect reaction trigger."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["spectator_sfx"] = "spectator_sfx"
    sfx: Literal["vine_boom", "airhorn", "cricket"]


class RematchPayload(BaseModel):
    """Client request to reset the room cleanly for a rematch."""

    model_config = ConfigDict(extra="forbid")

    type: Literal["rematch"] = "rematch"


ClientMessage = (
    MovePayload
    | PlayCardPayload
    | SetTrapPayload
    | DraftPickPayload
    | PickDraftAliasPayload
    | AudioPrefsPayload
    | SetTonePayload
    | SetPersonaPayload
    | ToggleMutePayload
    | SpectatorSfxPayload
    | RematchPayload
)

_client_message_adapter: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)


# ---------------------------------------------------------------------------
# App lifecycle & shared services
# ---------------------------------------------------------------------------

engine = ChessEngine()
commentator = Commentator()
voice_service = VoiceService()
manager = GameManager(engine=engine, commentator=commentator, voice=voice_service)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize and cleanly tear down the Stockfish UCI engine."""
    await engine.start()
    try:
        yield
    finally:
        await engine.close()


STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
FRONTEND_DIST_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"

app = FastAPI(title="Chess 2.0: Gilded Gambit", lifespan=lifespan)
if (FRONTEND_DIST_DIR / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIST_DIR / "assets"),
        name="frontend-assets",
    )
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
async def index() -> FileResponse:
    """Serve the built React frontend (fallback to static/index.html)."""
    dist_index = FRONTEND_DIST_DIR / "index.html"
    if dist_index.is_file():
        return FileResponse(dist_index)
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
async def health() -> dict[str, str]:
    """Simple liveness probe."""
    return {"status": "ok"}


@app.get("/api/voice/{audio_id}")
async def get_voice_audio(audio_id: str) -> FileResponse:
    """Serve cached edge-tts MP3 commentary audio."""
    path = voice_service.get_audio_path(audio_id)
    if path is None:
        raise HTTPException(status_code=404, detail="Voice clip not found.")
    return FileResponse(path, media_type="audio/mpeg")


@app.get("/api/poster/{room_id}")
async def get_verdict_poster(room_id: str) -> Response:
    """Generate and return a 1080x1920 vertical PNG verdict poster for the room."""
    stats = manager.build_poster_stats(room_id)
    if stats is None:
        raise HTTPException(status_code=404, detail="Room not found.")
    png_bytes = generate_verdict_poster(stats)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Content-Disposition": f'inline; filename="gilded-gambit-{room_id}.png"'
        },
    )


@app.websocket("/ws/{room_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    room_id: str,
    player_id: str | None = Query(default=None),
    role: Literal["player", "spectator"] = Query(default="player"),
    color: Annotated[ColorSide | None, Query()] = None,
) -> None:
    """Room WebSocket handling moves, cards, traps, drafts, prefs, and spectator SFX."""
    resolved_id = player_id or f"{role}-{uuid.uuid4().hex[:8]}"
    await manager.connect(
        room_id,
        resolved_id,
        role,
        websocket,
        preferred_color=color,
    )

    try:
        while True:
            raw_data = await websocket.receive_json()
            if isinstance(raw_data, dict) and isinstance(raw_data.get("type"), str):
                # Normalize uppercase enum names (e.g. MOVE -> move) cleanly.
                raw_data = {**raw_data, "type": raw_data["type"].lower()}

            try:
                msg = _client_message_adapter.validate_python(raw_data)
            except ValidationError as exc:
                await manager.send_error(
                    room_id, resolved_id, f"Invalid payload: {exc}"
                )
                continue

            try:
                if isinstance(msg, MovePayload):
                    await manager.handle_move(room_id, resolved_id, msg.uci)
                elif isinstance(msg, PlayCardPayload):
                    await manager.handle_play_card(
                        room_id,
                        resolved_id,
                        msg.card_id,
                        target_square=msg.target_square,
                        second_move_uci=msg.second_move_uci,
                        last_move_eval=msg.last_move_eval,
                    )
                elif isinstance(msg, SetTrapPayload):
                    await manager.handle_set_trap(room_id, resolved_id, msg.card_id)
                elif isinstance(msg, (DraftPickPayload, PickDraftAliasPayload)):
                    await manager.handle_pick_draft(
                        room_id,
                        resolved_id,
                        msg.offer_id,
                        msg.chosen_card,
                        discard_card=msg.discard_card,
                    )
                elif isinstance(msg, AudioPrefsPayload):
                    await manager.handle_update_prefs(
                        room_id,
                        resolved_id,
                        persona=msg.persona,
                        tone=msg.tone,
                        muted=msg.muted,
                        text_only=msg.text_only,
                    )
                elif isinstance(msg, SetTonePayload):
                    await manager.handle_update_prefs(
                        room_id, resolved_id, tone=msg.tone
                    )
                elif isinstance(msg, SetPersonaPayload):
                    await manager.handle_update_prefs(
                        room_id, resolved_id, persona=msg.persona
                    )
                elif isinstance(msg, ToggleMutePayload):
                    await manager.handle_update_prefs(
                        room_id,
                        resolved_id,
                        muted=msg.muted,
                        text_only=msg.text_only,
                    )
                elif isinstance(msg, SpectatorSfxPayload):
                    await manager.handle_spectator_sfx(room_id, resolved_id, msg.sfx)
                elif isinstance(msg, RematchPayload):
                    await manager.handle_rematch(room_id, resolved_id)
            except ValueError as exc:
                await manager.send_error(room_id, resolved_id, str(exc))
    except WebSocketDisconnect:
        logger.debug("Client %s disconnected from room %s", resolved_id, room_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Unexpected WebSocket error for %s in room %s: %s",
            resolved_id,
            room_id,
            exc,
        )
    finally:
        await manager.disconnect(room_id, resolved_id)
