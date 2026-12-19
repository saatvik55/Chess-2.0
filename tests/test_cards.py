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
    assert should_trigger_draft(1, None) is None
    assert should_trigger_draft(4, None) == "interval"
    assert should_trigger_draft(2, chess.QUEEN) == "major_capture"
    assert should_trigger_draft(3, chess.ROOK) == "major_capture"

    player = _make_player(hand=[CardId.X_RAY, CardId.BODYGUARD, CardId.SMOKE_BOMB])
    offer = create_draft_offer(player, reason="interval", rng=random.Random(7))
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


def test_panic_button_never_swaps_pinned_pawns() -> None:
    # White pawn on e2 is pinned by Black rook on e8 to White king on e1.
    board = chess.Board("4r3/8/8/8/8/8/P3P3/4K3 w - - 0 1")
    white = _make_player(ColorSide.WHITE, hand=[CardId.PANIC_BUTTON], momentum=2)
    black = _make_player(ColorSide.BLACK)

    next_board, _w, _b, result = execute_card_effect(
        board, white, black, CardId.PANIC_BUTTON, rng=random.Random(1)
    )
    assert result.success is False
    assert next_board.fen() == board.fen()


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
    assert reason is not None and "shielded" in reason.lower()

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


def test_tax_collector_double_tax_and_card_altered_guards() -> None:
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

    _, w_alt, _, res_alt = play_card(
        board,
        white,
        black,
        CardId.TAX_COLLECTOR,
        last_move_card_altered=True,
    )
    assert res_alt.success is False
    assert "card-altered" in res_alt.message.lower()
    assert CardId.TAX_COLLECTOR in w_alt.hand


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
    assert res.success is True
    assert res.effect_data["fizzled"] is True
    assert next_b.banned_move_uci is None
    assert next_w.momentum == 1
    assert rewound.turn == chess.BLACK
