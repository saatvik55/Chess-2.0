"""Deterministic unit tests for app/cards.py."""

from __future__ import annotations

import random

import chess
import pytest

from app.cards import (
    CARD_DECK,
    apply_draft_pick,
    apply_momentum_gain,
    calculate_defender_comeback,
    calculate_move_momentum,
    create_draft_offer,
    deal_starting_hand,
    did_cross_center,
    execute_card_effect,
    get_hidden_trap_view,
    is_move_allowed_by_effects,
    place_trap,
    play_card,
    pop_triggered_trap,
    should_trigger_draft,
)
from app.models import CardId, ColorSide, PlayerState


def _make_player(
    color: ColorSide = ColorSide.WHITE,
    hand: list[CardId] | None = None,
    momentum: int = 5,
) -> PlayerState:
    return PlayerState(
        player_id=f"test-{color.value}",
        color=color,
        hand=list(hand) if hand is not None else [],
        momentum=momentum,
    )


def test_deck_has_eight_cards_across_four_families() -> None:
    assert len(CARD_DECK) == 8
    families = {card.family for card in CARD_DECK.values()}
    assert len(families) == 4


def test_deal_starting_hand_unique_three_cards() -> None:
    rng = random.Random(42)
    hand = deal_starting_hand(rng=rng)
    assert len(hand) == 3
    assert len(set(hand)) == 3


def test_momentum_economy_and_clamping() -> None:
    assert calculate_move_momentum(None) == 1
    assert calculate_move_momentum(chess.PAWN) == 2
    assert calculate_move_momentum(chess.KNIGHT) == 2
    assert calculate_move_momentum(chess.BISHOP) == 2
    assert calculate_move_momentum(chess.ROOK) == 3
    assert calculate_move_momentum(chess.QUEEN) == 3

    assert calculate_defender_comeback(is_check=False, lost_piece=False) == 0
    assert calculate_defender_comeback(is_check=True, lost_piece=False) == 1
    assert calculate_defender_comeback(is_check=False, lost_piece=True) == 1

    p = _make_player(momentum=4)
    assert apply_momentum_gain(p, 5).momentum == 5
    assert apply_momentum_gain(p, -10).momentum == 0


def test_draft_triggers_and_full_hand_discard() -> None:
    assert should_trigger_draft(None, prev_momentum=2, new_momentum=3) is None
    assert should_trigger_draft(None, prev_momentum=5, new_momentum=5) is None
    assert (
        should_trigger_draft(None, prev_momentum=4, new_momentum=5) == "momentum_full"
    )
    assert (
        should_trigger_draft(chess.QUEEN, prev_momentum=1, new_momentum=4)
        == "major_capture"
    )
    assert (
        should_trigger_draft(chess.ROOK, prev_momentum=1, new_momentum=4)
        == "major_capture"
    )

    player = _make_player(hand=[CardId.X_RAY, CardId.BODYGUARD, CardId.SMOKE_BOMB])
    offer = create_draft_offer(player, reason="momentum_full", rng=random.Random(7))
    assert len(offer.options) == 2
    assert offer.requires_discard is True

    with pytest.raises(ValueError, match="discard_card is required"):
        apply_draft_pick(player, offer, chosen_card=offer.options[0])

    chosen = offer.options[0]
    discard = next(c for c in player.hand if c != chosen)
    updated = apply_draft_pick(
        player,
        offer,
        chosen_card=chosen,
        discard_card=discard,
    )
    assert len(updated.hand) == 3
    assert discard not in updated.hand
    assert chosen in updated.hand


def test_trap_placement_projection_and_trigger() -> None:
    player = _make_player(hand=[CardId.GASLIGHT_SIGNAL], momentum=2)
    armed = place_trap(player, CardId.GASLIGHT_SIGNAL, turn_number=3)
    assert armed.momentum == 1
    assert armed.hand == []
    assert armed.active_trap is not None

    hidden = get_hidden_trap_view(armed)
    assert hidden.armed is True
    assert hidden.armed_on_turn == 3
    assert not hasattr(hidden, "card_id")

    assert did_cross_center(ColorSide.WHITE, chess.Move.from_uci("e4e5")) is True
    assert did_cross_center(ColorSide.WHITE, chess.Move.from_uci("e2e4")) is False

    after, popped = pop_triggered_trap(armed, is_capture=False, crossed_center=False)
    assert popped is None
    assert after.active_trap is not None

    after, popped = pop_triggered_trap(armed, is_capture=True, crossed_center=False)
    assert popped is not None
    assert popped.card_id == CardId.GASLIGHT_SIGNAL
    assert after.active_trap is None


