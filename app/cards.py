"""Pure Rule Breaker card, Momentum, drafting, and trap logic using python-chess."""

from __future__ import annotations

import random
import uuid
from typing import Literal

import chess

from app.models import (
    ActiveTrap,
    CardActionResult,
    CardDef,
    CardFamily,
    CardId,
    ColorSide,
    DraftOffer,
    HiddenTrapView,
    PlayerState,
    TrapTrigger,
)

MAX_MOMENTUM = 5
MAX_HAND_SIZE = 3
STARTING_HAND_SIZE = 3
TRAP_SET_COST = 1
DRAFT_INTERVAL_TURNS = (
    0  # Disabled; drafts trigger on Q/R capture or hitting 5 Momentum.
)

PIECE_VALUES: dict[chess.PieceType, int] = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}

TRAP_TRIGGERS_BY_CARD: dict[CardId, tuple[TrapTrigger, ...]] = {
    CardId.TAX_COLLECTOR: (TrapTrigger.ON_CAPTURE, TrapTrigger.ON_CROSS_CENTER),
    CardId.BODYGUARD: (TrapTrigger.ON_CROSS_CENTER,),
    CardId.BAIT: (TrapTrigger.ON_CAPTURE,),
    CardId.GASLIGHT_SIGNAL: (TrapTrigger.ON_CAPTURE, TrapTrigger.ON_CROSS_CENTER),
    CardId.LOADED_DICE: (TrapTrigger.ON_CAPTURE, TrapTrigger.ON_CROSS_CENTER),
}

MAJOR_PIECES: frozenset[chess.PieceType] = frozenset({chess.QUEEN, chess.ROOK})
MINOR_OR_PAWN_PIECES: frozenset[chess.PieceType] = frozenset(
    {chess.PAWN, chess.KNIGHT, chess.BISHOP}
)

CARD_DECK: dict[CardId, CardDef] = {
    CardId.TAX_COLLECTOR: CardDef(
        id=CardId.TAX_COLLECTOR,
        name="Tax Collector",
        family=CardFamily.TIME,
        cost=2,
        description="Undo opponent's last move; they must pick a different legal move.",
    ),
    CardId.DOUBLE_TAP: CardDef(
        id=CardId.DOUBLE_TAP,
        name="Double Tap",
        family=CardFamily.TIME,
        cost=3,
        description="Move the same pawn twice in one turn if legal; cannot capture twice.",
        trap_eligible=False,
    ),
    CardId.BAIT: CardDef(
        id=CardId.BAIT,
        name="Bait",
        family=CardFamily.SPACE,
        cost=1,
        description="Mark 1 friendly non-King piece as bait; if captured next turn, gain +2 Momentum.",
    ),
    CardId.BODYGUARD: CardDef(
        id=CardId.BODYGUARD,
        name="Bodyguard",
        family=CardFamily.SPACE,
        cost=2,
        description="Shields 1 friendly piece until your next turn. Moving it breaks the shield.",
    ),
    CardId.SMOKE_BOMB: CardDef(
        id=CardId.SMOKE_BOMB,
        name="Smoke Bomb",
        family=CardFamily.VISION,
        cost=2,
        description="Hides your next move from the opponent. Checks clear the smoke.",
        trap_eligible=False,
    ),
    CardId.X_RAY: CardDef(
        id=CardId.X_RAY,
        name="X-Ray",
        family=CardFamily.VISION,
        cost=1,
        description="Clear fog/gaslight, reveal Stockfish eval, and peek opponent's trap.",
        trap_eligible=False,
    ),
    CardId.GASLIGHT_SIGNAL: CardDef(
        id=CardId.GASLIGHT_SIGNAL,
        name="Gaslight Signal",
        family=CardFamily.BLUFF,
        cost=1,
        description="Trigger a fake red blunder flash and commentary on the opponent.",
    ),
    CardId.LOADED_DICE: CardDef(
        id=CardId.LOADED_DICE,
        name="Loaded Dice",
        family=CardFamily.BLUFF,
        cost=2,
        description="Force opponent to move a randomly chosen piece type if legal.",
    ),
}


