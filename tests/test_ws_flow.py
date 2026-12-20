"""FastAPI TestClient WebSocket smoke test (offline, no Stockfish/Gemini required)."""

from __future__ import annotations

import importlib.util

import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        res = client.get("/health")
        assert res.status_code == 200
        assert res.json() == {"status": "ok"}


def test_ws_join_move_and_momentum() -> None:
    room_id = "smoke-test-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=white-p1&role=player"
        ) as ws_white,
    ):
        init_white = ws_white.receive_json()
        assert init_white["type"] == "game_state"
        assert init_white["payload"]["turn"] == "white"
        assert len(init_white["payload"]["players"]["white"]["hand"]) == 3

        with client.websocket_connect(
            f"/ws/{room_id}?player_id=black-p2&role=player"
        ) as ws_black:
            _ = ws_white.receive_json()  # state update when black joins
            init_black = ws_black.receive_json()
            assert init_black["type"] == "game_state"
            assert len(init_black["payload"]["players"]["black"]["hand"]) == 3

            ws_white.send_json({"type": "MOVE", "uci": "e2e4"})

            after_white = ws_white.receive_json()
            after_black = ws_black.receive_json()
            assert after_white["type"] == "game_state"
            assert after_black["type"] == "game_state"
            assert after_white["payload"]["turn"] == "black"
            assert after_white["payload"]["players"]["white"]["momentum"] == 1
            assert after_black["payload"]["last_move_uci"] == "e2e4"


def test_ws_preferred_color_seats_correctly() -> None:
    room_id = "color-pref-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=b-first&role=player&color=black"
        ) as ws_black,
    ):
        state_b = ws_black.receive_json()
        assert state_b["payload"]["players"]["black"]["player_id"] == "b-first"
        assert state_b["payload"]["players"]["white"]["player_id"] == "pending-white"

        with client.websocket_connect(
            f"/ws/{room_id}?player_id=w-second&role=player&color=white"
        ) as ws_white:
            _ = ws_black.receive_json()
            state_w = ws_white.receive_json()
            assert state_w["payload"]["players"]["white"]["player_id"] == "w-second"
            assert state_w["payload"]["players"]["black"]["player_id"] == "b-first"


def test_ws_disconnected_seat_can_be_reclaimed() -> None:
    room_id = "reclaim-seat-room"
    with TestClient(app) as client:
        with client.websocket_connect(
            f"/ws/{room_id}?player_id=old-white&role=player&color=white"
        ) as ws1:
            _ = ws1.receive_json()
        with client.websocket_connect(
            f"/ws/{room_id}?player_id=old-black&role=player&color=black"
        ) as ws2:
            _ = ws2.receive_json()

        # Both previous players disconnected; a new player MUST get White (not spectator).
        with client.websocket_connect(
            f"/ws/{room_id}?player_id=new-white&role=player&color=white"
        ) as ws3:
            state = ws3.receive_json()
            assert state["payload"]["players"]["white"]["player_id"] == "new-white"
            assert state["payload"]["spectator_count"] == 0


def test_ws_tax_collector_wrong_turn_rejected() -> None:
    from app.main import manager
    from app.models import CardId

    room_id = "tax-wrong-turn-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=b1&role=player&color=black"
        ) as ws_black,
    ):
        _ = ws_white.receive_json()
        _ = ws_white.receive_json()
        _ = ws_black.receive_json()

        room = manager.get_room(room_id)
        assert room is not None
        room.players["black"] = room.players["black"].model_copy(
            update={"hand": [CardId.TAX_COLLECTOR], "momentum": 4}
        )

        ws_black.send_json({"type": "PLAY_CARD", "card_id": "tax_collector"})
        err = ws_black.receive_json()
        assert err["type"] == "error"
        assert "turn" in err["payload"]["message"].lower()
        assert CardId.TAX_COLLECTOR in room.players["black"].hand
        assert room.players["black"].momentum == 4


