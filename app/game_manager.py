"""In-memory room registry, turn flow, traps, drafts, and WebSocket broadcasting."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Literal

import chess
from fastapi import WebSocket

from app.cards import (
    apply_draft_pick,
    apply_momentum_gain,
    calculate_defender_comeback,
    calculate_move_momentum,
    clear_turn_effects,
    create_draft_offer,
    deal_starting_hand,
    execute_card_effect,
    get_hidden_trap_view,
    is_move_allowed_by_effects,
    place_trap,
    play_card,
    pop_triggered_trap,
    should_trigger_draft,
)
from app.commentator import MAX_LLM_CALLS_PER_GAME, Commentator
from app.engine import ChessEngine
from app.models import (
    CardId,
    ColorSide,
    DraftOffer,
    EventType,
    MoveEvent,
    PersonaId,
    PlayerState,
    ToneMode,
    WSMessageType,
    WSServerMessage,
)
from app.poster import PosterStats
from app.voice import VoiceService

logger = logging.getLogger(__name__)

ALLOWED_SPECTATOR_SFX: frozenset[str] = frozenset({"vine_boom", "airhorn", "cricket"})
SPECTATOR_SFX_COOLDOWN_SECONDS = 1.5


def _piece_type_from_symbol(symbol: str | None) -> chess.PieceType | None:
    if symbol is None:
        return None
    piece = chess.Piece.from_symbol(symbol)
    return piece.piece_type


@dataclass
class GameRoom:
    """State container for a single Chess 2.0: Gilded Gambit match."""

    room_id: str
    board: chess.Board = field(default_factory=chess.Board)
    players: dict[str, PlayerState] = field(default_factory=dict)
    player_id_to_color: dict[str, ColorSide] = field(default_factory=dict)
    pending_drafts: dict[str, DraftOffer] = field(default_factory=dict)
    turn_number: int = 0
    llm_calls_used: int = 0
    biggest_choke: MoveEvent | None = None
    traps_triggered: int = 0
    cards_played: list[CardId] = field(default_factory=list)
    last_commentary_text: str | None = None
    last_move_eval: float | None = None
    last_move_uci: str | None = None
    last_taxed_ply: int | None = None
    last_move_mover_gain: int = 0
    last_move_defender_gain: int = 0
    last_move_card_altered: bool = False
    last_turn_ply_count: int = 1
    card_played_this_turn: bool = False
    smoke_pending_color: str | None = None
    smoke_active_for: str | None = None
    smoke_masked_fen: str | None = None
    connections: dict[str, WebSocket] = field(default_factory=dict)
    spectator_ids: set[str] = field(default_factory=set)
    sfx_last_sent: dict[str, float] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def __post_init__(self) -> None:
        if not self.players:
            self.players = {
                ColorSide.WHITE.value: PlayerState(
                    player_id="pending-white",
                    color=ColorSide.WHITE,
                    hand=deal_starting_hand(),
                ),
                ColorSide.BLACK.value: PlayerState(
                    player_id="pending-black",
                    color=ColorSide.BLACK,
                    hand=deal_starting_hand(),
                ),
            }

    def color_to_move(self) -> ColorSide:
        return ColorSide.WHITE if self.board.turn == chess.WHITE else ColorSide.BLACK

    def get_opponent_color(self, color: ColorSide) -> ColorSide:
        return ColorSide.BLACK if color == ColorSide.WHITE else ColorSide.WHITE

    def state_view_for(self, viewer_id: str) -> dict[str, Any]:
        """Serialize room state without leaking hidden hands or face-down trap IDs."""
        viewer_color = self.player_id_to_color.get(viewer_id)
        players_view: dict[str, Any] = {}
        for side_key, state in self.players.items():
            is_owner = viewer_color is not None and state.color == viewer_color
            trap_view = get_hidden_trap_view(state).model_dump(mode="json")
            if is_owner:
                players_view[side_key] = {
                    **state.model_dump(mode="json"),
                    "trap_view": trap_view,
                }
            else:
                players_view[side_key] = {
                    "player_id": state.player_id,
                    "color": state.color.value,
                    "hand_count": len(state.hand),
                    "momentum": state.momentum,
                    "trap_view": trap_view,
                    "shielded_square": state.shielded_square,
                    "forced_piece_type": state.forced_piece_type,
                    "persona": state.persona.value,
                    "tone": state.tone.value,
                    "muted": state.muted,
                    "text_only": state.text_only,
                    "tilt_score": state.tilt_score,
                }

        viewer_state = (
            self.players[viewer_color.value] if viewer_color is not None else None
        )
        is_smoked = bool(
            viewer_color is not None
            and viewer_color.value == self.smoke_active_for
            and self.smoke_masked_fen is not None
        )
        hide_last_move = is_smoked or bool(
            viewer_state is not None and viewer_state.smoke_hidden_last_move
        )

        return {
            "room_id": self.room_id,
            "fen": (
                self.smoke_masked_fen
                if is_smoked and self.smoke_masked_fen is not None
                else self.board.fen()
            ),
            "turn": self.color_to_move().value,
            "turn_number": self.turn_number,
            "move_count": len(self.board.move_stack),
            "last_move_card_altered": self.last_move_card_altered,
            "last_turn_ply_count": self.last_turn_ply_count,
            "card_played_this_turn": self.card_played_this_turn,
            "last_taxed_ply": self.last_taxed_ply,
            "is_check": False if is_smoked else self.board.is_check(),
            "is_game_over": self.board.is_game_over(),
            "last_move_uci": None if hide_last_move else self.last_move_uci,
            "eval": None if is_smoked else self.last_move_eval,
            "smoke_active": is_smoked,
            "smoke_pending": self.smoke_pending_color is not None,
            "smoke_pending_color": self.smoke_pending_color,
            "smoke_active_for": self.smoke_active_for,
            "llm_calls_used": self.llm_calls_used,
            "players": players_view,
            "spectator_count": len(self.spectator_ids),
            "traps_triggered": self.traps_triggered,
            "most_chaotic_card": self.most_chaotic_card_label(),
            "biggest_choke": (
                self.biggest_choke.model_dump(mode="json")
                if self.biggest_choke is not None
                else None
            ),
        }

    def most_chaotic_card_label(self) -> str:
        if not self.cards_played:
            return "None"
        top_card, _count = Counter(self.cards_played).most_common(1)[0]
        return top_card.value.replace("_", " ").title()


class GameManager:
    """Coordinates rooms, move/card execution, traps, drafts, and async broadcasts."""

    def __init__(
        self,
        engine: ChessEngine,
        commentator: Commentator,
        voice: VoiceService | None = None,
    ) -> None:
        self._engine = engine
        self._commentator = commentator
        self._voice = voice
        self._rooms: dict[str, GameRoom] = {}
        self._bg_tasks: set[asyncio.Task[None]] = set()

    def get_or_create_room(self, room_id: str) -> GameRoom:
        room = self._rooms.get(room_id)
        if room is None:
            room = GameRoom(room_id=room_id)
            self._rooms[room_id] = room
        return room

    def get_room(self, room_id: str) -> GameRoom | None:
        return self._rooms.get(room_id)

    async def connect(
        self,
        room_id: str,
        player_id: str,
        role: Literal["player", "spectator"],
        websocket: WebSocket,
        *,
        preferred_color: ColorSide | None = None,
    ) -> GameRoom:
        """Accept a WebSocket connection and seat as White, Black, or spectator."""
        await websocket.accept()
        room = self.get_or_create_room(room_id)
        async with room.lock:
            room.connections[player_id] = websocket
            if role == "player":
                if player_id not in room.player_id_to_color:
                    chosen_seat: ColorSide | None = None
                    if preferred_color is not None:
                        seat_owner = room.players[preferred_color.value].player_id
                        if (
                            seat_owner == f"pending-{preferred_color.value}"
                            or seat_owner not in room.connections
                        ):
                            chosen_seat = preferred_color
                    if chosen_seat is None:
                        for candidate in (ColorSide.WHITE, ColorSide.BLACK):
                            seat_owner = room.players[candidate.value].player_id
                            if (
                                seat_owner == f"pending-{candidate.value}"
                                or seat_owner not in room.connections
                            ):
                                chosen_seat = candidate
                                break

                    if chosen_seat is not None:
                        old_owner = room.players[chosen_seat.value].player_id
                        if old_owner != f"pending-{chosen_seat.value}":
                            room.player_id_to_color.pop(old_owner, None)
                        room.players[chosen_seat.value] = room.players[
                            chosen_seat.value
                        ].model_copy(update={"player_id": player_id})
                        room.player_id_to_color[player_id] = chosen_seat
                        room.spectator_ids.discard(player_id)
                    else:
                        # Room already has 2 live players; demote gracefully to spectator.
                        room.spectator_ids.add(player_id)
            else:
                room.spectator_ids.add(player_id)

        await self.broadcast_state(room)
        return room

    async def disconnect(self, room_id: str, player_id: str) -> None:
        """Remove a disconnected socket and free its seat without crashing the room."""
        room = self._rooms.get(room_id)
        if room is None:
            return
        async with room.lock:
            room.connections.pop(player_id, None)
            room.spectator_ids.discard(player_id)
            room.sfx_last_sent.pop(player_id, None)
            seat = room.player_id_to_color.pop(player_id, None)
            if seat is not None and room.players[seat.value].player_id == player_id:
                room.players[seat.value] = room.players[seat.value].model_copy(
                    update={"player_id": f"pending-{seat.value}"}
                )

    async def _send_json(self, websocket: WebSocket, message: WSServerMessage) -> bool:
        try:
            await websocket.send_json(message.model_dump(mode="json"))
            return True
        except Exception:  # noqa: BLE001
            return False

    async def _send_to_player(
        self, room: GameRoom, player_id: str, message: WSServerMessage
    ) -> None:
        ws = room.connections.get(player_id)
        if ws is None:
            return
        ok = await self._send_json(ws, message)
        if not ok:
            room.connections.pop(player_id, None)

    async def send_error(self, room_id: str, player_id: str, detail: str) -> None:
        room = self._rooms.get(room_id)
        if room is None:
            return
        await self._send_to_player(
            room,
            player_id,
            WSServerMessage(
                type=WSMessageType.ERROR,
                room_id=room_id,
                payload={"message": detail},
            ),
        )

    async def broadcast(self, room: GameRoom, message: WSServerMessage) -> None:
        dead_ids: list[str] = []
        for conn_id, ws in list(room.connections.items()):
            ok = await self._send_json(ws, message)
            if not ok:
                dead_ids.append(conn_id)
        for conn_id in dead_ids:
            room.connections.pop(conn_id, None)
            room.spectator_ids.discard(conn_id)

    async def broadcast_state(self, room: GameRoom) -> None:
        dead_ids: list[str] = []
        for conn_id, ws in list(room.connections.items()):
            msg = WSServerMessage(
                type=WSMessageType.GAME_STATE,
                room_id=room.room_id,
                payload=room.state_view_for(conn_id),
            )
            if not await self._send_json(ws, msg):
                dead_ids.append(conn_id)
        for conn_id in dead_ids:
            room.connections.pop(conn_id, None)
            room.spectator_ids.discard(conn_id)

    def _schedule_commentary(
        self,
        room: GameRoom,
        event: MoveEvent,
        *,
        persona: PersonaId,
        tone: ToneMode,
        muted: bool,
        fake_blunder: bool = False,
    ) -> None:
        if muted or room.llm_calls_used >= MAX_LLM_CALLS_PER_GAME:
            # Commentator can still return cached/fallback lines without LLM calls.
            pass

        async def _run() -> None:
            try:
                line = await self._commentator.generate_commentary(
                    event,
                    persona=persona,
                    tone=tone,
                    muted=muted,
                    fake_blunder=fake_blunder,
                )
                room.llm_calls_used = min(
                    MAX_LLM_CALLS_PER_GAME,
                    self._commentator.get_llm_calls_used(room.room_id),
                )
                if line is not None:
                    room.last_commentary_text = line.text
                    payload = line.model_dump(mode="json")
                    if self._voice is not None and not muted:
                        audio_id = await self._voice.synthesize(line.text, persona)
                        if audio_id is not None:
                            payload["audio_url"] = f"/api/voice/{audio_id}"
                    await self.broadcast(
                        room,
                        WSServerMessage(
                            type=WSMessageType.COMMENTARY,
                            room_id=room.room_id,
                            payload=payload,
                        ),
                    )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Commentary broadcast failed in %s: %s", room.room_id, exc
                )

        task = asyncio.create_task(_run())
        self._bg_tasks.add(task)
        task.add_done_callback(self._bg_tasks.discard)

    def _has_pending_draft(self, room: GameRoom, color: ColorSide) -> bool:
        return any(d.player_color == color for d in room.pending_drafts.values())

    def _require_player(self, room: GameRoom, player_id: str) -> ColorSide:
        color = room.player_id_to_color.get(player_id)
        if color is None:
            raise ValueError("Spectators cannot perform player actions.")
        return color

    # ------------------------------------------------------------------
    # Turn flow: moves, cards, traps, drafts, preferences, spectator SFX
    # ------------------------------------------------------------------

    async def handle_move(self, room_id: str, player_id: str, uci: str) -> None:
        room = self.get_or_create_room(room_id)
        async with room.lock:
            actor_color = self._require_player(room, player_id)
            if room.board.is_game_over():
                raise ValueError("Game is already over.")
            if room.color_to_move() != actor_color:
                raise ValueError("It is not your turn.")

            opponent_color = room.get_opponent_color(actor_color)
            actor_state = room.players[actor_color.value]
            opponent_state = room.players[opponent_color.value]

            try:
                move = chess.Move.from_uci(uci)
            except ValueError as exc:
                raise ValueError(f"Invalid UCI move: {uci}") from exc

            # 1. Enforce active card constraints (shielded_square, loaded_dice, tax_collector).
            allowed, reason = is_move_allowed_by_effects(
                room.board, move, actor_state, opponent_state
            )
            if not allowed:
                if (
                    actor_color.value == room.smoke_active_for
                    or actor_state.smoke_hidden_last_move
                ):
                    room.smoke_active_for = None
                    room.smoke_masked_fen = None
                    room.players[actor_color.value] = actor_state.model_copy(
                        update={"smoke_hidden_last_move": False}
                    )
                    collision_msg = (
                        "Smoke cleared! Your move collided with the hidden piece."
                    )
                    await self.broadcast(
                        room,
                        WSServerMessage(
                            type=WSMessageType.SMOKE_REVEALED,
                            room_id=room.room_id,
                            payload={"reason": "collision", "message": collision_msg},
                        ),
                    )
                    await self.broadcast_state(room)
                    raise ValueError(collision_msg)
                raise ValueError(reason or "Move blocked by active card effect.")

            # 2. Validate legality & evaluate via python-chess + Stockfish
            #    (filter root_moves if a Bodyguard shield is active).
            next_turn = room.turn_number + 1
            excl_before = (
                chess.parse_square(opponent_state.shielded_square)
                if opponent_state.shielded_square is not None
                else None
            )
            excl_after = (
                chess.parse_square(actor_state.shielded_square)
                if (
                    actor_state.shielded_square is not None
                    and move.from_square
                    != chess.parse_square(actor_state.shielded_square)
                )
                else None
            )
            event = await self._engine.analyze_move(
                room.board,
                uci,
                room_id=room.room_id,
                turn_number=next_turn,
                excluded_target_square=excl_before,
                excluded_after_square=excl_after,
            )

            # 3. Commit move and track biggest choke for post-game poster.
            room.board.push(move)
            room.turn_number = next_turn
            room.last_move_eval = event.eval_after
            room.last_move_uci = uci
            if (
                room.biggest_choke is None
                or event.eval_drop > room.biggest_choke.eval_drop
            ) and event.eval_drop > 0:
                room.biggest_choke = event

            # 4. Momentum gain (+1 move, +1 minor / +2 Q or R capture, +1 Comeback Spark).
            captured_type = _piece_type_from_symbol(event.captured_piece)
            mover_gain = calculate_move_momentum(captured_type)
            defender_gain = calculate_defender_comeback(
                is_check=event.is_check,
                lost_piece=event.captured_piece is not None,
            )
            prev_actor_momentum = actor_state.momentum
            prev_opp_momentum = opponent_state.momentum

            actor_state = clear_turn_effects(actor_state)
            # Bodyguard anti-exploit:
            # 1) Moving the shielded piece breaks its shield.
            # 2) Direct or discovered check from the shielded piece breaks its shield.
            shield_broken_msg: str | None = None
            if actor_state.shielded_square is not None:
                shield_sq = chess.parse_square(actor_state.shielded_square)
                if move.from_square == shield_sq:
                    actor_state = actor_state.model_copy(
                        update={"shielded_square": None}
                    )
                    shield_broken_msg = "Shield broke — moving drops Bodyguard"
                elif event.is_check and shield_sq in room.board.checkers():
                    actor_state = actor_state.model_copy(
                        update={"shielded_square": None}
                    )
                    shield_broken_msg = "Shield broke — check breaks Bodyguard"

            # Clear opponent's 1-turn bodyguard shield now that this move has passed it.
            opponent_state = opponent_state.model_copy(update={"shielded_square": None})
            actor_state = apply_momentum_gain(actor_state, mover_gain)
            opponent_state = apply_momentum_gain(opponent_state, defender_gain)

            # Check if the mover just captured the defender's baited piece (+2 Momentum).
            bait_triggered_payload: dict[str, Any] | None = None
            if opponent_state.bait_square is not None:
                baited_sq = opponent_state.bait_square
                if (
                    event.captured_piece is not None
                    and move.to_square == chess.parse_square(baited_sq)
                ):
                    opponent_state = apply_momentum_gain(opponent_state, 2)
                    event = event.model_copy(
                        update={"event_type": EventType.BAIT_TRIGGERED}
                    )
                    bait_triggered_payload = {
                        "owner": opponent_color.value,
                        "square": baited_sq,
                        "bonus": 2,
                        "from_trap": False,
                        "message": f"Took the bait on {baited_sq}! Defender gains +2 Momentum!",
                    }
                # Clear after 1 opponent turn (expires whether captured or not).
                opponent_state = opponent_state.model_copy(update={"bait_square": None})

            room.last_move_mover_gain = mover_gain
            room.last_move_defender_gain = defender_gain
            room.last_move_card_altered = False
            room.last_turn_ply_count = 1
            room.card_played_this_turn = False

            # Smoke Bomb lifecycle: clear smoke after smoked player makes a valid move;
            # activate smoke if the mover had smoke_pending_color set before moving.
            smoke_revealed_payload: dict[str, Any] | None = None
            if room.smoke_active_for == actor_color.value:
                room.smoke_active_for = None
                room.smoke_masked_fen = None
                smoke_revealed_payload = {
                    "reason": "move",
                    "message": "Smoke cleared!",
                }
            if room.smoke_pending_color == actor_color.value:
                room.smoke_pending_color = None
                if event.is_check or event.is_game_over:
                    opponent_state = opponent_state.model_copy(
                        update={"smoke_hidden_last_move": False}
                    )
                    smoke_revealed_payload = {
                        "reason": "check",
                        "message": "Smoke cleared — checks cannot be hidden.",
                    }
                else:
                    room.smoke_active_for = opponent_color.value
                    room.smoke_masked_fen = event.fen_before
                    opponent_state = opponent_state.model_copy(
                        update={"smoke_hidden_last_move": True}
                    )

            # 5. Check & trigger opponent's face-down trap automatically.
            trap_result_payload: dict[str, Any] | None = None
            trap_fizzled_payload: dict[str, Any] | None = None
            tax_applied_payload: dict[str, Any] | None = None
            is_capture = event.captured_piece is not None
            opponent_state, triggered_trap = pop_triggered_trap(
                opponent_state,
                is_capture=is_capture,
                crossed_center=event.crossed_center,
            )
            if triggered_trap is not None:
                (
                    trap_board,
                    trap_owner_state,
                    trap_victim_state,
                    trap_result,
                ) = execute_card_effect(
                    room.board,
                    opponent_state,
                    actor_state,
                    triggered_trap.card_id,
                    last_move_eval=event.eval_after,
                    from_trap=True,
                    last_move_mover_gain=room.last_move_mover_gain,
                    last_move_defender_gain=room.last_move_defender_gain,
                    last_turn_ply_count=room.last_turn_ply_count,
                    last_taxed_ply=room.last_taxed_ply,
                )
                room.board = trap_board
                opponent_state = trap_owner_state
                actor_state = trap_victim_state
                if triggered_trap.card_id == CardId.TAX_COLLECTOR:
                    if not trap_result.success or trap_result.effect_data.get(
                        "fizzled"
                    ):
                        trap_fizzled_payload = trap_result.model_dump(mode="json")
                    else:
                        room.last_taxed_ply = trap_result.effect_data.get("taxed_ply")
                        room.last_move_mover_gain = 0
                        room.last_move_defender_gain = 0
                        room.last_turn_ply_count = 1
                        room.last_move_uci = (
                            room.board.peek().uci() if room.board.move_stack else None
                        )
                        room.turn_number = max(0, room.turn_number - 1)
                        tax_applied_payload = trap_result.model_dump(mode="json")
                elif (
                    triggered_trap.card_id == CardId.LOADED_DICE
                    and not trap_result.success
                ):
                    trap_fizzled_payload = trap_result.model_dump(mode="json")
                elif triggered_trap.card_id == CardId.BAIT and trap_result.success:
                    bait_triggered_payload = {
                        "owner": opponent_color.value,
                        "square": None,
                        "bonus": 2,
                        "from_trap": True,
                        "message": trap_result.message,
                    }
                if trap_result.success:
                    room.traps_triggered += 1
                    event = event.model_copy(
                        update={
                            "trap_flipped": triggered_trap.card_id,
                            "event_type": EventType.TRAP_FLIP,
                        }
                    )
                    trap_result_payload = trap_result.model_dump(mode="json")

            room.players[actor_color.value] = actor_state
            room.players[opponent_color.value] = opponent_state

            # 6. Draft trigger (ONLY on Q/R capture or Momentum transitioning <5 -> 5; max 1 pending).
            draft_offers: list[tuple[str, DraftOffer]] = []
            if not room.board.is_game_over():
                actor_draft_reason = should_trigger_draft(
                    captured_type,
                    prev_momentum=prev_actor_momentum,
                    new_momentum=actor_state.momentum,
                )
                if actor_draft_reason is not None and not self._has_pending_draft(
                    room, actor_color
                ):
                    offer = create_draft_offer(actor_state, reason=actor_draft_reason)
                    room.pending_drafts[offer.offer_id] = offer
                    draft_offers.append((actor_state.player_id, offer))

                defender_draft_reason = should_trigger_draft(
                    None,
                    prev_momentum=prev_opp_momentum,
                    new_momentum=opponent_state.momentum,
                )
                if defender_draft_reason is not None and not self._has_pending_draft(
                    room, opponent_color
                ):
                    offer = create_draft_offer(
                        opponent_state, reason=defender_draft_reason
                    )
                    room.pending_drafts[offer.offer_id] = offer
                    draft_offers.append((opponent_state.player_id, offer))

            # Broadcast immediately so UI updates never stall.
            await self.broadcast_state(room)
            if smoke_revealed_payload is not None:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.SMOKE_REVEALED,
                        room_id=room.room_id,
                        payload=smoke_revealed_payload,
                    ),
                )
            if shield_broken_msg is not None:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.CARD_FIZZLED,
                        room_id=room.room_id,
                        payload={
                            "card_id": CardId.BODYGUARD.value,
                            "actor": actor_color.value,
                            "message": shield_broken_msg,
                        },
                    ),
                )
            if trap_result_payload is not None:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.TRAP_EVENT,
                        room_id=room.room_id,
                        payload=trap_result_payload,
                    ),
                )
            if tax_applied_payload is not None:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.TAX_APPLIED,
                        room_id=room.room_id,
                        payload=tax_applied_payload,
                    ),
                )
            if trap_fizzled_payload is not None:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.TRAP_FIZZLED,
                        room_id=room.room_id,
                        payload=trap_fizzled_payload,
                    ),
                )
            if bait_triggered_payload is not None:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.BAIT_TRIGGERED,
                        room_id=room.room_id,
                        payload=bait_triggered_payload,
                    ),
                )
            for target_player_id, offer in draft_offers:
                await self._send_to_player(
                    room,
                    target_player_id,
                    WSServerMessage(
                        type=WSMessageType.DRAFT_OFFER,
                        room_id=room.room_id,
                        payload=offer.model_dump(mode="json"),
                    ),
                )
            if event.is_game_over:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.GAME_OVER,
                        room_id=room.room_id,
                        payload={
                            "result": room.board.result(),
                            "traps_triggered": room.traps_triggered,
                            "most_chaotic_card": room.most_chaotic_card_label(),
                            "biggest_choke": (
                                room.biggest_choke.model_dump(mode="json")
                                if room.biggest_choke is not None
                                else None
                            ),
                        },
                    ),
                )

            # 7. Async commentary trigger (never blocks move updates).
            self._schedule_commentary(
                room,
                event,
                persona=actor_state.persona,
                tone=actor_state.tone,
                muted=actor_state.muted,
            )

    async def handle_play_card(
        self,
        room_id: str,
        player_id: str,
        card_id: CardId,
        *,
        target_square: str | None = None,
        second_move_uci: str | None = None,
        last_move_eval: float | None = None,
    ) -> None:
        room = self.get_or_create_room(room_id)
        async with room.lock:
            actor_color = self._require_player(room, player_id)
            opponent_color = room.get_opponent_color(actor_color)
            actor_state = room.players[actor_color.value]
            opponent_state = room.players[opponent_color.value]

            if room.color_to_move() != actor_color:
                raise ValueError("Cards can only be played on your turn.")
            if room.card_played_this_turn:
                raise ValueError("You can only play or set 1 card per turn.")

            eval_for_xray = (
                last_move_eval if last_move_eval is not None else room.last_move_eval
            )
            next_board, next_actor, next_opponent, result = play_card(
                room.board,
                actor_state,
                opponent_state,
                card_id,
                target_square=target_square,
                second_move_uci=second_move_uci,
                last_move_eval=eval_for_xray,
                last_move_mover_gain=room.last_move_mover_gain,
                last_move_defender_gain=room.last_move_defender_gain,
                last_turn_ply_count=room.last_turn_ply_count,
                last_taxed_ply=room.last_taxed_ply,
            )
            if not result.success:
                if result.effect_data.get("fizzled"):
                    await self.broadcast(
                        room,
                        WSServerMessage(
                            type=WSMessageType.CARD_FIZZLED,
                            room_id=room.room_id,
                            payload=result.model_dump(mode="json"),
                        ),
                    )
                    return
                raise ValueError(result.message)

            room.board = next_board
            room.cards_played.append(card_id)
            if card_id == CardId.DOUBLE_TAP:
                room.last_move_card_altered = True
                room.last_turn_ply_count = 2
            if card_id == CardId.SMOKE_BOMB:
                # Defer actual masking until the caster completes their chess move this turn.
                room.smoke_pending_color = actor_color.value
                next_opponent = next_opponent.model_copy(
                    update={"smoke_hidden_last_move": False}
                )
                smoke_cleared_by_xray = False
            elif card_id == CardId.X_RAY:
                if room.smoke_active_for == actor_color.value:
                    room.smoke_active_for = None
                    room.smoke_masked_fen = None
                    smoke_cleared_by_xray = True
                else:
                    smoke_cleared_by_xray = False
            else:
                smoke_cleared_by_xray = False
            if card_id == CardId.TAX_COLLECTOR:
                room.smoke_pending_color = None
                room.smoke_active_for = None
                room.smoke_masked_fen = None
                room.last_move_uci = (
                    room.board.peek().uci() if room.board.move_stack else None
                )
                room.last_taxed_ply = result.effect_data.get("taxed_ply")
                room.last_move_mover_gain = 0
                room.last_move_defender_gain = 0
                room.last_move_card_altered = False
                room.last_turn_ply_count = 1
                room.card_played_this_turn = False
                room.turn_number = max(0, room.turn_number - 1)
            else:
                room.card_played_this_turn = True
                if card_id == CardId.DOUBLE_TAP and second_move_uci is not None:
                    room.last_move_uci = second_move_uci
            room.players[actor_color.value] = next_actor
            room.players[opponent_color.value] = next_opponent

            await self.broadcast_state(room)
            if smoke_cleared_by_xray:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.SMOKE_REVEALED,
                        room_id=room.room_id,
                        payload={
                            "reason": "x_ray",
                            "message": "X-Ray pierced the Smoke Bomb!",
                        },
                    ),
                )
            if card_id == CardId.X_RAY:
                # Keep X-Ray's Stockfish eval and revealed trap strictly private to the caster.
                await self._send_to_player(
                    room,
                    player_id,
                    WSServerMessage(
                        type=WSMessageType.CARD_RESULT,
                        room_id=room.room_id,
                        payload=result.model_dump(mode="json"),
                    ),
                )
                redacted = result.model_copy(
                    update={
                        "message": "Used X-Ray to scan the position!",
                        "effect_data": {
                            "cleared_smoke": result.effect_data.get(
                                "cleared_smoke", False
                            ),
                            "cleared_gaslight": result.effect_data.get(
                                "cleared_gaslight", True
                            ),
                        },
                    }
                )
                redacted_msg = WSServerMessage(
                    type=WSMessageType.CARD_RESULT,
                    room_id=room.room_id,
                    payload=redacted.model_dump(mode="json"),
                )
                for conn_id, ws in list(room.connections.items()):
                    if conn_id == player_id:
                        continue
                    await self._send_json(ws, redacted_msg)
            else:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.CARD_RESULT,
                        room_id=room.room_id,
                        payload=result.model_dump(mode="json"),
                    ),
                )
            if card_id == CardId.TAX_COLLECTOR:
                msg_type = (
                    WSMessageType.CARD_FIZZLED
                    if result.effect_data.get("fizzled")
                    else WSMessageType.TAX_APPLIED
                )
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=msg_type,
                        room_id=room.room_id,
                        payload=result.model_dump(mode="json"),
                    ),
                )
            if result.trigger_fake_blunder:
                await self.broadcast(
                    room,
                    WSServerMessage(
                        type=WSMessageType.BLUNDER_FLASH,
                        room_id=room.room_id,
                        payload={
                            "target": opponent_color.value,
                            "fake": True,
                        },
                    ),
                )

            card_event = MoveEvent(
                room_id=room.room_id,
                turn_number=max(1, room.turn_number),
                actor=actor_color,
                san="CARD",
                uci=room.last_move_uci or "a1a1",
                fen_before=room.board.fen(),
                fen_after=room.board.fen(),
                card_played=card_id,
                event_type=EventType.CARD_PLAY,
            )
            self._schedule_commentary(
                room,
                card_event,
                persona=next_actor.persona,
                tone=next_actor.tone,
                muted=next_actor.muted,
                fake_blunder=result.trigger_fake_blunder,
            )

    async def handle_set_trap(
        self, room_id: str, player_id: str, card_id: CardId
    ) -> None:
        room = self.get_or_create_room(room_id)
        async with room.lock:
            actor_color = self._require_player(room, player_id)
            if room.color_to_move() != actor_color:
                raise ValueError("Traps can only be set on your turn.")
            if room.card_played_this_turn:
                raise ValueError("You can only play or set 1 card per turn.")
            actor_state = room.players[actor_color.value]
            updated = place_trap(
                actor_state,
                card_id,
                turn_number=max(1, room.turn_number),
            )
            room.players[actor_color.value] = updated
            room.card_played_this_turn = True
            await self.broadcast_state(room)

    async def handle_pick_draft(
        self,
        room_id: str,
        player_id: str,
        offer_id: str,
        chosen_card: CardId,
        discard_card: CardId | None = None,
    ) -> None:
        room = self.get_or_create_room(room_id)
        async with room.lock:
            actor_color = self._require_player(room, player_id)
            offer = room.pending_drafts.get(offer_id)
            if offer is None:
                raise ValueError(f"Draft offer '{offer_id}' not found.")
            if offer.player_color != actor_color:
                raise ValueError("Draft offer belongs to the other player.")

            updated = apply_draft_pick(
                room.players[actor_color.value],
                offer,
                chosen_card,
                discard_card=discard_card,
            )
            room.players[actor_color.value] = updated
            room.pending_drafts.pop(offer_id, None)
            await self.broadcast_state(room)

    async def handle_update_prefs(
        self,
        room_id: str,
        player_id: str,
        *,
        persona: PersonaId | None = None,
        tone: ToneMode | None = None,
        muted: bool | None = None,
        text_only: bool | None = None,
    ) -> None:
        room = self.get_or_create_room(room_id)
        async with room.lock:
            actor_color = self._require_player(room, player_id)
            state = room.players[actor_color.value]
            updates: dict[str, Any] = {}
            if persona is not None:
                updates["persona"] = persona
            if tone is not None:
                updates["tone"] = tone
            if muted is not None:
                updates["muted"] = muted
            if text_only is not None:
                updates["text_only"] = text_only
            if updates:
                room.players[actor_color.value] = state.model_copy(update=updates)
            await self.broadcast_state(room)

    async def handle_spectator_sfx(
        self, room_id: str, sender_id: str, sfx: str
    ) -> None:
        if sfx not in ALLOWED_SPECTATOR_SFX:
            raise ValueError(f"Unsupported SFX '{sfx}'.")
        room = self.get_or_create_room(room_id)
        async with room.lock:
            now = time.monotonic()
            last_sent = room.sfx_last_sent.get(sender_id, 0.0)
            if now - last_sent < SPECTATOR_SFX_COOLDOWN_SECONDS:
                raise ValueError("SFX rate limited. Please wait a moment.")
            room.sfx_last_sent[sender_id] = now

            await self.broadcast(
                room,
                WSServerMessage(
                    type=WSMessageType.COMMENTARY,
                    room_id=room.room_id,
                    payload={
                        "type": "spectator_sfx",
                        "sender_id": sender_id,
                        "sfx": sfx,
                    },
                ),
            )

    async def handle_rematch(self, room_id: str, player_id: str) -> None:
        """Reset a room cleanly for a fresh rematch while keeping seated players."""
        room = self.get_or_create_room(room_id)
        async with room.lock:
            self._require_player(room, player_id)
            room.board = chess.Board()
            room.pending_drafts.clear()
            room.turn_number = 0
            room.llm_calls_used = 0
            room.biggest_choke = None
            room.traps_triggered = 0
            room.cards_played.clear()
            room.last_commentary_text = None
            room.last_move_eval = None
            room.last_move_uci = None
            room.last_taxed_ply = None
            room.last_move_mover_gain = 0
            room.last_move_defender_gain = 0
            room.last_move_card_altered = False
            room.last_turn_ply_count = 1
            room.card_played_this_turn = False
            room.smoke_pending_color = None
            room.smoke_active_for = None
            room.smoke_masked_fen = None
            self._commentator.reset_room(room.room_id)

            for side_key, old_state in room.players.items():
                room.players[side_key] = PlayerState(
                    player_id=old_state.player_id,
                    color=old_state.color,
                    hand=deal_starting_hand(),
                    persona=old_state.persona,
                    tone=old_state.tone,
                    muted=old_state.muted,
                    text_only=old_state.text_only,
                )

            await self.broadcast_state(room)

    def build_poster_stats(self, room_id: str) -> PosterStats | None:
        """Build a PosterStats snapshot for the post-game verdict poster endpoint."""
        room = self._rooms.get(room_id)
        if room is None:
            return None
        if room.board.is_checkmate():
            winner = "BLACK WINS" if room.board.turn == chess.WHITE else "WHITE WINS"
            reason = "Checkmate"
        elif room.board.is_stalemate():
            winner = "DRAW"
            reason = "Stalemate"
        elif room.board.is_insufficient_material():
            winner = "DRAW"
            reason = "Insufficient Material"
        elif room.board.is_game_over():
            winner = "DRAW"
            reason = f"Result: {room.board.result()}"
        else:
            winner = "MATCH IN PROGRESS"
            reason = "Live Snapshot"
        return PosterStats(
            room_id=room.room_id,
            fen=room.board.fen(),
            winner_label=winner,
            reason=reason,
            turn_number=room.turn_number,
            biggest_choke=room.biggest_choke,
            traps_triggered=room.traps_triggered,
            most_chaotic_card=room.most_chaotic_card_label(),
            verdict_line=room.last_commentary_text,
        )