def _color_to_chess(color: ColorSide) -> chess.Color:
    return chess.WHITE if color == ColorSide.WHITE else chess.BLACK


def _piece_type_name(piece_type: chess.PieceType) -> str:
    return chess.piece_name(piece_type)


def get_card_def(card_id: CardId) -> CardDef:
    """Return the static definition for a card ID."""
    return CARD_DECK[card_id]


# ---------------------------------------------------------------------------
# Momentum economy
# ---------------------------------------------------------------------------


def clamp_momentum(value: int) -> int:
    """Clamp Momentum to the valid [0, 5] range."""
    return max(0, min(MAX_MOMENTUM, value))


def calculate_move_momentum(captured_piece_type: chess.PieceType | None) -> int:
    """Calculate Momentum gained by the mover for a single legal move."""
    gain = 1  # Base +1 per normal move
    if captured_piece_type in MAJOR_PIECES:
        gain += 2
    elif captured_piece_type in MINOR_OR_PAWN_PIECES:
        gain += 1
    return gain


def calculate_defender_comeback(is_check: bool, lost_piece: bool) -> int:
    """Calculate Comeback Spark Momentum for the defender."""
    return 1 if (is_check or lost_piece) else 0


def apply_momentum_gain(player: PlayerState, gain: int) -> PlayerState:
    """Return an updated PlayerState with Momentum clamped to [0, 5]."""
    return player.model_copy(
        update={"momentum": clamp_momentum(player.momentum + gain)}
    )


# ---------------------------------------------------------------------------
# Drafting & hands
# ---------------------------------------------------------------------------


def deal_starting_hand(rng: random.Random | None = None) -> list[CardId]:
    """Deal 3 unique random cards from the deck."""
    chooser = rng if rng is not None else random.Random()
    return chooser.sample(list(CARD_DECK.keys()), k=STARTING_HAND_SIZE)


def did_hit_max_momentum(prev_momentum: int, new_momentum: int) -> bool:
    """Return True when Momentum transitions strictly from <5 to 5."""
    return prev_momentum < MAX_MOMENTUM and new_momentum >= MAX_MOMENTUM


def should_trigger_draft(
    captured_piece_type: chess.PieceType | None,
    *,
    prev_momentum: int = 0,
    new_momentum: int = 0,
) -> Literal["major_capture", "momentum_full"] | None:
    """Return draft trigger reason on Q/R capture or hitting 5 Momentum (<5 -> 5)."""
    if captured_piece_type in MAJOR_PIECES:
        return "major_capture"
    if did_hit_max_momentum(prev_momentum, new_momentum):
        return "momentum_full"
    return None


def create_draft_offer(
    player: PlayerState,
    reason: Literal["major_capture", "momentum_full"],
    rng: random.Random | None = None,
    offer_id: str | None = None,
) -> DraftOffer:
    """Create a 2-card random draft offer for a player."""
    chooser = rng if rng is not None else random.Random()
    options = chooser.sample(list(CARD_DECK.keys()), k=2)
    return DraftOffer(
        offer_id=offer_id or uuid.uuid4().hex[:12],
        player_color=player.color,
        options=options,
        requires_discard=len(player.hand) >= MAX_HAND_SIZE,
        reason=reason,
    )


def apply_draft_pick(
    player: PlayerState,
    offer: DraftOffer,
    chosen_card: CardId,
    discard_card: CardId | None = None,
) -> PlayerState:
    """Apply a player's draft pick, discarding one card if their hand is full."""
    if chosen_card not in offer.options:
        raise ValueError(f"Chosen card '{chosen_card}' is not in draft offer.")

    new_hand = list(player.hand)
    if len(new_hand) >= MAX_HAND_SIZE:
        if discard_card is None:
            raise ValueError("Hand is full; discard_card is required.")
        if discard_card not in new_hand:
            raise ValueError(f"Discard card '{discard_card}' is not in hand.")
        new_hand.remove(discard_card)

    new_hand.append(chosen_card)
    return player.model_copy(update={"hand": new_hand})


