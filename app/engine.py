"""Async python-chess + Stockfish UCI wrapper (single source of truth for legality & evals)."""

from __future__ import annotations

import asyncio
import logging
import os
import shutil

import chess
import chess.engine

from app.cards import did_cross_center
from app.models import ColorSide, EventType, MoveEvent

logger = logging.getLogger(__name__)

DEFAULT_STOCKFISH_PATH = "stockfish"
DEFAULT_SEARCH_DEPTH = 10
DEFAULT_SEARCH_TIME = 0.12
DEFAULT_MAX_CONCURRENCY = 2
MATE_SCORE_PAWNS = 100.0

PIECE_MATERIAL_VALUES: dict[chess.PieceType, float] = {
    chess.PAWN: 1.0,
    chess.KNIGHT: 3.0,
    chess.BISHOP: 3.0,
    chess.ROOK: 5.0,
    chess.QUEEN: 9.0,
    chess.KING: 0.0,
}

BLUNDER_DROP_THRESHOLD = 2.0
GOOD_TACTIC_GAIN_THRESHOLD = 1.5


def _color_side_from_chess(color: chess.Color) -> ColorSide:
    return ColorSide.WHITE if color == chess.WHITE else ColorSide.BLACK


def _score_to_white_pawns(score: chess.engine.PovScore) -> float:
    """Convert a python-chess PovScore to pawns from White's perspective."""
    white_score = score.white()
    if white_score.is_mate():
        mate_in = white_score.mate()
        if mate_in is None:
            return 0.0
        sign = 1.0 if mate_in > 0 else -1.0
        return sign * max(MATE_SCORE_PAWNS - abs(mate_in), 10.0)
    cp = white_score.score(mate_score=int(MATE_SCORE_PAWNS * 100))
    return float(cp) / 100.0 if cp is not None else 0.0


def _material_eval_white(board: chess.Board) -> float:
    """Simple material balance fallback (from White's perspective, in pawns)."""
    total = 0.0
    for piece_type, value in PIECE_MATERIAL_VALUES.items():
        total += len(board.pieces(piece_type, chess.WHITE)) * value
        total -= len(board.pieces(piece_type, chess.BLACK)) * value
    return total