def test_ws_out_of_turn_play_and_trap_rejected() -> None:
    from app.main import manager
    from app.models import CardId

    room_id = "out-of-turn-cards-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=b1&role=player&color=black"
        ) as ws_black,
    ):
        _ = ws_white.receive_json()
        _ = ws_white.receive_json()
        _ = ws_black.receive_json()

        room = manager.get_room(room_id)
        assert room is not None
        room.players["black"] = room.players["black"].model_copy(
            update={"hand": [CardId.GASLIGHT_SIGNAL], "momentum": 4}
        )

        # Still White's turn: both PLAY_CARD and SET_TRAP by Black must be rejected.
        ws_black.send_json({"type": "PLAY_CARD", "card_id": "gaslight_signal"})
        err_play = ws_black.receive_json()
        assert err_play["type"] == "error"
        assert "turn" in err_play["payload"]["message"].lower()

        ws_black.send_json({"type": "SET_TRAP", "card_id": "gaslight_signal"})
        err_trap = ws_black.receive_json()
        assert err_trap["type"] == "error"
        assert "turn" in err_trap["payload"]["message"].lower()

        assert CardId.GASLIGHT_SIGNAL in room.players["black"].hand
        assert room.players["black"].momentum == 4
        assert room.players["black"].active_trap is None


def test_ws_bait_capture_rewards_momentum_and_expires() -> None:
    from app.main import manager
    from app.models import CardId

    room_id = "bait-capture-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=b1&role=player&color=black"
        ) as ws_black,
    ):
        _ = ws_white.receive_json()
        _ = ws_white.receive_json()
        _ = ws_black.receive_json()

        room = manager.get_room(room_id)
        assert room is not None
        room.board.push_uci("e2e4")
        room.board.push_uci("d7d5")
        room.turn_number = 2
        room.players["white"] = room.players["white"].model_copy(
            update={"hand": [CardId.BAIT], "momentum": 2}
        )

        # White plays Bait on e4 pawn (2 -> 1 Momentum).
        ws_white.send_json(
            {"type": "PLAY_CARD", "card_id": "bait", "target_square": "e4"}
        )
        ws_white.receive_json()  # game_state
        ws_white.receive_json()  # card_result
        ws_black.receive_json()  # game_state
        ws_black.receive_json()  # card_result
        assert room.players["white"].bait_square == "e4"
        assert room.players["white"].momentum == 1

        # Black does NOT see White's bait_square in state projection.
        black_view = room.state_view_for("b1")
        assert "bait_square" not in black_view["players"]["white"]

        # White plays a filler move so it's Black's turn.
        ws_white.send_json({"type": "MOVE", "uci": "g1f3"})
        # Black captures the baited pawn on e4 (d5xe4).
        # White: 1 (before) + 1 (g1f3) + 1 (Comeback Spark) + 2 (bait bonus) = 5 (clamped).
        ws_black.send_json({"type": "MOVE", "uci": "d5e4"})

        # Drain messages until we see bait_triggered (bounded loop).
        saw_bait = False
        for _ in range(12):
            msg = ws_white.receive_json()
            if msg["type"] == "bait_triggered":
                saw_bait = True
                assert msg["payload"]["bonus"] == 2
                assert msg["payload"]["owner"] == "white"
                break
        assert saw_bait is True
        assert room.players["white"].bait_square is None
        assert room.players["white"].momentum == 5


def test_ws_one_card_per_turn_enforced() -> None:
    from app.main import manager
    from app.models import CardId

    room_id = "one-card-turn-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
    ):
        _ = ws_white.receive_json()
        room = manager.get_room(room_id)
        assert room is not None
        room.players["white"] = room.players["white"].model_copy(
            update={"hand": [CardId.X_RAY, CardId.GASLIGHT_SIGNAL], "momentum": 5}
        )

        # First card succeeds.
        ws_white.send_json({"type": "PLAY_CARD", "card_id": "x_ray"})
        for _ in range(5):
            msg = ws_white.receive_json()
            if msg["type"] == "card_result":
                break
        assert room.card_played_this_turn is True

        # Second card on the same turn must be rejected.
        ws_white.send_json({"type": "PLAY_CARD", "card_id": "gaslight_signal"})
        err = ws_white.receive_json()
        assert err["type"] == "error"
        assert "1 card per turn" in err["payload"]["message"].lower()
        assert CardId.GASLIGHT_SIGNAL in room.players["white"].hand