# ---------------------------------------------------------------------------
# Face-down trap slot
# ---------------------------------------------------------------------------


def get_hidden_trap_view(player: PlayerState) -> HiddenTrapView:
    """Project a trap slot safely for the opponent (never leaks card ID)."""
    if player.active_trap is None:
        return HiddenTrapView(armed=False, armed_on_turn=None)
    return HiddenTrapView(
        armed=True,
        armed_on_turn=player.active_trap.armed_on_turn,
    )


def place_trap(
    player: PlayerState,
    card_id: CardId,
    turn_number: int,
) -> PlayerState:
    """Spend 1 Momentum to arm a card from hand face-down in the trap slot."""
    if player.active_trap is not None:
        raise ValueError("Trap slot is already occupied.")
    if card_id not in player.hand:
        raise ValueError(f"Card '{card_id}' is not in hand.")
    if not get_card_def(card_id).trap_eligible:
        raise ValueError(f"Card '{card_id}' cannot be set as a trap (active-only).")
    if player.momentum < TRAP_SET_COST:
        raise ValueError(f"Need {TRAP_SET_COST} Momentum to set a trap.")

    new_hand = list(player.hand)
    new_hand.remove(card_id)
    trap = ActiveTrap(
        card_id=card_id,
        owner=player.color,
        armed_on_turn=turn_number,
        triggers=TRAP_TRIGGERS_BY_CARD[card_id],
    )
    return player.model_copy(
        update={
            "hand": new_hand,
            "momentum": player.momentum - TRAP_SET_COST,
            "active_trap": trap,
        }
    )


def did_cross_center(color: ColorSide, move: chess.Move) -> bool:
    """Return True if a move crosses into the opponent's half of the board."""
    from_rank = chess.square_rank(move.from_square)
    to_rank = chess.square_rank(move.to_square)
    if color == ColorSide.WHITE:
        return from_rank <= 3 and to_rank >= 4
    return from_rank >= 4 and to_rank <= 3


def should_trigger_trap(
    trap: ActiveTrap,
    *,
    is_capture: bool,
    crossed_center: bool,
) -> bool:
    """Return True if an opponent action satisfies any trigger on the trap."""
    if is_capture and TrapTrigger.ON_CAPTURE in trap.triggers:
        return True
    return bool(crossed_center and TrapTrigger.ON_CROSS_CENTER in trap.triggers)


def pop_triggered_trap(
    defender: PlayerState,
    *,
    is_capture: bool,
    crossed_center: bool,
) -> tuple[PlayerState, ActiveTrap | None]:
    """Pop and return the defender's trap if triggered, else leave it armed."""
    trap = defender.active_trap
    if trap is None:
        return defender, None
    if not should_trigger_trap(
        trap, is_capture=is_capture, crossed_center=crossed_center
    ):
        return defender, None
    return defender.model_copy(update={"active_trap": None}), trap


# ---------------------------------------------------------------------------
# Move constraint validation (keeps board state legal)
# ---------------------------------------------------------------------------


def is_move_allowed_by_effects(
    board: chess.Board,
    move: chess.Move,
    actor_state: PlayerState,
    defender_state: PlayerState,
) -> tuple[bool, str | None]:
    """Validate active card constraints on an otherwise legal chess move."""
    if move not in board.legal_moves:
        return False, "Move is not legal in the current position."

    if (
        actor_state.banned_move_uci is not None
        and move.uci() == actor_state.banned_move_uci
    ):
        has_other_move = any(
            m.uci() != actor_state.banned_move_uci for m in board.legal_moves
        )
        if has_other_move:
            return (
                False,
                f"Tax Collector banned {actor_state.banned_move_uci}; play a different move.",
            )

    if defender_state.shielded_square is not None:
        shield_sq = chess.parse_square(defender_state.shielded_square)
        if move.to_square == shield_sq and board.is_capture(move):
            # Check & Legality Always Win: bypass shield if capturing it is the
            # ONLY legal way out of check.
            if board.is_check():
                other_escape_exists = any(
                    not (m.to_square == shield_sq and board.is_capture(m))
                    for m in board.legal_moves
                )
                if not other_escape_exists:
                    return True, None
            return False, "Piece is protected by Bodyguard"

    if actor_state.forced_piece_type is not None:
        matching_moves = [
            m
            for m in board.legal_moves
            if (p := board.piece_at(m.from_square)) is not None
            and p.piece_type == actor_state.forced_piece_type
        ]
        if matching_moves:
            moved_piece = board.piece_at(move.from_square)
            if (
                moved_piece is None
                or moved_piece.piece_type != actor_state.forced_piece_type
            ):
                piece_label = _piece_type_name(actor_state.forced_piece_type)
                return False, f"Loaded Dice requires moving a {piece_label}."

    return True, None