def test_bait_valid_and_invalid_targets() -> None:
    board = chess.Board()
    white = _make_player(ColorSide.WHITE, hand=[CardId.BAIT], momentum=3)
    black = _make_player(ColorSide.BLACK)

    # Missing target_square -> fail cleanly
    _, w_miss, _, res_miss = play_card(board, white, black, CardId.BAIT)
    assert res_miss.success is False
    assert CardId.BAIT in w_miss.hand
    assert w_miss.momentum == 3

    # Empty square -> fail cleanly
    _, w_empty, _, res_empty = play_card(
        board, white, black, CardId.BAIT, target_square="e4"
    )
    assert res_empty.success is False
    assert CardId.BAIT in w_empty.hand

    # Enemy piece -> fail cleanly
    _, w_enemy, _, res_enemy = play_card(
        board, white, black, CardId.BAIT, target_square="e7"
    )
    assert res_enemy.success is False
    assert CardId.BAIT in w_enemy.hand

    # Friendly King -> fail cleanly
    _, w_king, _, res_king = play_card(
        board, white, black, CardId.BAIT, target_square="e1"
    )
    assert res_king.success is False
    assert CardId.BAIT in w_king.hand

    # Valid friendly non-King piece (e2 pawn) -> success, costs 1 Momentum
    next_board, w_ok, _b_ok, res_ok = play_card(
        board, white, black, CardId.BAIT, target_square="e2"
    )
    assert res_ok.success is True
    assert w_ok.bait_square == "e2"
    assert w_ok.momentum == 2
    assert CardId.BAIT not in w_ok.hand
    assert next_board.fen() == board.fen()


def test_bait_trap_grants_bonus_momentum_clamped_at_five() -> None:
    board = chess.Board()
    white = _make_player(ColorSide.WHITE, hand=[], momentum=4)
    black = _make_player(ColorSide.BLACK)

    _, w_after, _, res = execute_card_effect(
        board, white, black, CardId.BAIT, from_trap=True
    )
    assert res.success is True
    assert res.effect_data["bait_bonus"] == 2
    assert w_after.momentum == 5


def test_double_tap_blocks_illegal_double_capture() -> None:
    board = chess.Board("4k3/8/8/4p3/3p4/4P3/8/4K3 w - - 0 1")
    # First move: White captures d4 pawn (e3xd4).
    board.push_san("exd4")
    white = _make_player(ColorSide.WHITE, hand=[CardId.DOUBLE_TAP], momentum=5)
    black = _make_player(ColorSide.BLACK)

    # Attempt second capture on e5 (d4xe5) — must fail!
    _next, _w, _b, result = play_card(
        board,
        white,
        black,
        CardId.DOUBLE_TAP,
        second_move_uci="d4e5",
    )
    assert result.success is False
    assert "capture twice" in result.message.lower()


def test_bodyguard_blocks_capture_and_tax_collector_undoes() -> None:
    board = chess.Board()
    board.push_uci("e2e4")
    board.push_uci("d7d5")

    white = _make_player(ColorSide.WHITE, hand=[CardId.BODYGUARD, CardId.TAX_COLLECTOR])
    black = _make_player(ColorSide.BLACK)

    # Shield White pawn on e4.
    board, white, black, shield_res = play_card(
        board, white, black, CardId.BODYGUARD, target_square="e4"
    )
    assert shield_res.success is True
    assert white.shielded_square == "e4"

    # Pretend it's Black's turn trying to capture e4.
    test_board = board.copy()
    test_board.turn = chess.BLACK
    allowed, reason = is_move_allowed_by_effects(
        test_board, chess.Move.from_uci("d5e4"), black, white
    )
    assert allowed is False
    assert reason == "Piece is protected by Bodyguard"

    # Tax Collector undoes Black's d7d5 and forbids repeating it.
    undone_board, white, black, undo_res = play_card(
        board, white, black, CardId.TAX_COLLECTOR
    )
    assert undo_res.success is True
    assert black.banned_move_uci == "d7d5"
    assert undone_board.fen() != board.fen()


