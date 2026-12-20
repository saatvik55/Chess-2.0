import { AnimatePresence, motion } from "framer-motion";
import { Check, Copy, Crown, RotateCcw, Shield, Zap } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { BroadcastDesk } from "./components/BroadcastDesk";
import { CardHand } from "./components/CardHand";
import { CardIcon } from "./components/CardIcon";
import { Chessboard } from "./components/Chessboard";
import { DraftModal, GameOverModal, LobbyModal } from "./components/Modals";
import { PIECE_TYPE_NAMES, STARTING_FEN, isWhitePiece, parseFen, playSfx } from "./constants";
import { useGameSocket } from "./hooks/useGameSocket";
import type { CardId, ColorSide, PersonaId, RoleOption, ToneMode } from "./types";

const STARTING_COUNTS: Record<string, number> = { p: 8, n: 2, b: 2, r: 2, q: 1 };
const MINI_PIECE: Record<string, string> = {
  p: "♟", n: "♞", b: "♝", r: "♜", q: "♛",
  P: "♙", N: "♘", B: "♗", R: "♖", Q: "♕",
};

function MomentumPips({ value }: { value: number }) {
  return (
    <div className="flex gap-1">
      {[1, 2, 3, 4, 5].map((i) => (
        <motion.span
          key={i}
          animate={{ scale: i <= value ? 1 : 0.92 }}
          className={[
            "h-2 w-4 rounded-sm border transition-colors",
            i <= value
              ? "border-goldBright bg-gradient-to-b from-goldBright to-[#b88714] shadow-[0_0_8px_rgba(247,213,110,0.6)]"
              : "border-white/10 bg-white/5",
          ].join(" ")}
        />
      ))}
    </div>
  );
}