def clear_turn_effects(player: PlayerState) -> PlayerState:
    """Clear single-turn effects on the player who just completed their move.

    Note: `shielded_square` is intentionally preserved here because it protects
    this player's piece during the *opponent's* upcoming turn.
    """
    return player.model_copy(
        update={
            "forced_piece_type": None,
            "banned_move_uci": None,
            "smoke_hidden_last_move": False,
        }
    )


# ---------------------------------------------------------------------------
# Card handlers (always return safe, legal boards)
# ---------------------------------------------------------------------------


def _fail(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    card_id: CardId,
    message: str,
    from_trap: bool,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    return (
        board.copy(),
        actor,
        opponent,
        CardActionResult(
            card_id=card_id,
            actor=actor.color,
            success=False,
            message=message,
            fen_after=board.fen(),
            from_trap=from_trap,
        ),
    )


def _handle_tax_collector(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    *,
    from_trap: bool,
    last_move_mover_gain: int = 0,
    last_move_defender_gain: int = 0,
    last_turn_ply_count: int = 1,
    last_taxed_ply: int | None = None,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    if not board.move_stack:
        return _fail(
            board,
            actor,
            opponent,
            CardId.TAX_COLLECTOR,
            "No previous move to undo.",
            from_trap,
        )

    taxed_ply = board.ply()
    if last_taxed_ply is not None and last_taxed_ply == taxed_ply:
        return _fail(
            board,
            actor,
            opponent,
            CardId.TAX_COLLECTOR,
            "Cannot tax the same move twice.",
            from_trap,
        )

    plies_to_pop = max(1, min(last_turn_ply_count, len(board.move_stack)))
    next_board = board.copy()
    popped_moves: list[chess.Move] = []
    for _ in range(plies_to_pop):
        popped_moves.append(next_board.pop())
    # The first move of the rewound turn is the last move popped.
    first_undone = popped_moves[-1]
    taxed_move_uci = first_undone.uci()

    if not next_board.is_valid():
        return _fail(
            board,
            actor,
            opponent,
            CardId.TAX_COLLECTOR,
            "Undo would result in an invalid board.",
            from_trap,
        )

    # Revert Momentum deltas caused by the popped move before charging card cost.
    rolled_back_opponent = apply_momentum_gain(opponent, -last_move_mover_gain)
    rolled_back_actor = apply_momentum_gain(actor, -last_move_defender_gain)

    alternatives = [
        m.uci() for m in next_board.legal_moves if m.uci() != taxed_move_uci
    ]
    if not alternatives:
        # Fizzle safely and refund card + Momentum (no soft-lock).
        return (
            board.copy(),
            actor,
            opponent,
            CardActionResult(
                card_id=CardId.TAX_COLLECTOR,
                actor=actor.color,
                success=False,
                message=(
                    f"Tax Collector fizzled: {taxed_move_uci} was the only legal move "
                    "(refunded)."
                ),
                fen_after=board.fen(),
                effect_data={
                    "taxed_move_uci": taxed_move_uci,
                    "taxed_ply": taxed_ply,
                    "banned_move_uci": None,
                    "fizzled": True,
                    "refund": True,
                    "alternatives_count": 0,
                },
                from_trap=from_trap,
            ),
        )

    next_opponent = rolled_back_opponent.model_copy(
        update={"banned_move_uci": taxed_move_uci}
    )
    ply_note = " (full Double Tap turn)" if plies_to_pop == 2 else ""
    return (
        next_board,
        rolled_back_actor,
        next_opponent,
        CardActionResult(
            card_id=CardId.TAX_COLLECTOR,
            actor=actor.color,
            success=True,
            message=f"Undid {taxed_move_uci}{ply_note}; opponent must play a different move.",
            fen_after=next_board.fen(),
            effect_data={
                "taxed_move_uci": taxed_move_uci,
                "undone_uci": taxed_move_uci,
                "taxed_ply": taxed_ply,
                "plies_popped": plies_to_pop,
                "banned_move_uci": taxed_move_uci,
                "fizzled": False,
                "refund": False,
                "alternatives_count": len(alternatives),
            },
            from_trap=from_trap,
        ),
    )


def _handle_double_tap(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    *,
    second_move_uci: str | None,
    from_trap: bool,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    if second_move_uci is None:
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Double Tap requires a second pawn move UCI.",
            from_trap,
        )
    if not board.move_stack:
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Double Tap requires a preceding pawn move.",
            from_trap,
        )

    actor_color = _color_to_chess(actor.color)
    last_move = board.peek()
    if last_move.promotion is not None:
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Double Tap cannot follow a pawn promotion.",
            from_trap,
        )
    if board.is_check():
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Double Tap cannot be used when the first move gave check.",
            from_trap,
        )
    moved_piece = board.piece_at(last_move.to_square)
    if (
        moved_piece is None
        or moved_piece.piece_type != chess.PAWN
        or moved_piece.color != actor_color
    ):
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Your last move must be a pawn move to use Double Tap.",
            from_trap,
        )

    try:
        second_move = chess.Move.from_uci(second_move_uci)
    except ValueError:
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Invalid UCI notation for second pawn move.",
            from_trap,
        )

    if second_move.from_square != last_move.to_square:
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Second move must use the same pawn that just moved.",
            from_trap,
        )

    # Evaluate legality with actor's turn on a scratch copy.
    prev_board = board.copy()
    prev_board.pop()
    first_was_capture = prev_board.is_capture(last_move)

    test_board = board.copy()
    original_turn = test_board.turn
    test_board.turn = actor_color

    if second_move not in test_board.legal_moves:
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Second pawn move is not legal.",
            from_trap,
        )

    second_is_capture = test_board.is_capture(second_move)
    if first_was_capture and second_is_capture:
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Double Tap cannot capture twice in one turn.",
            from_trap,
        )

    test_board.push(second_move)
    test_board.turn = not actor_color
    if not test_board.is_valid():
        return _fail(
            board,
            actor,
            opponent,
            CardId.DOUBLE_TAP,
            "Second pawn move would leave the board invalid.",
            from_trap,
        )

    # Ensure opponent king wasn't placed in an impossible dual-check state.
    if original_turn == actor_color:
        test_board.turn = not actor_color

    return (
        test_board,
        actor,
        opponent,
        CardActionResult(
            card_id=CardId.DOUBLE_TAP,
            actor=actor.color,
            success=True,
            message=f"Double Tap moved pawn again: {second_move_uci}.",
            fen_after=test_board.fen(),
            effect_data={
                "first_move_uci": last_move.uci(),
                "second_move_uci": second_move_uci,
            },
            from_trap=from_trap,
        ),
    )


