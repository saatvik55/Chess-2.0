import { motion } from "framer-motion";
import { Shield, X } from "lucide-react";
import { useMemo, useState } from "react";
import { FILES, PIECE_PATHS, isWhitePiece, parseFen } from "../constants";
import type { CardId, ColorSide, GameStatePayload } from "../types";

interface ChessboardProps {
  gameState: GameStatePayload | null;
  myColor: ColorSide | null;
  viewColor: ColorSide;
  targetingCard: CardId | null;
  onMove: (uci: string, wasCapture: boolean) => void;
  onTargetSquare: (sq: string) => void;
  onShieldWarning: (msg: string | null) => void;
}

function computePseudoLegal(boardMap: Map<string, string>, fromSq: string): Set<string> {
  const targets = new Set<string>();
  const piece = boardMap.get(fromSq);
  if (!piece) return targets;
  const white = isWhitePiece(piece);
  const f0 = FILES.indexOf(fromSq[0] ?? "a");
  const r0 = Number(fromSq[1] ?? "1");
  const p = piece.toLowerCase();

  const add = (f: number, r: number): boolean => {
    if (f < 0 || f > 7 || r < 1 || r > 8) return false;
    const sq = `${FILES[f]}${r}`;
    const occ = boardMap.get(sq);
    if (!occ) {
      targets.add(sq);
      return true;
    }
    if (isWhitePiece(occ) !== white) targets.add(sq);
    return false;
  };

  const slide = (dirs: [number, number][]) => {
    for (const [df, dr] of dirs) {
      let f = f0 + df;
      let r = r0 + dr;
      while (add(f, r)) {
        f += df;
        r += dr;
      }
    }
  };

  if (p === "p") {
    const dir = white ? 1 : -1;
    const startRank = white ? 2 : 7;
    const one = `${FILES[f0]}${r0 + dir}`;
    if (r0 + dir >= 1 && r0 + dir <= 8 && !boardMap.get(one)) {
      targets.add(one);
      const two = `${FILES[f0]}${r0 + dir * 2}`;
      if (r0 === startRank && !boardMap.get(two)) targets.add(two);
    }
    for (const df of [-1, 1]) {
      const nf = f0 + df;
      const nr = r0 + dir;
      if (nf >= 0 && nf <= 7 && nr >= 1 && nr <= 8) {
        const diag = `${FILES[nf]}${nr}`;
        const occ = boardMap.get(diag);
        if (occ && isWhitePiece(occ) !== white) targets.add(diag);
      }
    }
  } else if (p === "n") {
    for (const [df, dr] of [
      [-2, -1], [-2, 1], [-1, -2], [-1, 2],
      [1, -2], [1, 2], [2, -1], [2, 1],
    ] as [number, number][]) add(f0 + df, r0 + dr);
  } else if (p === "b") {
    slide([[-1, -1], [-1, 1], [1, -1], [1, 1]]);
  } else if (p === "r") {
    slide([[-1, 0], [1, 0], [0, -1], [0, 1]]);
  } else if (p === "q") {
    slide([[-1, -1], [-1, 1], [1, -1], [1, 1], [-1, 0], [1, 0], [0, -1], [0, 1]]);
  } else if (p === "k") {
    for (let df = -1; df <= 1; df++) {
      for (let dr = -1; dr <= 1; dr++) {
        if (df || dr) add(f0 + df, r0 + dr);
      }
    }
  }
  return targets;
}

