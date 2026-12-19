"""Post-game 1080x1920 (9:16) verdict poster generator using chess.svg + cairosvg + Pillow."""

from __future__ import annotations

import io
import logging
import textwrap
from dataclasses import dataclass
from typing import TYPE_CHECKING

import chess
import chess.svg

from app.commentator import pick_fallback_line
from app.models import EventType, MoveEvent, PersonaId, ToneMode

if TYPE_CHECKING:
    from PIL import Image, ImageFont  # type: ignore[import-not-found]

logger = logging.getLogger(__name__)

POSTER_WIDTH = 1080
POSTER_HEIGHT = 1920
BOARD_SIZE = 860

BG_OBSIDIAN = (12, 13, 18)
CARD_BG = (22, 25, 36)
GOLD = (245, 185, 66)
GOLD_SOFT = (204, 152, 58)
TEXT_PRIMARY = (243, 245, 250)
TEXT_MUTED = (158, 168, 190)
DANGER = (255, 71, 87)
BORDER = (46, 52, 71)
SQ_LIGHT = (229, 216, 192)
SQ_DARK = (122, 92, 68)


@dataclass(frozen=True)
class PosterStats:
    """Data rendered onto the post-game verdict poster."""

    room_id: str
    fen: str
    winner_label: str
    reason: str
    turn_number: int
    biggest_choke: MoveEvent | None
    traps_triggered: int
    most_chaotic_card: str
    verdict_line: str | None = None


def _load_font(
    size: int, *, bold: bool = False
) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    from PIL import ImageFont

    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
    )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


def _render_board_cairo(board: chess.Board, size: int) -> Image.Image | None:
    try:
        import cairosvg  # type: ignore[import-not-found]
        from PIL import Image
    except (ImportError, OSError):
        return None
    try:
        svg_data = chess.svg.board(
            board=board,
            size=size,
            colors={"square light": "#e5d8c0", "square dark": "#7a5c44"},
        )
        png_bytes = cairosvg.svg2png(
            bytestring=svg_data.encode("utf-8"),
            output_width=size,
            output_height=size,
        )
        return Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    except Exception as exc:  # noqa: BLE001
        logger.warning("cairosvg render failed (%s); using Pillow board fallback.", exc)
        return None


def _render_board_pillow(board: chess.Board, size: int) -> Image.Image:
    from PIL import Image, ImageDraw

    img = Image.new("RGBA", (size, size), BG_OBSIDIAN)
    draw = ImageDraw.Draw(img)
    sq_size = size // 8
    piece_font = _load_font(int(sq_size * 0.56), bold=True)

    for rank in range(8):
        for file_idx in range(8):
            x0 = file_idx * sq_size
            y0 = (7 - rank) * sq_size
            is_light = (file_idx + rank) % 2 == 1
            fill = SQ_LIGHT if is_light else SQ_DARK
            draw.rectangle([x0, y0, x0 + sq_size, y0 + sq_size], fill=fill)

            sq = chess.square(file_idx, rank)
            piece = board.piece_at(sq)
            if piece is not None:
                label = piece.symbol().upper()
                if piece.color == chess.WHITE:
                    fg = (255, 253, 245)
                    bg = (35, 30, 26)
                else:
                    fg = (20, 17, 15)
                    bg = (232, 224, 210)
                pad = int(sq_size * 0.14)
                draw.ellipse(
                    [x0 + pad, y0 + pad, x0 + sq_size - pad, y0 + sq_size - pad],
                    fill=bg,
                    outline=GOLD_SOFT if piece.piece_type == chess.KING else None,
                    width=3,
                )
                bbox = draw.textbbox((0, 0), label, font=piece_font)
                tw = bbox[2] - bbox[0]
                th = bbox[3] - bbox[1]
                draw.text(
                    (x0 + (sq_size - tw) / 2, y0 + (sq_size - th) / 2 - 4),
                    label,
                    font=piece_font,
                    fill=fg,
                )
    return img