def _handle_bait(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    *,
    target_square: str | None,
    from_trap: bool,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    if from_trap:
        next_actor = apply_momentum_gain(actor, 2)
        return (
            board.copy(),
            next_actor,
            opponent,
            CardActionResult(
                card_id=CardId.BAIT,
                actor=actor.color,
                success=True,
                message="Bait trap sprung! Gained +2 Momentum.",
                fen_after=board.fen(),
                effect_data={"bait_bonus": 2, "from_trap": True},
                from_trap=True,
            ),
        )

    if target_square is None:
        return _fail(
            board,
            actor,
            opponent,
            CardId.BAIT,
            "Bait requires a target_square.",
            from_trap,
        )

    sq = chess.parse_square(target_square)
    piece = board.piece_at(sq)
    actor_color = _color_to_chess(actor.color)
    if piece is None or piece.color != actor_color:
        return _fail(
            board,
            actor,
            opponent,
            CardId.BAIT,
            f"No friendly piece on {target_square}.",
            from_trap,
        )
    if piece.piece_type == chess.KING:
        return _fail(
            board,
            actor,
            opponent,
            CardId.BAIT,
            "Bait cannot target the King.",
            from_trap,
        )

    if target_square == actor.shielded_square:
        return _fail(
            board,
            actor,
            opponent,
            CardId.BAIT,
            f"Square {target_square} already has a Bodyguard shield.",
            from_trap,
        )

    next_actor = actor.model_copy(update={"bait_square": target_square})
    return (
        board.copy(),
        next_actor,
        opponent,
        CardActionResult(
            card_id=CardId.BAIT,
            actor=actor.color,
            success=True,
            message=f"Set bait on {piece.symbol()} ({target_square}) — +2 Momentum if captured!",
            fen_after=board.fen(),
            effect_data={"bait_square": target_square},
            from_trap=False,
        ),
    )


def _handle_bodyguard(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    *,
    target_square: str | None,
    from_trap: bool,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    actor_color = _color_to_chess(actor.color)

    if from_trap and target_square is None:
        # Trap variant shields the defender's highest-value non-King piece.
        best_sq: int | None = None
        best_val = -1
        for sq_idx, p_obj in board.piece_map().items():
            if p_obj.color != actor_color or p_obj.piece_type == chess.KING:
                continue
            sq_name = chess.square_name(sq_idx)
            if sq_name == actor.bait_square:
                continue
            val = PIECE_VALUES.get(p_obj.piece_type, 0)
            if val > best_val:
                best_val = val
                best_sq = sq_idx
        if best_sq is None:
            return _fail(
                board,
                actor,
                opponent,
                CardId.BODYGUARD,
                "No eligible piece to shield.",
                from_trap,
            )
        target_square = chess.square_name(best_sq)

    if target_square is None:
        return _fail(
            board,
            actor,
            opponent,
            CardId.BODYGUARD,
            "Bodyguard requires a target_square.",
            from_trap,
        )

    sq = chess.parse_square(target_square)
    piece = board.piece_at(sq)
    if piece is None or piece.color != actor_color:
        return _fail(
            board,
            actor,
            opponent,
            CardId.BODYGUARD,
            f"No friendly piece on {target_square}.",
            from_trap,
        )
    if piece.piece_type == chess.KING:
        return _fail(
            board,
            actor,
            opponent,
            CardId.BODYGUARD,
            "Bodyguard cannot shield the King.",
            from_trap,
        )
    if target_square == actor.bait_square:
        return _fail(
            board,
            actor,
            opponent,
            CardId.BODYGUARD,
            f"Square {target_square} already has Bait active.",
            from_trap,
        )

    next_actor = actor.model_copy(update={"shielded_square": target_square})
    return (
        board.copy(),
        next_actor,
        opponent,
        CardActionResult(
            card_id=CardId.BODYGUARD,
            actor=actor.color,
            success=True,
            message=f"Shielded {piece.symbol()} on {target_square} for 1 turn.",
            fen_after=board.fen(),
            effect_data={"shielded_square": target_square},
            from_trap=from_trap,
        ),
    )


def _handle_smoke_bomb(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    *,
    from_trap: bool,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    next_opponent = opponent.model_copy(update={"smoke_hidden_last_move": True})
    return (
        board.copy(),
        actor,
        next_opponent,
        CardActionResult(
            card_id=CardId.SMOKE_BOMB,
            actor=actor.color,
            success=True,
            message="Last move hidden from opponent for 1 turn.",
            fen_after=board.fen(),
            effect_data={"smoke_hidden": True},
            from_trap=from_trap,
        ),
    )


def _handle_x_ray(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    *,
    last_move_eval: float | None,
    from_trap: bool,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    # Hard counter: clear Smoke Bomb fog, reveal Stockfish eval, and reveal opponent's trap.
    next_actor = actor.model_copy(update={"smoke_hidden_last_move": False})
    revealed_trap = (
        opponent.active_trap.card_id.value if opponent.active_trap is not None else None
    )
    eval_msg = (
        f"Stockfish eval: {last_move_eval:+.2f}"
        if last_move_eval is not None
        else "Stockfish eval pending"
    )
    trap_msg = (
        f" | Trap revealed: {revealed_trap.replace('_', ' ').title()}"
        if revealed_trap
        else " | No trap armed"
    )
    return (
        board.copy(),
        next_actor,
        opponent,
        CardActionResult(
            card_id=CardId.X_RAY,
            actor=actor.color,
            success=True,
            message=f"X-Ray cleared fog & gaslight! {eval_msg}{trap_msg}.",
            fen_after=board.fen(),
            effect_data={
                "revealed_eval": last_move_eval,
                "revealed_trap": revealed_trap,
                "cleared_smoke": actor.smoke_hidden_last_move,
                "cleared_gaslight": True,
            },
            from_trap=from_trap,
        ),
    )


def _handle_gaslight_signal(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    *,
    from_trap: bool,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    next_opponent = opponent.model_copy(
        update={"tilt_score": min(100, opponent.tilt_score + 10)}
    )
    return (
        board.copy(),
        actor,
        next_opponent,
        CardActionResult(
            card_id=CardId.GASLIGHT_SIGNAL,
            actor=actor.color,
            success=True,
            message="Deployed fake blunder flash on opponent!",
            fen_after=board.fen(),
            effect_data={"fake_blunder": True},
            trigger_fake_blunder=True,
            from_trap=from_trap,
        ),
    )


def _handle_loaded_dice(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    *,
    rng: random.Random,
    from_trap: bool,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    opp_board = board.copy()
    opp_board.turn = _color_to_chess(opponent.color)
    legal_moves = list(opp_board.legal_moves)
    if len(legal_moves) <= 1 or opp_board.is_check():
        # Avoid soft-locking when opponent has only 1 legal move or forced check evasion.
        return (
            board.copy(),
            actor,
            opponent,
            CardActionResult(
                card_id=CardId.LOADED_DICE,
                actor=actor.color,
                success=False,
                message="Loaded Dice fizzled (forced check evasion or single legal move).",
                fen_after=board.fen(),
                effect_data={"fizzled": True, "refund": True},
                from_trap=from_trap,
            ),
        )

    available_types = sorted(
        {
            piece.piece_type
            for move in legal_moves
            if (piece := opp_board.piece_at(move.from_square)) is not None
        }
    )
    if not available_types:
        return _fail(
            board,
            actor,
            opponent,
            CardId.LOADED_DICE,
            "Opponent has no legal moves to constrain.",
            from_trap,
        )

    forced_type = rng.choice(available_types)
    piece_label = _piece_type_name(forced_type)
    next_opponent = opponent.model_copy(update={"forced_piece_type": forced_type})
    return (
        board.copy(),
        actor,
        next_opponent,
        CardActionResult(
            card_id=CardId.LOADED_DICE,
            actor=actor.color,
            success=True,
            message=f"Loaded Dice forces opponent to move a {piece_label}.",
            fen_after=board.fen(),
            effect_data={
                "forced_piece_type": forced_type,
                "forced_piece_name": piece_label,
            },
            from_trap=from_trap,
        ),
    )


def execute_card_effect(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    card_id: CardId,
    *,
    target_square: str | None = None,
    second_move_uci: str | None = None,
    last_move_eval: float | None = None,
    from_trap: bool = False,
    rng: random.Random | None = None,
    last_move_mover_gain: int = 0,
    last_move_defender_gain: int = 0,
    last_turn_ply_count: int = 1,
    last_taxed_ply: int | None = None,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    """Execute a card effect safely. Never leaves an illegal chess.Board."""
    chooser = rng if rng is not None else random.Random()

    if card_id == CardId.TAX_COLLECTOR:
        return _handle_tax_collector(
            board,
            actor,
            opponent,
            from_trap=from_trap,
            last_move_mover_gain=last_move_mover_gain,
            last_move_defender_gain=last_move_defender_gain,
            last_turn_ply_count=last_turn_ply_count,
            last_taxed_ply=last_taxed_ply,
        )
    if card_id == CardId.DOUBLE_TAP:
        return _handle_double_tap(
            board,
            actor,
            opponent,
            second_move_uci=second_move_uci,
            from_trap=from_trap,
        )
    if card_id == CardId.BAIT:
        return _handle_bait(
            board,
            actor,
            opponent,
            target_square=target_square,
            from_trap=from_trap,
        )
    if card_id == CardId.BODYGUARD:
        return _handle_bodyguard(
            board,
            actor,
            opponent,
            target_square=target_square,
            from_trap=from_trap,
        )
    if card_id == CardId.SMOKE_BOMB:
        return _handle_smoke_bomb(board, actor, opponent, from_trap=from_trap)
    if card_id == CardId.X_RAY:
        return _handle_x_ray(
            board,
            actor,
            opponent,
            last_move_eval=last_move_eval,
            from_trap=from_trap,
        )
    if card_id == CardId.GASLIGHT_SIGNAL:
        return _handle_gaslight_signal(board, actor, opponent, from_trap=from_trap)
    return _handle_loaded_dice(board, actor, opponent, rng=chooser, from_trap=from_trap)


def play_card(
    board: chess.Board,
    actor: PlayerState,
    opponent: PlayerState,
    card_id: CardId,
    *,
    target_square: str | None = None,
    second_move_uci: str | None = None,
    last_move_eval: float | None = None,
    rng: random.Random | None = None,
    last_move_mover_gain: int = 0,
    last_move_defender_gain: int = 0,
    last_turn_ply_count: int = 1,
    last_taxed_ply: int | None = None,
) -> tuple[chess.Board, PlayerState, PlayerState, CardActionResult]:
    """Validate ownership/Momentum, execute a card, and commit cost only on success."""
    card_def = get_card_def(card_id)
    if card_id not in actor.hand:
        return _fail(
            board,
            actor,
            opponent,
            card_id,
            f"Card '{card_id}' is not in hand.",
            from_trap=False,
        )
    if actor.momentum < card_def.cost:
        return _fail(
            board,
            actor,
            opponent,
            card_id,
            f"Need {card_def.cost} Momentum to play {card_def.name}.",
            from_trap=False,
        )

    next_board, next_actor, next_opponent, result = execute_card_effect(
        board,
        actor,
        opponent,
        card_id,
        target_square=target_square,
        second_move_uci=second_move_uci,
        last_move_eval=last_move_eval,
        from_trap=False,
        rng=rng,
        last_move_mover_gain=last_move_mover_gain,
        last_move_defender_gain=last_move_defender_gain,
        last_turn_ply_count=last_turn_ply_count,
        last_taxed_ply=last_taxed_ply,
    )
    if not result.success:
        return board.copy(), actor, opponent, result

    # After Momentum rollback (e.g. tax_collector reverting Comeback Spark),
    # ensure the caster still has enough Momentum to pay the card cost.
    if next_actor.momentum < card_def.cost:
        return _fail(
            board,
            actor,
            opponent,
            card_id,
            f"Need {card_def.cost} Momentum after rollback to play {card_def.name}.",
            from_trap=False,
        )

    new_hand = list(next_actor.hand)
    new_hand.remove(card_id)
    next_actor = next_actor.model_copy(
        update={
            "hand": new_hand,
            "momentum": next_actor.momentum - card_def.cost,
        }
    )
    return next_board, next_actor, next_opponent, result