def test_tax_collector_empty_stack_and_insufficient_momentum() -> None:
    board = chess.Board()
    white = _make_player(ColorSide.WHITE, hand=[CardId.TAX_COLLECTOR], momentum=5)
    black = _make_player(ColorSide.BLACK, momentum=1)

    next_board, next_w, _next_b, res = play_card(
        board, white, black, CardId.TAX_COLLECTOR
    )
    assert res.success is False
    assert "no previous move" in res.message.lower()
    assert CardId.TAX_COLLECTOR in next_w.hand
    assert next_w.momentum == 5
    assert next_board.fen() == board.fen()

    board.push_uci("e2e4")
    low_mom_black = _make_player(
        ColorSide.BLACK, hand=[CardId.TAX_COLLECTOR], momentum=1
    )
    _, still_b, _, res_low = play_card(
        board, low_mom_black, white, CardId.TAX_COLLECTOR
    )
    assert res_low.success is False
    assert "momentum" in res_low.message.lower()
    assert CardId.TAX_COLLECTOR in still_b.hand
    assert still_b.momentum == 1


def test_tax_collector_double_tax_and_ply_count_rollback() -> None:
    board = chess.Board()
    board.push_uci("e2e4")
    board.push_uci("d7d5")
    white = _make_player(ColorSide.WHITE, hand=[CardId.TAX_COLLECTOR], momentum=4)
    black = _make_player(ColorSide.BLACK, momentum=2)

    _, w_same, _, res_dup = play_card(
        board,
        white,
        black,
        CardId.TAX_COLLECTOR,
        last_taxed_ply=board.ply(),
    )
    assert res_dup.success is False
    assert "same move twice" in res_dup.message.lower()
    assert CardId.TAX_COLLECTOR in w_same.hand

    # Atomic 2-ply rollback of a Double Tap turn (e.g., Black pushed d7d5 then d5d4).
    dt_board = chess.Board("4k3/3p4/8/8/8/8/8/4K3 b - - 0 1")
    dt_board.push_uci("d7d5")
    dt_board.turn = chess.BLACK
    dt_board.push_uci("d5d4")
    white_dt = _make_player(ColorSide.WHITE, hand=[CardId.TAX_COLLECTOR], momentum=4)
    black_dt = _make_player(ColorSide.BLACK, momentum=3)

    rewound, w_after, b_after, res_dt = play_card(
        dt_board,
        white_dt,
        black_dt,
        CardId.TAX_COLLECTOR,
        last_turn_ply_count=2,
    )
    assert res_dt.success is True
    assert res_dt.effect_data["plies_popped"] == 2
    assert b_after.banned_move_uci == "d7d5"
    assert rewound.turn == chess.BLACK
    assert w_after.momentum == 2


def test_active_only_cards_rejected_as_traps() -> None:
    for active_card in (CardId.DOUBLE_TAP, CardId.SMOKE_BOMB, CardId.X_RAY):
        player = _make_player(hand=[active_card], momentum=3)
        with pytest.raises(ValueError, match="active-only"):
            place_trap(player, active_card, turn_number=1)


def test_bodyguard_and_bait_square_exclusivity() -> None:
    board = chess.Board()
    white = _make_player(
        ColorSide.WHITE, hand=[CardId.BODYGUARD, CardId.BAIT], momentum=5
    )
    black = _make_player(ColorSide.BLACK)

    board, white, black, res_shield = play_card(
        board, white, black, CardId.BODYGUARD, target_square="e2"
    )
    assert res_shield.success is True
    assert white.shielded_square == "e2"

    _, white_after, _, res_bait = play_card(
        board, white, black, CardId.BAIT, target_square="e2"
    )
    assert res_bait.success is False
    assert "shield" in res_bait.message.lower()
    assert CardId.BAIT in white_after.hand


def test_bodyguard_bypassed_when_only_check_evasion() -> None:
    # Black king on h8 is checked by White rook on h7; f7 covers g8 & g7, so only Kxh7 is legal.
    board = chess.Board("7k/5K1R/8/8/8/8/8/8 b - - 0 1")
    legal = [m.uci() for m in board.legal_moves]
    assert legal == ["h8h7"]

    white = _make_player(ColorSide.WHITE, momentum=2).model_copy(
        update={"shielded_square": "h7"}
    )
    black = _make_player(ColorSide.BLACK, momentum=2)
    allowed, reason = is_move_allowed_by_effects(
        board, chess.Move.from_uci("h8h7"), black, white
    )
    assert allowed is True
    assert reason is None