class ChessEngine:
    """Lightweight async Stockfish UCI worker with graceful material fallback."""

    def __init__(
        self,
        *,
        stockfish_path: str | None = None,
        depth: int = DEFAULT_SEARCH_DEPTH,
        time_limit: float = DEFAULT_SEARCH_TIME,
        max_concurrency: int = DEFAULT_MAX_CONCURRENCY,
    ) -> None:
        self._stockfish_path = (
            stockfish_path
            or os.getenv("STOCKFISH_PATH")
            or shutil.which("stockfish")
            or "/usr/games/stockfish"
        )
        self._depth = depth
        self._time_limit = time_limit
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._engine: chess.engine.UciProtocol | None = None
        self._transport: asyncio.SubprocessTransport | None = None
        self._unavailable_warned = False
        self._closed = False

    async def start(self) -> None:
        """Start the Stockfish UCI subprocess if available."""
        if self._engine is not None or self._closed:
            return
        try:
            transport, protocol = await chess.engine.popen_uci(self._stockfish_path)
            self._transport = transport
            self._engine = protocol
            self._unavailable_warned = False
            logger.info("Stockfish UCI started from %s", self._stockfish_path)
        except (
            FileNotFoundError,
            PermissionError,
            OSError,
            chess.engine.EngineError,
        ) as exc:
            self._warn_unavailable_once(exc)

    async def close(self) -> None:
        """Gracefully shut down the Stockfish UCI subprocess."""
        self._closed = True
        engine = self._engine
        self._engine = None
        if engine is not None:
            try:
                await engine.quit()
            except Exception:  # noqa: BLE001
                logger.debug("Ignoring error while closing Stockfish subprocess.")
        if self._transport is not None:
            try:
                self._transport.close()
            except Exception:  # noqa: BLE001
                logger.debug("Ignoring error while closing Stockfish transport.")
            self._transport = None

    def _warn_unavailable_once(self, exc: Exception) -> None:
        if not self._unavailable_warned:
            self._unavailable_warned = True
            logger.warning(
                "Stockfish unavailable at '%s' (%s). Falling back to material eval.",
                self._stockfish_path,
                exc,
            )

    async def evaluate_fen(self, fen: str) -> float:
        """Evaluate a FEN string from White's perspective (in pawns)."""
        board = chess.Board(fen)
        return await self.evaluate_board(board)

    async def evaluate_board(
        self,
        board: chess.Board,
        *,
        excluded_target_square: int | None = None,
    ) -> float:
        """Evaluate a chess.Board from White's perspective (in pawns)."""
        if board.is_checkmate():
            # Side to move is checkmated.
            return -MATE_SCORE_PAWNS if board.turn == chess.WHITE else MATE_SCORE_PAWNS
        if board.is_stalemate() or board.is_insufficient_material():
            return 0.0

        if self._engine is None:
            if not self._unavailable_warned:
                self._warn_unavailable_once(RuntimeError("engine not initialized"))
            return 0.0

        async with self._semaphore:
            try:
                limit = chess.engine.Limit(
                    depth=self._depth,
                    time=self._time_limit,
                )
                if excluded_target_square is not None:
                    allowed_moves = [
                        m
                        for m in board.legal_moves
                        if m.to_square != excluded_target_square
                    ]
                    if allowed_moves:
                        info = await self._engine.analyse(
                            board, limit, root_moves=allowed_moves
                        )
                    else:
                        info = await self._engine.analyse(board, limit)
                else:
                    info = await self._engine.analyse(board, limit)
                score = info.get("score")
                if isinstance(score, chess.engine.PovScore):
                    return _score_to_white_pawns(score)
                return 0.0
            except Exception as exc:  # noqa: BLE001
                self._warn_unavailable_once(exc)
                return 0.0

    def _eval_delta_for_actor(
        self,
        actor: ColorSide,
        eval_before_white: float,
        eval_after_white: float,
    ) -> tuple[float, float]:
        """Return (eval_drop, eval_gain) from the moving player's perspective."""
        before_actor = (
            eval_before_white if actor == ColorSide.WHITE else -eval_before_white
        )
        after_actor = (
            eval_after_white if actor == ColorSide.WHITE else -eval_after_white
        )
        delta = after_actor - before_actor
        eval_drop = max(0.0, -delta)
        eval_gain = max(0.0, delta)
        return round(eval_drop, 2), round(eval_gain, 2)

    async def analyze_move(
        self,
        board_before: chess.Board,
        uci: str,
        *,
        room_id: str = "default",
        turn_number: int = 1,
        excluded_target_square: int | None = None,
        excluded_after_square: int | None = None,
    ) -> MoveEvent:
        """Validate a move via python-chess and return a Stockfish-evaluated MoveEvent."""
        move = chess.Move.from_uci(uci)
        if move not in board_before.legal_moves:
            raise ValueError(f"Illegal move: {uci}")

        actor = _color_side_from_chess(board_before.turn)
        san = board_before.san(move)
        captured_piece_obj = board_before.piece_at(move.to_square)
        captured_symbol: str | None = None
        if board_before.is_en_passant(move):
            captured_symbol = "p"
        elif captured_piece_obj is not None:
            captured_symbol = captured_piece_obj.symbol()

        fen_before = board_before.fen()
        board_after = board_before.copy()
        board_after.push(move)
        fen_after = board_after.fen()

        if self._engine is not None:
            eval_before = await self.evaluate_board(
                board_before,
                excluded_target_square=excluded_target_square,
            )
            eval_after = await self.evaluate_board(
                board_after,
                excluded_target_square=excluded_after_square,
            )
        else:
            eval_before = _material_eval_white(board_before)
            eval_after = _material_eval_white(board_after)

        eval_drop, eval_gain = self._eval_delta_for_actor(
            actor, eval_before, eval_after
        )

        is_check = board_after.is_check()
        is_checkmate = board_after.is_checkmate()
        is_game_over = board_after.is_game_over()
        crossed_center = did_cross_center(actor, move)

        is_good_tactic = eval_gain >= GOOD_TACTIC_GAIN_THRESHOLD
        event_type = EventType.NORMAL_MOVE
        if is_game_over or is_checkmate:
            event_type = EventType.GAME_OVER
        elif eval_drop >= BLUNDER_DROP_THRESHOLD:
            event_type = EventType.BLUNDER
        elif is_good_tactic:
            event_type = EventType.GOOD_TACTIC
        elif captured_symbol is not None and captured_symbol.lower() in ("q", "r"):
            event_type = EventType.MAJOR_CAPTURE
        elif is_check:
            event_type = EventType.CHECK

        return MoveEvent(
            room_id=room_id,
            turn_number=turn_number,
            actor=actor,
            san=san,
            uci=uci,
            fen_before=fen_before,
            fen_after=fen_after,
            captured_piece=captured_symbol,
            is_check=is_check,
            is_checkmate=is_checkmate,
            is_game_over=is_game_over,
            eval_before=round(eval_before, 2),
            eval_after=round(eval_after, 2),
            eval_drop=eval_drop,
            eval_gain=eval_gain,
            crossed_center=crossed_center,
            event_type=event_type,
        )