def test_ws_xray_eval_private_to_caster() -> None:
    from app.main import manager
    from app.models import CardId

    room_id = "xray-private-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=b1&role=player&color=black"
        ) as ws_black,
    ):
        _ = ws_white.receive_json()
        _ = ws_white.receive_json()
        _ = ws_black.receive_json()

        room = manager.get_room(room_id)
        assert room is not None
        room.last_move_eval = 1.75
        room.players["white"] = room.players["white"].model_copy(
            update={"hand": [CardId.X_RAY], "momentum": 3}
        )

        ws_white.send_json({"type": "PLAY_CARD", "card_id": "x_ray"})

        w_res = None
        for _ in range(5):
            msg = ws_white.receive_json()
            if msg["type"] == "card_result":
                w_res = msg["payload"]
                break
        b_res = None
        for _ in range(5):
            msg = ws_black.receive_json()
            if msg["type"] == "card_result":
                b_res = msg["payload"]
                break

        assert w_res is not None
        assert b_res is not None
        assert w_res["effect_data"]["revealed_eval"] == 1.75
        assert "revealed_eval" not in b_res["effect_data"]
        assert "revealed_trap" not in b_res["effect_data"]


def _drain_until(ws, target_type: str, limit: int = 12):
    for _ in range(limit):
        msg = ws.receive_json()
        if msg["type"] == target_type:
            return msg
    raise AssertionError(f"Did not receive {target_type} within {limit} messages")


def test_ws_smoke_bomb_masks_fen_and_clears_on_valid_move() -> None:
    from app.main import manager
    from app.models import CardId

    room_id = "smoke-mask-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=b1&role=player&color=black"
        ) as ws_black,
    ):
        _ = ws_white.receive_json()
        _ = ws_white.receive_json()
        _ = ws_black.receive_json()

        room = manager.get_room(room_id)
        assert room is not None
        fen_before = room.board.fen()
        room.players["white"] = room.players["white"].model_copy(
            update={"hand": [CardId.SMOKE_BOMB], "momentum": 3}
        )

        # White plays smoke_bomb, then moves e2e4.
        ws_white.send_json({"type": "PLAY_CARD", "card_id": "smoke_bomb"})
        _ = _drain_until(ws_white, "card_result")
        _ = _drain_until(ws_black, "card_result")
        assert room.smoke_pending_color == "white"

        ws_white.send_json({"type": "MOVE", "uci": "e2e4"})
        w_state = _drain_until(ws_white, "game_state")
        b_state = _drain_until(ws_black, "game_state")

        # Black sees masked FEN & smoke_active=True; White sees real FEN.
        assert b_state["payload"]["fen"] == fen_before
        assert b_state["payload"]["smoke_active"] is True
        assert b_state["payload"]["last_move_uci"] is None
        assert b_state["payload"]["eval"] is None
        assert w_state["payload"]["fen"] == room.board.fen()
        assert w_state["payload"]["smoke_active"] is False

        # Black plays a valid move; smoke clears for the next turn.
        ws_black.send_json({"type": "MOVE", "uci": "d7d5"})
        _ = _drain_until(ws_black, "smoke_revealed")
        assert room.smoke_active_for is None
        assert room.smoke_masked_fen is None


def test_ws_smoke_bomb_cancelled_by_check() -> None:
    import chess

    from app.main import manager
    from app.models import CardId

    room_id = "smoke-check-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=b1&role=player&color=black"
        ) as ws_black,
    ):
        _ = ws_white.receive_json()
        _ = ws_white.receive_json()
        _ = ws_black.receive_json()

        room = manager.get_room(room_id)
        assert room is not None
        room.board = chess.Board("4k3/8/8/8/8/8/8/4K2R w - - 0 1")
        room.players["white"] = room.players["white"].model_copy(
            update={"hand": [CardId.SMOKE_BOMB], "momentum": 3}
        )

        ws_white.send_json({"type": "PLAY_CARD", "card_id": "smoke_bomb"})
        _ = _drain_until(ws_white, "card_result")
        ws_white.send_json({"type": "MOVE", "uci": "h1h8"})
        revealed = _drain_until(ws_black, "smoke_revealed")
        assert revealed["payload"]["reason"] == "check"
        assert (
            revealed["payload"]["message"] == "Smoke cleared — checks cannot be hidden."
        )
        # Momentum NOT refunded: 3 - 2 (smoke_bomb) + 1 (move) = 2
        assert room.players["white"].momentum == 2
        assert room.smoke_active_for is None