def generate_verdict_poster(stats: PosterStats) -> bytes:
    """Render a 1080x1920 PNG summary poster and return raw PNG bytes."""
    from PIL import Image, ImageDraw

    canvas = Image.new("RGB", (POSTER_WIDTH, POSTER_HEIGHT), BG_OBSIDIAN)
    draw = ImageDraw.Draw(canvas)

    # Subtle outer gilded frame.
    draw.rounded_rectangle(
        [28, 28, POSTER_WIDTH - 28, POSTER_HEIGHT - 28],
        radius=36,
        outline=GOLD,
        width=4,
    )

    f_kicker = _load_font(28, bold=True)
    f_title = _load_font(62, bold=True)
    f_winner = _load_font(44, bold=True)
    f_sub = _load_font(28)
    f_stat_label = _load_font(24, bold=True)
    f_stat_val = _load_font(38, bold=True)
    f_verdict = _load_font(32)

    # Header
    draw.text(
        (POSTER_WIDTH // 2, 86), "CHESS 2.0", font=f_kicker, fill=GOLD, anchor="mm"
    )
    draw.text(
        (POSTER_WIDTH // 2, 146),
        "GILDED GAMBIT",
        font=f_title,
        fill=TEXT_PRIMARY,
        anchor="mm",
    )
    draw.text(
        (POSTER_WIDTH // 2, 206),
        f"Room {stats.room_id}  ·  {stats.turn_number} Moves",
        font=f_sub,
        fill=TEXT_MUTED,
        anchor="mm",
    )

    # Winner pill
    draw.rounded_rectangle(
        [110, 246, POSTER_WIDTH - 110, 366],
        radius=24,
        fill=CARD_BG,
        outline=GOLD,
        width=3,
    )
    draw.text(
        (POSTER_WIDTH // 2, 290),
        stats.winner_label,
        font=f_winner,
        fill=GOLD,
        anchor="mm",
    )
    draw.text(
        (POSTER_WIDTH // 2, 336),
        stats.reason,
        font=f_sub,
        fill=TEXT_MUTED,
        anchor="mm",
    )

    # Final Board Snapshot
    board = chess.Board(stats.fen)
    board_img = _render_board_cairo(board, BOARD_SIZE) or _render_board_pillow(
        board, BOARD_SIZE
    )
    bx = (POSTER_WIDTH - BOARD_SIZE) // 2
    by = 408
    draw.rounded_rectangle(
        [bx - 10, by - 10, bx + BOARD_SIZE + 10, by + BOARD_SIZE + 10],
        radius=16,
        fill=CARD_BG,
        outline=BORDER,
        width=4,
    )
    canvas.paste(board_img.convert("RGB"), (bx, by))

    # Stats Grid (3 boxes)
    choke_text = (
        f"{stats.biggest_choke.san} (-{stats.biggest_choke.eval_drop:.1f})"
        if stats.biggest_choke is not None
        else "None!"
    )
    cards_data = [
        ("BIGGEST CHOKE", choke_text, DANGER if stats.biggest_choke else GOLD),
        ("TRAPS TRIGGERED", str(stats.traps_triggered), GOLD),
        ("MOST CHAOTIC CARD", stats.most_chaotic_card, TEXT_PRIMARY),
    ]

    sy = 1316
    box_h = 112
    for idx, (label, value, color) in enumerate(cards_data):
        y0 = sy + idx * (box_h + 16)
        draw.rounded_rectangle(
            [90, y0, POSTER_WIDTH - 90, y0 + box_h],
            radius=18,
            fill=CARD_BG,
            outline=BORDER,
            width=2,
        )
        draw.text(
            (130, y0 + 36), label, font=f_stat_label, fill=TEXT_MUTED, anchor="lm"
        )
        draw.text((130, y0 + 78), value, font=f_stat_val, fill=color, anchor="lm")

    # Verdict / AI Roast Line
    verdict = stats.verdict_line
    if not verdict:
        verdict = pick_fallback_line(
            PersonaId.GASLIGHT_COACH,
            ToneMode.BANTER,
            EventType.GAME_OVER,
        ).text

    vy0 = 1712
    draw.rounded_rectangle(
        [90, vy0, POSTER_WIDTH - 90, 1844],
        radius=20,
        fill=CARD_BG,
        outline=GOLD_SOFT,
        width=2,
    )
    wrapped = textwrap.fill(f"“{verdict}”", width=44)
    draw.multiline_text(
        (POSTER_WIDTH // 2, vy0 + 66),
        wrapped,
        font=f_verdict,
        fill=TEXT_PRIMARY,
        anchor="mm",
        align="center",
        spacing=8,
    )

    out = io.BytesIO()
    canvas.save(out, format="PNG")
    return out.getvalue()