export function Chessboard({
  gameState,
  myColor,
  viewColor,
  targetingCard,
  onMove,
  onTargetSquare,
  onShieldWarning,
}: ChessboardProps) {
  const [selected, setSelected] = useState<string | null>(null);
  const [dragFrom, setDragFrom] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState<string | null>(null);

  const fen = gameState?.fen ?? "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
  const boardMap = useMemo(() => parseFen(fen), [fen]);
  const smokeActive = Boolean(gameState?.smoke_active && myColor !== null);
  const legalTargets = useMemo(() => {
    if (!selected || smokeActive) return new Set<string>();
    return computePseudoLegal(boardMap, selected);
  }, [boardMap, selected, smokeActive]);

  const flip = viewColor === "black";
  const isMyTurn = Boolean(myColor && gameState?.turn === myColor && !gameState?.is_game_over);
  const whiteShield = gameState?.players.white.shielded_square ?? null;
  const blackShield = gameState?.players.black.shielded_square ?? null;
  const myBait = myColor ? (gameState?.players[myColor].bait_square ?? null) : null;
  const bannedUci = myColor ? (gameState?.players[myColor].banned_move_uci ?? null) : null;
  const lastUci = smokeActive ? null : (gameState?.last_move_uci ?? null);
  const lastFrom = lastUci ? lastUci.slice(0, 2) : null;
  const lastTo = lastUci ? lastUci.slice(2, 4) : null;

  const checkedKingSq = useMemo(() => {
    if (!gameState?.is_check) return null;
    const target = gameState.turn === "white" ? "K" : "k";
    for (const [sq, ch] of boardMap.entries()) {
      if (ch === target) return sq;
    }
    return null;
  }, [boardMap, gameState?.is_check, gameState?.turn]);

  const submit = (fromSq: string, toSq: string) => {
    if (!myColor || !isMyTurn) return;
    const piece = boardMap.get(fromSq);
    const isPromo =
      piece &&
      piece.toLowerCase() === "p" &&
      ((myColor === "white" && toSq.endsWith("8")) ||
        (myColor === "black" && toSq.endsWith("1")));
    const uci = `${fromSq}${toSq}${isPromo ? "q" : ""}`;
    onMove(uci, Boolean(boardMap.get(toSq)));
    setSelected(null);
    setDragFrom(null);
    onShieldWarning(null);
  };

  const handleSquareClick = (sq: string) => {
    if (!myColor || !gameState || gameState.is_game_over) return;
    if (targetingCard) {
      onTargetSquare(sq);
      return;
    }
    if (!isMyTurn) return;

    const piece = boardMap.get(sq);
    const mine = piece && (myColor === "white" ? isWhitePiece(piece) : !isWhitePiece(piece));

    if (!selected) {
      if (!mine) return;
      setSelected(sq);
      if (gameState.players[myColor].shielded_square === sq) {
        onShieldWarning("Moving this piece breaks its shield");
      }
      return;
    }

    if (sq === selected) {
      setSelected(null);
      onShieldWarning(null);
      return;
    }

    if (mine) {
      setSelected(sq);
      onShieldWarning(
        gameState.players[myColor].shielded_square === sq
          ? "Moving this piece breaks its shield"
          : null,
      );
      return;
    }

    submit(selected, sq);
  };

  const squares: JSX.Element[] = [];
  for (let row = 0; row < 8; row++) {
    const rank = flip ? row + 1 : 8 - row;
    for (let col = 0; col < 8; col++) {
      const fileIdx = flip ? 7 - col : col;
      const sq = `${FILES[fileIdx]}${rank}`;
      const isLight = (fileIdx + rank) % 2 === 1;
      const piece = boardMap.get(sq);
      const mine =
        piece && myColor !== null && (myColor === "white" ? isWhitePiece(piece) : !isWhitePiece(piece));
      const isTargetable = Boolean(targetingCard && mine && piece.toLowerCase() !== "k");
      const isShielded = sq === whiteShield || sq === blackShield;
      const isBaited = sq === myBait;
      const isCheckSq = sq === checkedKingSq;
      const isLast = !smokeActive && (sq === lastFrom || sq === lastTo);
      const isLegal = legalTargets.has(sq);
      const isBannedDest = Boolean(bannedUci && selected === bannedUci.slice(0, 2) && sq === bannedUci.slice(2, 4));

      squares.push(
        <div
          key={sq}
          data-square={sq}
          onClick={() => handleSquareClick(sq)}
          onDragOver={(e) => {
            if (dragFrom && dragFrom !== sq) {
              e.preventDefault();
              setDragOver(sq);
            }
          }}
          onDragLeave={() => setDragOver(null)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(null);
            const from = dragFrom || e.dataTransfer.getData("text/plain");
            if (from && from !== sq) submit(from, sq);
          }}
          className={[
            "relative flex aspect-square cursor-pointer items-center justify-center select-none transition-all",
            isLight ? "bg-ivory text-slateIndigo" : "bg-slateIndigo text-ivory",
            selected === sq ? "ring-4 ring-inset ring-goldBright brightness-110" : "",
            isLast ? "after:pointer-events-none after:absolute after:inset-0 after:bg-amber-400/25" : "",
            isCheckSq ? "bg-[radial-gradient(circle,rgba(255,71,87,0.85)_0%,rgba(255,71,87,0.2)_70%)] animate-pulse" : "",
            isTargetable ? "ring-4 ring-inset ring-famSpace animate-pulse" : "",
            dragOver === sq ? "ring-4 ring-inset ring-goldBright" : "",
          ].join(" ")}
        >
          {/* Shield Overlay */}
          {isShielded && (
            <div className="pointer-events-none absolute inset-0 ring-4 ring-inset ring-famSpace/90 shadow-[inset_0_0_18px_rgba(52,211,153,0.55)]">
              <span className="absolute left-0.5 top-0.5 rounded bg-obsidian/80 p-0.5 text-famSpace">
                <Shield className="h-3 w-3" />
              </span>
            </div>
          )}

          {/* Bait Overlay (visible only to caster) */}
          {isBaited && (
            <div className="pointer-events-none absolute inset-0 ring-4 ring-inset ring-goldBright shadow-[inset_0_0_18px_rgba(247,213,110,0.6)] animate-pulse">
              <span className="absolute left-0.5 top-0.5 rounded bg-obsidian/90 px-1 py-0.5 font-mono text-[9px] font-bold text-goldBright">
                +2⚡
              </span>
            </div>
          )}

          {/* Legal move dot or capture ring */}
          {isLegal && !piece && (
            <span className="pointer-events-none absolute z-10 h-[28%] w-[28%] rounded-full bg-obsidian/40" />
          )}
          {isLegal && piece && (
            <span className="pointer-events-none absolute z-10 h-[84%] w-[84%] rounded-full border-4 border-famBluff/80" />
          )}

          {/* Banned move X */}
          {isBannedDest && (
            <span className="pointer-events-none absolute inset-0 z-20 flex items-center justify-center bg-famBluff/40 text-white">
              <X className="h-8 w-8 stroke-[3]" />
            </span>
          )}

          {/* Crisp Inline SVG Piece */}
          {piece && (
            <motion.div
              whileHover={mine && isMyTurn ? { scale: 1.08, y: -2 } : undefined}
              draggable={Boolean(mine && isMyTurn && !targetingCard)}
              onDragStart={(e) => {
                const de = e as unknown as React.DragEvent;
                if (!mine || !isMyTurn || targetingCard) {
                  de.preventDefault?.();
                  return;
                }
                setDragFrom(sq);
                setSelected(sq);
                de.dataTransfer?.setData("text/plain", sq);
              }}
              className="z-10 flex h-[84%] w-[84%] items-center justify-center drop-shadow-[0_3px_3px_rgba(0,0,0,0.45)]"
            >
              <svg
                viewBox="0 0 45 45"
                fill={isWhitePiece(piece) ? "#FBF7EE" : "#181C26"}
                stroke={isWhitePiece(piece) ? "#241D15" : "#DDE3EE"}
                strokeWidth="1.9"
                strokeLinecap="round"
                strokeLinejoin="round"
                className="h-full w-full"
                dangerouslySetInnerHTML={{ __html: PIECE_PATHS[piece.toLowerCase()] ?? "" }}
              />
            </motion.div>
          )}

          {/* Rank/File Coordinates */}
          {row === 7 && (
            <span className="pointer-events-none absolute bottom-0.5 right-1 font-mono text-[9px] font-bold opacity-60">
              {FILES[fileIdx]}
            </span>
          )}
          {col === 0 && (
            <span className="pointer-events-none absolute left-1 top-0.5 font-mono text-[9px] font-bold opacity-60">
              {rank}
            </span>
          )}
        </div>,
      );
    }
  }

  return (
    <div
      className={[
        "relative w-full max-w-[min(56vh,520px)] rounded-2xl p-1.5 transition-shadow duration-300",
        "bg-gradient-to-br from-[#3a2f19] via-[#131720] to-[#3a2f19]",
        "border border-gold/40",
        isMyTurn
          ? "shadow-[0_20px_55px_rgba(0,0,0,0.7),0_0_32px_rgba(247,213,110,0.28)]"
          : "shadow-[0_20px_55px_rgba(0,0,0,0.65)]",
      ].join(" ")}
    >
      <div className="grid aspect-square w-full grid-cols-8 grid-rows-8 overflow-hidden rounded-xl">
        {squares}
      </div>

      {/* Smoke Bomb Fog-of-War Overlay */}
      {smokeActive && (
        <div className="fog-overlay pointer-events-none absolute inset-1.5 z-20 flex items-start justify-center rounded-xl pt-3 backdrop-blur-[2px]">
          <span className="rounded-full border border-famVision bg-[#161028]/95 px-3 py-1 text-[11px] font-bold text-purple-200 shadow-lg animate-pulse">
            SMOKE BOMB ACTIVE — Opponent&apos;s last move is hidden (Play X-Ray or move cautiously)
          </span>
        </div>
      )}
    </div>
  );
}
