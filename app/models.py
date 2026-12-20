"""Strict Pydantic v2 schemas for Chess 2.0: Gilded Gambit."""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ColorSide(StrEnum):
    """Player side on the chessboard."""

    WHITE = "white"
    BLACK = "black"


class CardFamily(StrEnum):
    """The four Rule Breaker card families."""

    TIME = "time"
    SPACE = "space"
    VISION = "vision"
    BLUFF = "bluff"


class CardId(StrEnum):
    """All eight Rule Breaker card identifiers."""

    TAX_COLLECTOR = "tax_collector"
    DOUBLE_TAP = "double_tap"
    BAIT = "bait"
    BODYGUARD = "bodyguard"
    SMOKE_BOMB = "smoke_bomb"
    X_RAY = "x_ray"
    GASLIGHT_SIGNAL = "gaslight_signal"
    LOADED_DICE = "loaded_dice"


class PersonaId(StrEnum):
    """Broadcast commentator personas."""

    GASLIGHT_COACH = "gaslight_coach"
    DISAPPOINTED_DAD = "disappointed_dad"
    ESPORTS_CASTER = "esports_caster"


class ToneMode(StrEnum):
    """Per-match commentary tone."""

    HYPE_COACH = "hype_coach"
    BANTER = "banter"
    GASLIGHT_CHAOS = "gaslight_chaos"


class TrapTrigger(StrEnum):
    """Conditions that flip a face-down trap automatically."""

    ON_CAPTURE = "on_capture"
    ON_CROSS_CENTER = "on_cross_center"


class EventType(StrEnum):
    """Deterministic commentary event taxonomy."""

    NORMAL_MOVE = "normal_move"
    GOOD_TACTIC = "good_tactic"
    BRILLIANT_SACRIFICE = "brilliant_sacrifice"
    FORK = "fork"
    BLUNDER = "blunder"
    MAJOR_CAPTURE = "major_capture"
    CHECK = "check"
    CARD_PLAY = "card_play"
    CARD_COMBO = "card_combo"
    TRAP_SET = "trap_set"
    TRAP_FLIP = "trap_flip"
    BAIT_TRIGGERED = "bait_triggered"
    COMEBACK = "comeback"
    REF_SELF_ROAST = "ref_self_roast"
    GAME_OVER = "game_over"


class CommentaryEmotion(StrEnum):
    """UI/TTS emotion tag returned by commentary."""

    HYPE = "hype"
    ROAST = "roast"
    SHOCK = "shock"
    SMUG = "smug"
    SELF_ROAST = "self_roast"
    CALM = "calm"


class WSMessageType(StrEnum):
    """WebSocket message envelope types."""

    # Client -> Server
    MOVE = "move"
    PLAY_CARD = "play_card"
    SET_TRAP = "set_trap"
    DRAFT_PICK = "draft_pick"
    AUDIO_PREFS = "audio_prefs"

    # Server -> Client
    GAME_STATE = "game_state"
    CARD_RESULT = "card_result"
    CARD_FIZZLED = "card_fizzled"
    TAX_APPLIED = "tax_applied"
    TRAP_EVENT = "trap_event"
    TRAP_FIZZLED = "trap_fizzled"
    BAIT_TRIGGERED = "bait_triggered"
    DRAFT_OFFER = "draft_offer"
    COMMENTARY = "commentary"
    BLUNDER_FLASH = "blunder_flash"
    SMOKE_MASK = "smoke_mask"
    SMOKE_REVEALED = "smoke_revealed"
    XRAY_REVEAL = "xray_reveal"
    GAME_OVER = "game_over"
    ERROR = "error"