export default function App() {
  const urlRoom = useMemo(
    () => new URLSearchParams(window.location.search).get("room")?.slice(0, 32) || "gambit-1",
    [],
  );

  const [showLobby, setShowLobby] = useState(true);
  const [roomId, setRoomId] = useState(urlRoom);
  const [role, setRole] = useState<RoleOption>("white");
  const [persona, setPersona] = useState<PersonaId>("esports_caster");
  const [tone, setTone] = useState<ToneMode>("hype_coach");
  const [muted, setMuted] = useState(false);
  const [copied, setCopied] = useState(false);
  const [targetingCard, setTargetingCard] = useState<CardId | null>(null);
  const [shieldWarning, setShieldWarning] = useState<string | null>(null);

  const sock = useGameSocket(muted, persona, tone);
  const gs = sock.gameState;

  const myColor: ColorSide | null = useMemo(() => {
    if (!gs) return null;
    if (gs.players.white.player_id === sock.playerId) return "white";
    if (gs.players.black.player_id === sock.playerId) return "black";
    return null;
  }, [gs, sock.playerId]);

  const isSpectator = myColor === null && !showLobby;
  const selfKey: ColorSide = myColor ?? "white";
  const oppKey: ColorSide = selfKey === "white" ? "black" : "white";
  const selfState = gs?.players[selfKey];
  const oppState = gs?.players[oppKey];
  const isMyTurn = Boolean(myColor && gs?.turn === myColor && !gs?.is_game_over);

  // Compute captured pieces from current FEN
  const { capByWhite, capByBlack } = useMemo(() => {
    const map = parseFen(gs?.fen ?? STARTING_FEN);
    const wCount: Record<string, number> = { p: 0, n: 0, b: 0, r: 0, q: 0 };
    const bCount: Record<string, number> = { p: 0, n: 0, b: 0, r: 0, q: 0 };
    for (const ch of map.values()) {
      const k = ch.toLowerCase();
      if (isWhitePiece(ch) && k in wCount) wCount[k] += 1;
      else if (!isWhitePiece(ch) && k in bCount) bCount[k] += 1;
    }
    const w: string[] = [];
    const b: string[] = [];
    for (const k of ["q", "r", "b", "n", "p"]) {
      for (let i = 0; i < Math.max(0, STARTING_COUNTS[k] - bCount[k]); i++) w.push(MINI_PIECE[k]);
      for (let i = 0; i < Math.max(0, STARTING_COUNTS[k] - wCount[k]); i++) {
        b.push(MINI_PIECE[k.toUpperCase()]);
      }
    }
    return { capByWhite: w, capByBlack: b };
  }, [gs?.fen]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setTargetingCard(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const handleJoin = (nextRoom: string, nextRole: RoleOption) => {
    setRoomId(nextRoom);
    setRole(nextRole);
    setShowLobby(false);
    sock.connect(nextRoom, nextRole);
  };

  const handleCopyLink = async () => {
    const link = `${window.location.origin}/?room=${encodeURIComponent(roomId)}`;
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 1400);
    } catch {
      window.prompt("Copy room link:", link);
    }
  };

  const handlePlayCard = (cardId: CardId) => {
    if (cardId === "bodyguard" || cardId === "bait") {
      setTargetingCard(cardId);
      return;
    }
    if (cardId === "double_tap") {
      const second = window.prompt("Enter your second pawn move UCI (e.g. e4e5):");
      if (!second) return;
      sock.send({
        type: "PLAY_CARD",
        card_id: cardId,
        second_move_uci: second.trim().toLowerCase(),
      });
      return;
    }
    sock.send({ type: "PLAY_CARD", card_id: cardId });
  };

  const handleTargetSquare = (sq: string) => {
    if (!targetingCard) return;
    sock.send({ type: "PLAY_CARD", card_id: targetingCard, target_square: sq });
    setTargetingCard(null);
  };

  const evalClamped = sock.xrayEval !== null ? Math.max(-8, Math.min(8, sock.xrayEval)) : 0;
  const evalPct = 50 + (evalClamped / 8) * 45;

  return (
    <div className="bg-gilded-stage relative min-h-screen overflow-x-hidden">
      {/* Compact Top Bar */}
      <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-2 border-b border-gold/20 bg-obsidian/85 px-4 py-2 backdrop-blur-md">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-goldBright to-[#a67c18] text-obsidian shadow-[0_0_16px_rgba(229,192,123,0.35)]">
            <Crown className="h-4 w-4" />
          </span>
          <div>
            <h1 className="font-display text-sm font-black tracking-widest text-goldBright">
              GILDED GAMBIT
            </h1>
            <p className="text-[9px] tracking-[0.16em] text-[#93A0BA]">
              CHESS 2.0 · MOMENTUM &amp; BLUFF
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-gold/25 bg-slatePanel px-3 py-1 text-[11px] font-bold">
          <button
            type="button"
            onClick={() => setShowLobby(true)}
            className="hover:text-goldBright"
          >
            ROOM: <span className="font-mono text-goldBright">{roomId}</span>
          </button>
          <span className="text-gold/30">•</span>
          <button
            type="button"
            onClick={handleCopyLink}
            className="inline-flex items-center gap-1 hover:text-goldBright"
          >
            {copied ? <Check className="h-3 w-3 text-famSpace" /> : <Copy className="h-3 w-3" />}
            {copied ? "COPIED" : "INVITE"}
          </button>
          <span className="text-gold/30">•</span>
          <button
            type="button"
            onClick={() => sock.send({ type: "REMATCH" })}
            className="inline-flex items-center gap-1 text-goldBright hover:underline"
          >
            <RotateCcw className="h-3 w-3" /> REMATCH
          </button>
        </div>

        <div className="flex items-center gap-2">
          <span className="rounded-full border border-white/10 bg-slatePanel px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase text-[#93A0BA]">
            {myColor ?? (isSpectator ? "SPECTATOR" : role)}
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-slatePanel px-2.5 py-0.5 text-[10px] text-[#93A0BA]">
            <span
              className={`h-2 w-2 rounded-full ${
                sock.connected
                  ? "bg-famSpace shadow-[0_0_8px_#34D399]"
                  : "bg-famBluff"
              }`}
            />
            {sock.connected ? "LIVE" : sock.connecting ? "SYNC…" : "OFFLINE"}
          </span>
        </div>
      </header>

      {/* Dramatic Floating Center Action Banner */}
      <AnimatePresence>
        {sock.banner && (
          <motion.div
            key={sock.banner.id}
            initial={{
              opacity: 0,
              y: -20,
              scale: 0.88,
              rotateY: sock.banner.variant === "trap" ? 180 : 0,
            }}
            animate={{ opacity: 1, y: 0, scale: 1, rotateY: 0 }}
            exit={{ opacity: 0, y: -12, scale: 0.92 }}
            transition={{ type: "spring", stiffness: 320, damping: 22 }}
            className={[
              "pointer-events-none fixed left-1/2 top-16 z-40 flex -translate-x-1/2 items-center gap-3 rounded-2xl border-2 px-5 py-3 shadow-2xl backdrop-blur-md",
              sock.banner.variant === "blunder" || sock.banner.variant === "error"
                ? "border-famBluff bg-[#1a0d12]/95 shadow-[0_0_40px_rgba(251,113,133,0.45)]"
                : sock.banner.variant === "smoke"
                  ? "border-famVision bg-[#161028]/95 shadow-[0_0_40px_rgba(167,139,250,0.4)]"
                  : "border-goldBright bg-slatePanel/95 shadow-[0_0_40px_rgba(247,213,110,0.35)]",
            ].join(" ")}
          >
            {sock.banner.cardId && (
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/10 text-goldBright">
                <CardIcon cardId={sock.banner.cardId} className="h-6 w-6" />
              </span>
            )}
            <div>
              <div className="text-[10px] font-extrabold tracking-widest text-goldBright">
                {sock.banner.kicker}
              </div>
              <div className="font-display text-base font-black text-white">{sock.banner.title}</div>
              {sock.banner.subtitle && (
                <p className="text-[11px] text-[#93A0BA]">{sock.banner.subtitle}</p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Equal-billing Spectator Matchup Banner */}
      {isSpectator && gs && (
        <section className="mx-auto mt-3 grid max-w-[1240px] grid-cols-[1fr_auto_1fr] items-stretch gap-3 px-4">
          {(["white", "black"] as ColorSide[]).map((side, idx) => {
            const ps = gs.players[side];
            const active = gs.turn === side && !gs.is_game_over;
            const node = (
              <div
                key={side}
                className={[
                  "panel-hairline flex flex-col justify-between gap-2 rounded-2xl p-3",
                  active ? "panel-hairline-active" : "",
                ].join(" ")}
              >
                <div className={`flex items-center gap-2 ${side === "black" ? "justify-end" : ""}`}>
                  <span className="text-xl">{side === "white" ? "♔" : "♚"}</span>
                  <strong className="font-display text-sm tracking-widest text-goldBright">
                    {side.toUpperCase()}
                  </strong>
                  {active && (
                    <span className="rounded-full border border-goldBright bg-gold/15 px-2 py-0.5 text-[9px] font-extrabold text-goldBright">
                      TO MOVE
                    </span>
                  )}
                </div>
                <div className={`flex flex-wrap items-center gap-2 ${side === "black" ? "justify-end" : ""}`}>
                  <span className="font-mono text-[11px] tabular-nums text-goldBright">
                    ⚡ {ps.momentum}/5
                  </span>
                  <MomentumPips value={ps.momentum} />
                  <span className="rounded-full border border-white/10 bg-obsidian/60 px-2 py-0.5 font-mono text-[10px] text-[#93A0BA]">
                    🃏 {ps.hand_count ?? ps.hand?.length ?? 0}/3
                  </span>
                  <span
                    className={[
                      "rounded-full border px-2 py-0.5 text-[10px] font-bold",
                      ps.trap_view.armed
                        ? "border-goldBright bg-gold/15 text-goldBright animate-pulse"
                        : "border-white/10 text-[#93A0BA]",
                    ].join(" ")}
                  >
                    {ps.trap_view.armed ? "TRAP ARMED" : "No Trap"}
                  </span>
                </div>
              </div>
            );
            if (idx === 0) {
              return (
                <>
                  {node}
                  <div
                    key="vs"
                    className="panel-hairline flex flex-col items-center justify-center rounded-2xl px-4 py-2 text-center"
                  >
                    <span className="text-[9px] font-extrabold tracking-widest text-famBluff">
                      ● LIVE
                    </span>
                    <span className="font-display text-xl font-black text-goldBright">VS</span>
                    <span className="font-mono text-[10px] tabular-nums text-[#93A0BA]">
                      MOVE {gs.turn_number}
                    </span>
                  </div>
                </>
              );
            }
            return node;
          })}
        </section>
      )}

      {/* 3-Zone Esports Arena Grid */}
      <main className="mx-auto grid max-w-[1280px] grid-cols-1 gap-4 p-4 lg:grid-cols-[minmax(180px,16%)_1fr_minmax(260px,24%)]">
        {/* LEFT RAIL: Eval Bar + Opponent HUD + Captured Tray */}
        <aside className="flex flex-col gap-3">
          {!isSpectator && (
            <section
              className={[
                "panel-hairline rounded-2xl p-3",
                gs?.turn === oppKey && !gs?.is_game_over ? "panel-hairline-active" : "",
              ].join(" ")}
            >
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-gold/25 bg-obsidian text-lg">
                  {oppKey === "white" ? "♔" : "♚"}
                </span>
                <div>
                  <strong className="block text-xs font-bold">{oppKey.toUpperCase()}</strong>
                  <span className="text-[10px] text-[#93A0BA]">
                    {gs?.turn === oppKey ? "Thinking…" : "Waiting"}
                  </span>
                </div>
              </div>
              <div className="mt-2.5 flex flex-col gap-1">
                <span className="font-mono text-[10px] tabular-nums text-[#93A0BA]">
                  ⚡ <strong className="text-goldBright">{oppState?.momentum ?? 0}</strong>/5
                </span>
                <MomentumPips value={oppState?.momentum ?? 0} />
              </div>
              <div
                className={[
                  "mt-2.5 rounded-lg border px-2 py-1 text-center text-[10px] font-bold",
                  oppState?.trap_view.armed
                    ? "border-goldBright bg-gold/15 text-goldBright animate-pulse"
                    : "border-dashed border-gold/25 text-[#93A0BA]",
                ].join(" ")}
              >
                {oppState?.trap_view.armed ? "🂠 TRAP ARMED" : "🂠 No Trap"}
              </div>
            </section>
          )}

          {/* Private 1-Turn X-Ray Vertical Eval Bar */}
          {sock.xrayVisible && (
            <section
              className={[
                "panel-hairline flex flex-col items-center gap-2 rounded-2xl border-famVision p-3 shadow-[0_0_24px_rgba(167,139,250,0.28)]",
                sock.evalGlitch ? "eval-glitch" : "",
                gs?.smoke_active ? "blur-sm" : "",
              ].join(" ")}
            >
              <div className="flex w-full items-center justify-between text-[10px] font-bold">
                <span className="text-famVision">X-RAY</span>
                <span className="font-mono tabular-nums text-goldBright">
                  {sock.evalGlitch
                    ? "-9.4"
                    : sock.xrayEval !== null
                      ? `${sock.xrayEval >= 0 ? "+" : ""}${sock.xrayEval.toFixed(1)}`
                      : "—"}
                </span>
              </div>
              <div className="relative h-36 w-6 overflow-hidden rounded-full border border-gold/30 bg-obsidian">
                <motion.div
                  animate={{ height: sock.evalGlitch ? "12%" : `${evalPct}%` }}
                  transition={{ type: "spring", stiffness: 120, damping: 18 }}
                  className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-[#d7d0c0] to-[#fffdf8]"
                />
                <div className="absolute left-0 right-0 top-1/2 h-0.5 bg-gold" />
              </div>
              <span className="font-mono text-[9px] text-[#93A0BA]">THIS TURN</span>
            </section>
          )}

          {/* Captured Pieces Tray */}
          <section className="panel-hairline rounded-2xl p-3">
            <div className="mb-1.5 text-[10px] font-bold tracking-widest text-gold">CAPTURED</div>
            <div className="space-y-1 text-sm">
              <div className="flex items-center gap-1.5">
                <span className="w-3 font-mono text-[10px] font-bold text-gold">W</span>
                <span className="truncate opacity-85">{capByWhite.join("") || "—"}</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-3 font-mono text-[10px] font-bold text-gold">B</span>
                <span className="truncate opacity-85">{capByBlack.join("") || "—"}</span>
              </div>
            </div>
          </section>
        </aside>

        {/* CENTER STAGE: Turn Bar + Board + Bottom Card Dock */}
        <section className="flex flex-col items-center gap-2.5">
          <div
            className={[
              "flex w-full max-w-[min(56vh,520px)] items-center justify-between rounded-xl border px-3 py-1.5 text-[11px] font-bold tracking-wider",
              isMyTurn
                ? "border-goldBright bg-gold/15 text-goldBright shadow-[0_0_16px_rgba(229,192,123,0.18)]"
                : "border-white/10 bg-slatePanel/80 text-[#93A0BA]",
            ].join(" ")}
          >
            <span>
              {gs?.is_game_over
                ? "MATCH COMPLETE"
                : isSpectator
                  ? `SPECTATING · ${gs?.turn.toUpperCase()} TO MOVE`
                  : isMyTurn
                    ? "⚡ YOUR TURN"
                    : "OPPONENT'S TURN"}
            </span>
            <span className="font-mono text-[10px] tabular-nums">MOVE {gs?.turn_number ?? 0}</span>
          </div>

          {/* Contextual UX hints */}
          {targetingCard && (
            <div className="rounded-full border border-famSpace bg-[#0c221c] px-3 py-1 text-[11px] font-bold text-famSpace">
              Click a friendly non-King piece for {targetingCard.replace("_", " ")} (Esc to cancel)
            </div>
          )}
          {shieldWarning && (
            <div className="rounded-full border border-amber-400 bg-amber-950/80 px-3 py-1 text-[11px] font-bold text-amber-200">
              {shieldWarning}
            </div>
          )}
          {!isSpectator && gs?.smoke_pending_color === myColor && (
            <div className="animate-pulse rounded-full border border-famVision bg-[#161028] px-3 py-1 text-[11px] font-bold text-purple-200">
              Smoke armed — avoid checks to keep it hidden
            </div>
          )}
          {selfState?.forced_piece_type && !isSpectator && (
            <div className="animate-pulse rounded-full border border-famBluff bg-[#2d101a] px-3 py-1 text-[11px] font-bold text-rose-200">
              Loaded Dice! You must move a {PIECE_TYPE_NAMES[selfState.forced_piece_type]}
            </div>
          )}
          {selfState?.banned_move_uci && !isSpectator && (
            <div className="animate-pulse rounded-full border border-famBluff bg-[#2d101a] px-3 py-1 text-[11px] font-bold text-rose-200">
              Tax Collector! Play anything except {selfState.banned_move_uci}
            </div>
          )}

          <Chessboard
            gameState={gs}
            myColor={myColor}
            viewColor={myColor ?? (role === "black" ? "black" : "white")}
            targetingCard={targetingCard}
            onMove={(uci, wasCapture) => {
              sock.send({ type: "MOVE", uci });
              playSfx(wasCapture ? "capture" : "move", muted);
            }}
            onTargetSquare={handleTargetSquare}
            onShieldWarning={setShieldWarning}
          />

          {/* Bottom Dock: Your HUD + Fanned Card Hand */}
          {!isSpectator && (
            <section
              className={[
                "panel-hairline w-full max-w-[min(56vh,520px)] rounded-2xl p-3",
                isMyTurn ? "panel-hairline-active" : "",
              ].join(" ")}
            >
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-gold/30 bg-obsidian text-lg text-goldBright">
                    {selfKey === "white" ? "♔" : "♚"}
                  </span>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <strong className="text-xs font-bold">YOU ({selfKey.toUpperCase()})</strong>
                    {gs?.card_played_this_turn && isMyTurn && (
                      <span className="rounded-full border border-famVision bg-famVision/20 px-2 py-0.5 text-[9px] font-extrabold text-purple-200">
                        1 CARD USED THIS TURN
                      </span>
                    )}
                    {selfState?.shielded_square && (
                      <span className="inline-flex items-center gap-0.5 rounded-full border border-famSpace bg-famSpace/15 px-1.5 py-0.5 text-[9px] font-bold text-famSpace">
                        <Shield className="h-2.5 w-2.5" /> {selfState.shielded_square}
                      </span>
                    )}
                  </div>
                </div>

                <div className="relative flex items-center gap-2">
                  <AnimatePresence>
                    {sock.lastBaitBonus && (
                      <motion.span
                        initial={{ opacity: 0, y: 4, scale: 0.8 }}
                        animate={{ opacity: 1, y: -18, scale: 1.15 }}
                        exit={{ opacity: 0, y: -34 }}
                        className="pointer-events-none absolute right-0 top-0 font-mono text-xs font-black text-goldBright"
                      >
                        +{sock.lastBaitBonus}⚡ BAIT!
                      </motion.span>
                    )}
                  </AnimatePresence>
                  <span className="font-mono text-[11px] font-bold tabular-nums text-goldBright">
                    <Zap className="mr-0.5 inline h-3 w-3" />
                    {selfState?.momentum ?? 0}/5
                  </span>
                  <MomentumPips value={selfState?.momentum ?? 0} />
                </div>
              </div>

              <CardHand
                hand={selfState?.hand ?? []}
                momentum={selfState?.momentum ?? 0}
                isMyTurn={isMyTurn}
                isSpectator={isSpectator}
                cardUsedThisTurn={Boolean(gs?.card_played_this_turn)}
                trapArmed={Boolean(selfState?.active_trap || selfState?.trap_view.armed)}
                moveCount={gs?.move_count ?? 0}
                onPlayCard={handlePlayCard}
                onSetTrap={(cid) => sock.send({ type: "SET_TRAP", card_id: cid })}
              />
            </section>
          )}
        </section>

        {/* RIGHT RAIL: Broadcast Desk + Soundboard */}
        <aside>
          <BroadcastDesk
            commentary={sock.commentary}
            persona={persona}
            tone={tone}
            muted={muted}
            llmCallsUsed={gs?.llm_calls_used ?? 0}
            spectatorCount={gs?.spectator_count ?? 0}
            onPersona={(p) => {
              setPersona(p);
              sock.send({ type: "SET_PERSONA", persona: p });
            }}
            onTone={(t) => {
              setTone(t);
              sock.send({ type: "SET_TONE", tone: t });
            }}
            onToggleMute={() => {
              const next = !muted;
              setMuted(next);
              sock.send({ type: "TOGGLE_MUTE", muted: next });
            }}
            onSfx={(sfx) => {
              playSfx(sfx, muted);
              sock.send({ type: "SPECTATOR_SFX", sfx });
            }}
          />
        </aside>
      </main>

      {/* Modals */}
      {showLobby && <LobbyModal defaultRoom={roomId} onJoin={handleJoin} />}
      {sock.draftOffer && (
        <DraftModal
          offer={sock.draftOffer}
          hand={selfState?.hand ?? []}
          onPick={(chosen, discard) => {
            const payload: Record<string, unknown> = {
              type: "PICK_DRAFT",
              offer_id: sock.draftOffer!.offer_id,
              chosen_card: chosen,
            };
            if (discard) payload.discard_card = discard;
            sock.send(payload);
            sock.clearDraft();
          }}
        />
      )}
      {sock.gameOver && (
        <GameOverModal
          roomId={roomId}
          data={sock.gameOver}
          onRematch={() => {
            sock.send({ type: "REMATCH" });
            sock.clearGameOver();
          }}
        />
      )}
    </div>
  );
}
