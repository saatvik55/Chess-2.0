"""Deterministic unit tests for app/commentator.py."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest

from app.commentator import (
    FALLBACK_BANK,
    MAX_LLM_CALLS_PER_GAME,
    Commentator,
    classify_event_type,
    should_trigger_commentary,
)
from app.models import (
    ColorSide,
    EventType,
    MoveEvent,
    PersonaId,
    ToneMode,
)


def _event(
    *,
    room_id: str = "r1",
    turn_number: int = 1,
    san: str = "e4",
    eval_drop: float = 0.0,
    eval_gain: float = 0.0,
    eval_before: float | None = 0.0,
    eval_after: float | None = 0.0,
    is_check: bool = False,
    captured_piece: str | None = None,
) -> MoveEvent:
    return MoveEvent(
        room_id=room_id,
        turn_number=turn_number,
        actor=ColorSide.WHITE,
        san=san,
        uci="e2e4",
        fen_before="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
        fen_after="rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
        eval_before=eval_before,
        eval_after=eval_after,
        eval_drop=eval_drop,
        eval_gain=eval_gain,
        is_check=is_check,
        captured_piece=captured_piece,
    )


def test_trigger_gate_and_balanced_classification() -> None:
    normal = _event(turn_number=1)
    assert classify_event_type(normal) == EventType.NORMAL_MOVE
    assert should_trigger_commentary(
        normal, event_type=EventType.NORMAL_MOVE, llm_calls_used=0
    ) == (False, False)

    periodic = _event(turn_number=4)
    assert should_trigger_commentary(
        periodic, event_type=EventType.NORMAL_MOVE, llm_calls_used=0
    ) == (True, True)

    blunder = _event(turn_number=2, eval_drop=2.5)
    assert classify_event_type(blunder) == EventType.BLUNDER

    tactic = _event(turn_number=3, eval_gain=2.1)
    assert classify_event_type(tactic) == EventType.GOOD_TACTIC

    comeback = _event(turn_number=5, eval_before=-3.0, eval_after=-1.0, eval_gain=2.0)
    assert classify_event_type(comeback) == EventType.COMEBACK

    # Fallback bank contains balanced hype, banter, and self-roast entries.
    assert (PersonaId.ESPORTS_CASTER, "good_tactic") in FALLBACK_BANK
    assert (PersonaId.ESPORTS_CASTER, "self_roast") in FALLBACK_BANK


def test_lru_cache_hit_and_fallback_on_429() -> None:
    calls = 0

    class FailingModels:
        def generate_content(self, **_kwargs: Any) -> Any:
            nonlocal calls
            calls += 1
            raise RuntimeError("429 Resource Exhausted")

    fake_client = SimpleNamespace(models=FailingModels())
    commentator = Commentator(client=fake_client, max_llm_calls_per_game=10)

    ev = _event(turn_number=2, san="Qh5", eval_drop=3.2)
    first = asyncio.run(
        commentator.generate_commentary(
            ev, persona=PersonaId.GASLIGHT_COACH, tone=ToneMode.BANTER
        )
    )
    assert first is not None
    assert first.source == "fallback"
    # Primary + fallback model attempted once each.
    assert calls == 2

    # Second identical call hits the LRU cache with zero extra API calls.
    second = asyncio.run(
        commentator.generate_commentary(
            ev, persona=PersonaId.GASLIGHT_COACH, tone=ToneMode.BANTER
        )
    )
    assert second is not None
    assert second.source == "cache"
    assert calls == 2


def test_hard_cap_ten_llm_calls_per_game() -> None:
    class OkModels:
        def generate_content(self, **_kwargs: Any) -> Any:
            return SimpleNamespace(
                text='{"text": "Boom!", "emotion": "hype", "sfx_hint": "pop"}'
            )

    fake_client = SimpleNamespace(models=OkModels())
    commentator = Commentator(
        client=fake_client, max_llm_calls_per_game=MAX_LLM_CALLS_PER_GAME
    )

    for i in range(1, 16):
        ev = _event(room_id="cap-room", turn_number=i, san=f"M{i}", eval_gain=2.0)
        line = asyncio.run(commentator.generate_commentary(ev))
        assert line is not None

    assert commentator.get_llm_calls_used("cap-room") == MAX_LLM_CALLS_PER_GAME


def test_muted_returns_none() -> None:
    commentator = Commentator(client=None)
    ev = _event(turn_number=4, eval_drop=4.0)
    assert asyncio.run(commentator.generate_commentary(ev, muted=True)) is None


@pytest.mark.parametrize("persona", list(PersonaId))
def test_fallback_never_raises_for_any_persona(persona: PersonaId) -> None:
    commentator = Commentator(client=None)
    ev = _event(turn_number=2, eval_drop=3.0)
    line = asyncio.run(commentator.generate_commentary(ev, persona=persona))
    assert line is not None
    assert line.persona == persona
    assert line.source == "fallback"