class CardDef(BaseModel):
    """Static definition of a Rule Breaker card."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: CardId
    name: str = Field(min_length=1, max_length=40)
    family: CardFamily
    cost: int = Field(ge=1, le=3)
    description: str = Field(min_length=1, max_length=200)
    trap_eligible: bool = True


class ActiveTrap(BaseModel):
    """Face-down trap owned by a player (server-side truth)."""

    model_config = ConfigDict(extra="forbid")

    card_id: CardId
    owner: ColorSide
    armed_on_turn: int = Field(ge=1)
    triggers: tuple[TrapTrigger, ...] = (
        TrapTrigger.ON_CAPTURE,
        TrapTrigger.ON_CROSS_CENTER,
    )


class HiddenTrapView(BaseModel):
    """Opponent-safe projection of a trap slot."""

    model_config = ConfigDict(extra="forbid")

    armed: bool
    armed_on_turn: int | None = None


class PlayerState(BaseModel):
    """Mutable per-player game state."""

    model_config = ConfigDict(extra="forbid")

    player_id: str = Field(min_length=1, max_length=64)
    color: ColorSide
    hand: list[CardId] = Field(default_factory=list, max_length=3)
    momentum: int = Field(default=0, ge=0, le=5)
    active_trap: ActiveTrap | None = None
    shielded_square: str | None = Field(default=None, pattern=r"^[a-h][1-8]$")
    bait_square: str | None = Field(default=None, pattern=r"^[a-h][1-8]$")
    forced_piece_type: int | None = Field(default=None, ge=1, le=6)
    banned_move_uci: str | None = Field(
        default=None, pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$"
    )
    smoke_hidden_last_move: bool = False
    persona: PersonaId = PersonaId.ESPORTS_CASTER
    tone: ToneMode = ToneMode.HYPE_COACH
    muted: bool = False
    text_only: bool = False
    tilt_score: int = Field(default=0, ge=0, le=100)


class DraftOffer(BaseModel):
    """Two-card draft offered on every 4th turn or major capture."""

    model_config = ConfigDict(extra="forbid")

    offer_id: str = Field(min_length=1, max_length=64)
    player_color: ColorSide
    options: list[CardId] = Field(min_length=2, max_length=2)
    requires_discard: bool = False
    reason: Literal["major_capture", "momentum_full"]


class MoveEvent(BaseModel):
    """Validated chess move event emitted after Stockfish evaluation."""

    model_config = ConfigDict(extra="forbid")

    room_id: str = Field(min_length=1, max_length=64)
    turn_number: int = Field(ge=1)
    actor: ColorSide
    san: str = Field(min_length=1, max_length=16)
    uci: str = Field(pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")
    fen_before: str = Field(min_length=1)
    fen_after: str = Field(min_length=1)
    captured_piece: str | None = Field(default=None, pattern=r"^[pnbrqkPNBRQK]$")
    is_check: bool = False
    is_checkmate: bool = False
    is_game_over: bool = False
    eval_before: float | None = None
    eval_after: float | None = None
    eval_drop: float = 0.0
    eval_gain: float = 0.0
    crossed_center: bool = False
    card_played: CardId | None = None
    trap_flipped: CardId | None = None
    is_combo: bool = False
    event_type: EventType = EventType.NORMAL_MOVE


class CommentaryLine(BaseModel):
    """Structured commentary output from Gemini, cache, or fallback bank."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=280)
    persona: PersonaId
    tone: ToneMode
    event_type: EventType
    emotion: CommentaryEmotion
    source: Literal["gemini", "cache", "fallback"]
    blunder_flash: bool = False
    sfx_hint: str | None = None


class GeminiCommentarySchema(BaseModel):
    """Strict JSON schema requested from the Gemini model."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=220)
    emotion: CommentaryEmotion
    sfx_hint: str | None = None


class CardActionResult(BaseModel):
    """Result of executing a Rule Breaker card or flipped trap."""

    model_config = ConfigDict(extra="forbid")

    card_id: CardId
    actor: ColorSide
    success: bool
    message: str
    fen_after: str
    effect_data: dict[str, Any] = Field(default_factory=dict)
    trigger_fake_blunder: bool = False
    from_trap: bool = False


# ---------------------------------------------------------------------------
# WebSocket inbound payloads
# ---------------------------------------------------------------------------


class MovePayload(BaseModel):
    """Client request to submit a chess move."""

    model_config = ConfigDict(extra="forbid")

    type: Literal[WSMessageType.MOVE] = WSMessageType.MOVE
    uci: str = Field(pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$")


class PlayCardPayload(BaseModel):
    """Client request to play a card from hand."""

    model_config = ConfigDict(extra="forbid")

    type: Literal[WSMessageType.PLAY_CARD] = WSMessageType.PLAY_CARD
    card_id: CardId
    target_square: str | None = Field(default=None, pattern=r"^[a-h][1-8]$")
    second_move_uci: str | None = Field(
        default=None, pattern=r"^[a-h][1-8][a-h][1-8][qrbn]?$"
    )
    last_move_eval: float | None = None


class SetTrapPayload(BaseModel):
    """Client request to place a card face-down in the trap slot."""

    model_config = ConfigDict(extra="forbid")

    type: Literal[WSMessageType.SET_TRAP] = WSMessageType.SET_TRAP
    card_id: CardId


class DraftPickPayload(BaseModel):
    """Client request to claim a drafted card (optionally discarding one)."""

    model_config = ConfigDict(extra="forbid")

    type: Literal[WSMessageType.DRAFT_PICK] = WSMessageType.DRAFT_PICK
    offer_id: str = Field(min_length=1, max_length=64)
    chosen_card: CardId
    discard_card: CardId | None = None


class AudioPrefsPayload(BaseModel):
    """Client update for commentary persona, tone, and mute settings."""

    model_config = ConfigDict(extra="forbid")

    type: Literal[WSMessageType.AUDIO_PREFS] = WSMessageType.AUDIO_PREFS
    persona: PersonaId | None = None
    tone: ToneMode | None = None
    muted: bool | None = None
    text_only: bool | None = None


WSClientMessage = (
    MovePayload
    | PlayCardPayload
    | SetTrapPayload
    | DraftPickPayload
    | AudioPrefsPayload
)


class WSServerMessage(BaseModel):
    """Typed envelope sent from server to connected WebSocket clients."""

    model_config = ConfigDict(extra="forbid")

    type: WSMessageType
    room_id: str
    payload: dict[str, Any] = Field(default_factory=dict)