def test_ws_smoke_bomb_cleared_by_illegal_collision_and_keeps_turn() -> None:
    import chess

    from app.main import manager

    room_id = "smoke-collision-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=b1&role=player&color=black"
        ) as ws_black,
    ):
        _ = ws_white.receive_json()
        _ = ws_white.receive_json()
        _ = ws_black.receive_json()

        room = manager.get_room(room_id)
        assert room is not None
        # Real board: White rook took Black's f7 pawn; Black still sees old FEN with f7 pawn.
        old_fen = "4k3/5p2/8/8/8/8/8/4K2R w - - 0 1"
        room.board = chess.Board("4k3/5R2/8/8/8/8/8/4K3 b - - 0 1")
        room.smoke_active_for = "black"
        room.smoke_masked_fen = old_fen

        # Black tries to move the now-captured f7 pawn -> illegal collision!
        ws_black.send_json({"type": "MOVE", "uci": "f7f5"})
        revealed = _drain_until(ws_black, "smoke_revealed")
        assert revealed["payload"]["reason"] == "collision"
        assert room.smoke_active_for is None
        assert room.smoke_masked_fen is None
        assert room.color_to_move().value == "black"
        real_state = _drain_until(ws_black, "game_state")
        assert real_state["payload"]["fen"] == room.board.fen()


def test_ws_smoke_bomb_cleared_by_xray() -> None:
    from app.main import manager
    from app.models import CardId

    room_id = "smoke-xray-room"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=b1&role=player&color=black"
        ) as ws_black,
    ):
        _ = ws_white.receive_json()
        _ = ws_white.receive_json()
        _ = ws_black.receive_json()

        room = manager.get_room(room_id)
        assert room is not None
        room.board.push_uci("e2e4")
        room.smoke_active_for = "black"
        room.smoke_masked_fen = (
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        )
        room.players["black"] = room.players["black"].model_copy(
            update={"hand": [CardId.X_RAY], "momentum": 3}
        )

        ws_black.send_json({"type": "PLAY_CARD", "card_id": "x_ray"})
        revealed = _drain_until(ws_black, "smoke_revealed")
        assert revealed["payload"]["reason"] == "x_ray"
        assert room.smoke_active_for is None
        assert room.smoke_masked_fen is None


def test_ws_bodyguard_breaks_on_move_and_discovered_check() -> None:
    import chess

    from app.main import manager
    from app.models import CardId

    # Case 1: Moving the shielded piece breaks its shield.
    room_id = "bodyguard-move-break"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id}?player_id=w1&role=player&color=white"
        ) as ws_white,
    ):
        _ = ws_white.receive_json()
        room = manager.get_room(room_id)
        assert room is not None
        room.players["white"] = room.players["white"].model_copy(
            update={"hand": [CardId.BODYGUARD], "momentum": 4}
        )
        ws_white.send_json(
            {"type": "PLAY_CARD", "card_id": "bodyguard", "target_square": "e2"}
        )
        _ = _drain_until(ws_white, "card_result")
        assert room.players["white"].shielded_square == "e2"

        ws_white.send_json({"type": "MOVE", "uci": "e2e4"})
        notice = _drain_until(ws_white, "card_fizzled")
        assert "shield broke" in notice["payload"]["message"].lower()
        assert room.players["white"].shielded_square is None

    # Case 2: Discovered check from a shielded piece breaks its shield.
    room_id_dc = "bodyguard-discovered-check"
    with (
        TestClient(app) as client,
        client.websocket_connect(
            f"/ws/{room_id_dc}?player_id=w1&role=player&color=white"
        ) as ws_white,
    ):
        _ = ws_white.receive_json()
        room = manager.get_room(room_id_dc)
        assert room is not None
        # White rook on e1 is shielded; moving White knight e4->f6 discovers check from Re1->Ke8.
        room.board = chess.Board("4k3/8/8/8/4N3/8/8/4R2K w - - 0 1")
        room.players["white"] = room.players["white"].model_copy(
            update={"shielded_square": "e1", "momentum": 2}
        )
        ws_white.send_json({"type": "MOVE", "uci": "e4f6"})
        _ = _drain_until(ws_white, "card_fizzled")
        assert room.board.is_check()
        assert room.players["white"].shielded_square is None


@pytest.mark.skipif(
    importlib.util.find_spec("PIL") is None,
    reason="Pillow is not installed in this virtualenv",
)
def test_poster_endpoint_returns_png() -> None:
    room_id = "poster-test-room"
    with TestClient(app) as client:
        with client.websocket_connect(
            f"/ws/{room_id}?player_id=white-p1&role=player"
        ) as ws_white:
            _ = ws_white.receive_json()
        poster_res = client.get(f"/api/poster/{room_id}")
        assert poster_res.status_code == 200
        assert poster_res.headers["content-type"] == "image/png"
        assert poster_res.content.startswith(b"\x89PNG")