def test_engine_evaluate_board_filters_shielded_root_moves() -> None:
    import asyncio

    from app.engine import ChessEngine

    captured_kwargs: dict[str, object] = {}

    class FakeEngine:
        async def analyse(self, _board: chess.Board, _limit: object, **kwargs: object):
            captured_kwargs.update(kwargs)
            return {}

    eng = ChessEngine()
    eng._engine = FakeEngine()  # type: ignore[assignment]

    # Black pawn on d5 can capture White pawn on e4 (shielded).
    board = chess.Board("4k3/8/8/3p4/4P3/8/8/4K3 b - - 0 1")
    e4 = chess.parse_square("e4")
    _ = asyncio.run(eng.evaluate_board(board, excluded_target_square=e4))

    root_moves = captured_kwargs.get("root_moves")
    assert isinstance(root_moves, list)
    assert all(m.to_square != e4 for m in root_moves)


def test_x_ray_clears_smoke_and_reveals_trap() -> None:
    board = chess.Board()
    white = _make_player(ColorSide.WHITE, hand=[CardId.X_RAY], momentum=3).model_copy(
        update={"smoke_hidden_last_move": True}
    )
    black_armed = place_trap(
        _make_player(ColorSide.BLACK, hand=[CardId.TAX_COLLECTOR], momentum=3),
        CardId.TAX_COLLECTOR,
        turn_number=2,
    )
    _, next_w, _, res = play_card(
        board, white, black_armed, CardId.X_RAY, last_move_eval=1.25
    )
    assert res.success is True
    assert next_w.smoke_hidden_last_move is False
    assert res.effect_data["revealed_trap"] == "tax_collector"
    assert res.effect_data["revealed_eval"] == 1.25


def test_tax_collector_reverts_momentum_and_restores_castling_and_ep() -> None:
    board_ep = chess.Board("r3k2r/ppp1pppp/8/3pP3/8/8/PPPP1PPP/R3K2R w KQkq d6 0 2")
    castling_before = board_ep.castling_rights
    assert board_ep.ep_square == chess.D6
    board_ep.push_uci("e5d6")  # en passant capture
    assert board_ep.ep_square is None

    black = _make_player(ColorSide.BLACK, hand=[CardId.TAX_COLLECTOR], momentum=4)
    white = _make_player(ColorSide.WHITE, momentum=3)

    rewound, next_b, next_w, res = play_card(
        board_ep,
        black,
        white,
        CardId.TAX_COLLECTOR,
        last_move_mover_gain=2,
        last_move_defender_gain=1,
    )
    assert res.success is True
    assert rewound.ep_square == chess.D6
    assert rewound.castling_rights == castling_before
    # Black: 4 - 1 (Comeback Spark reverted) - 2 (cost) = 1
    assert next_b.momentum == 1
    # White: 3 - 2 (mover gain reverted) = 1
    assert next_w.momentum == 1
    assert next_w.banned_move_uci == "e5d6"
    assert rewound.turn == chess.WHITE


def test_tax_collector_fizzles_when_only_one_legal_reply() -> None:
    # Black king on h8 has only ONE legal move (h8g8): h7 & g7 are covered by g6/h6.
    board = chess.Board("7k/8/6PK/8/8/8/8/8 b - - 0 1")
    legal_before = [m.uci() for m in board.legal_moves]
    assert legal_before == ["h8g8"]
    board.push_uci("h8g8")

    white = _make_player(ColorSide.WHITE, hand=[CardId.TAX_COLLECTOR], momentum=3)
    black = _make_player(ColorSide.BLACK, momentum=1)

    rewound, next_w, next_b, res = play_card(board, white, black, CardId.TAX_COLLECTOR)
    assert res.success is False
    assert res.effect_data["fizzled"] is True
    assert res.effect_data["refund"] is True
    assert CardId.TAX_COLLECTOR in next_w.hand
    assert next_w.momentum == 3
    assert next_b.banned_move_uci is None
    assert rewound.fen() == board.fen()
