import { motion } from "framer-motion";
import { Download, Eye, RotateCcw } from "lucide-react";
import { useState } from "react";
import { CARD_CATALOG, FAMILY_STYLES } from "../constants";
import type { CardId, DraftOffer, GameOverState, RoleOption } from "../types";
import { CardIcon } from "./CardIcon";

export function LobbyModal({
  defaultRoom,
  onJoin,
}: {
  defaultRoom: string;
  onJoin: (room: string, role: RoleOption) => void;
}) {
  const [room, setRoom] = useState(defaultRoom);
  const [role, setRole] = useState<RoleOption>("white");

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-obsidian/85 p-4 backdrop-blur-md">
      <motion.form
        initial={{ opacity: 0, scale: 0.92, y: 12 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        onSubmit={(e) => {
          e.preventDefault();
          onJoin(room.trim() || "gambit-1", role);
        }}
        className="w-full max-w-md rounded-2xl border border-gold/50 bg-slatePanel/95 p-6 text-center shadow-[0_24px_70px_rgba(0,0,0,0.75),0_0_38px_rgba(229,192,123,0.16)]"
      >
        <span className="inline-block rounded-full bg-gold px-3 py-0.5 text-[10px] font-extrabold tracking-widest text-obsidian">
          CHESS 2.0
        </span>
        <h2 className="mt-2 font-display text-3xl font-black tracking-wider text-goldBright">
          GILDED GAMBIT
        </h2>
        <p className="mt-1 text-xs text-[#93A0BA]">
          Momentum chess meets bluffing cards. Pick a room and take your seat.
        </p>

        <label className="mt-5 block text-left">
          <span className="text-[10px] font-bold tracking-widest text-gold">ROOM CODE</span>
          <input
            value={room}
            onChange={(e) => setRoom(e.target.value)}
            maxLength={32}
            className="mt-1 w-full rounded-xl border border-gold/30 bg-obsidian px-3 py-2.5 font-mono text-sm text-white outline-none focus:border-goldBright"
          />
        </label>

        <div className="mt-4 grid grid-cols-3 gap-2">
          {(
            [
              { id: "white", label: "White", sub: "First move", icon: "♔" },
              { id: "black", label: "Black", sub: "Counter", icon: "♚" },
              { id: "spectator", label: "Spectator", sub: "Crowd SFX", icon: null },
            ] as const
          ).map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => setRole(opt.id)}
              className={[
                "flex flex-col items-center gap-1 rounded-xl border p-3 transition",
                role === opt.id
                  ? "border-goldBright bg-gold/15 shadow-[0_0_16px_rgba(229,192,123,0.22)]"
                  : "border-white/10 bg-obsidian/60 hover:border-gold/40",
              ].join(" ")}
            >
              {opt.icon ? (
                <span className="text-2xl">{opt.icon}</span>
              ) : (
                <Eye className="h-6 w-6 text-goldBright" />
              )}
              <strong className="text-xs">{opt.label}</strong>
              <span className="text-[10px] text-[#93A0BA]">{opt.sub}</span>
            </button>
          ))}
        </div>

        <button
          type="submit"
          className="mt-5 w-full rounded-xl bg-gradient-to-r from-goldBright to-[#c9972c] py-3 font-display text-sm font-black tracking-widest text-obsidian transition hover:brightness-110"
        >
          ENTER ARENA
        </button>
      </motion.form>
    </div>
  );
}

export function DraftModal({
  offer,
  hand,
  onPick,
}: {
  offer: DraftOffer;
  hand: CardId[];
  onPick: (chosen: CardId, discard?: CardId) => void;
}) {
  const [chosen, setChosen] = useState<CardId | null>(null);
  const [discard, setDiscard] = useState<CardId | null>(null);
  const needsDiscard = offer.requires_discard && hand.length >= 3;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-obsidian/85 p-4 backdrop-blur-md">
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        className="w-full max-w-lg rounded-2xl border border-goldBright bg-slatePanel p-6 text-center shadow-2xl"
      >
        <span className="inline-block rounded-full bg-gold px-3 py-0.5 text-[10px] font-extrabold tracking-widest text-obsidian">
          DRAFT OFFER
        </span>
        <h2 className="mt-2 font-display text-2xl font-black text-white">Choose Your Card</h2>
        <p className="mt-1 text-xs text-[#93A0BA]">
          {offer.reason === "major_capture"
            ? "Major capture bonus! Claim 1 Rule Breaker card."
            : "Max Momentum (5⚡) reached! Claim 1 Rule Breaker card."}
        </p>

        <div className="mt-4 grid grid-cols-2 gap-3">
          {offer.options.map((cid) => {
            const meta = CARD_CATALOG[cid];
            const fam = FAMILY_STYLES[meta.family];
            return (
              <motion.button
                key={cid}
                type="button"
                whileHover={{ y: -8, scale: 1.04 }}
                onClick={() => setChosen(cid)}
                className={[
                  "rounded-xl border border-t-4 bg-obsidian/90 p-4 text-left transition",
                  fam.border,
                  chosen === cid
                    ? "border-goldBright ring-2 ring-goldBright shadow-[0_0_24px_rgba(247,213,110,0.35)]"
                    : "border-white/15",
                ].join(" ")}
              >
                <div className="mb-2 flex items-center justify-between">
                  <span className={`text-[10px] font-extrabold uppercase ${fam.text}`}>
                    {meta.family}
                  </span>
                  <span className="font-mono text-xs font-bold text-goldBright">{meta.cost}⚡</span>
                </div>
                <div className={`mb-2 flex h-12 items-center justify-center rounded-lg ${fam.bg} ${fam.text}`}>
                  <CardIcon cardId={cid} className="h-7 w-7" />
                </div>
                <div className="font-display text-sm font-bold text-white">{meta.name}</div>
                <p className="mt-1 text-[11px] text-[#93A0BA]">{meta.desc}</p>
              </motion.button>
            );
          })}
        </div>

        {needsDiscard && (
          <div className="mt-4 border-t border-white/10 pt-3">
            <p className="mb-2 text-xs font-semibold text-famBluff">
              Hand full (3/3) — pick 1 card to discard:
            </p>
            <div className="flex flex-wrap justify-center gap-2">
              {hand.map((hc, i) => (
                <button
                  key={`${hc}-${i}`}
                  type="button"
                  onClick={() => setDiscard(hc)}
                  className={[
                    "rounded-lg border px-2.5 py-1 text-xs font-bold transition",
                    discard === hc
                      ? "border-famBluff bg-famBluff/25 text-white"
                      : "border-white/15 bg-obsidian text-[#93A0BA]",
                  ].join(" ")}
                >
                  {CARD_CATALOG[hc]?.name ?? hc}
                </button>
              ))}
            </div>
          </div>
        )}

        <button
          type="button"
          disabled={!chosen || (needsDiscard && !discard)}
          onClick={() => chosen && onPick(chosen, discard ?? undefined)}
          className="mt-5 w-full rounded-xl bg-gradient-to-r from-goldBright to-[#c9972c] py-2.5 font-display text-xs font-black tracking-widest text-obsidian disabled:cursor-not-allowed disabled:opacity-40"
        >
          CLAIM CARD
        </button>
      </motion.div>
    </div>
  );
}

export function GameOverModal({
  roomId,
  data,
  onRematch,
}: {
  roomId: string;
  data: GameOverState;
  onRematch: () => void;
}) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-obsidian/85 p-4 backdrop-blur-md">
      <motion.div
        initial={{ opacity: 0, scale: 0.9 }}
        animate={{ opacity: 1, scale: 1 }}
        className="w-full max-w-md rounded-2xl border border-goldBright bg-slatePanel p-6 text-center shadow-2xl"
      >
        <span className="inline-block rounded-full bg-gold px-3 py-0.5 text-[10px] font-extrabold tracking-widest text-obsidian">
          MATCH COMPLETE
        </span>
        <h2 className="mt-2 font-display text-3xl font-black text-goldBright">GAME OVER</h2>
        <p className="mt-1 text-xs text-[#93A0BA]">Result: {data.result}</p>

        <div className="mt-4 grid grid-cols-3 gap-2">
          <div className="rounded-xl border border-gold/20 bg-obsidian/80 p-2.5">
            <span className="block text-[9px] uppercase text-[#93A0BA]">Biggest Choke</span>
            <strong className="font-mono text-xs text-goldBright">
              {data.biggest_choke
                ? `${data.biggest_choke.san} (-${data.biggest_choke.eval_drop.toFixed(1)})`
                : "None"}
            </strong>
          </div>
          <div className="rounded-xl border border-gold/20 bg-obsidian/80 p-2.5">
            <span className="block text-[9px] uppercase text-[#93A0BA]">Traps Flipped</span>
            <strong className="font-mono text-xs text-goldBright">{data.traps_triggered}</strong>
          </div>
          <div className="rounded-xl border border-gold/20 bg-obsidian/80 p-2.5">
            <span className="block text-[9px] uppercase text-[#93A0BA]">Most Chaotic</span>
            <strong className="text-xs text-goldBright">{data.most_chaotic_card}</strong>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap justify-center gap-2">
          <button
            type="button"
            onClick={onRematch}
            className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-goldBright to-[#c9972c] px-4 py-2 text-xs font-extrabold text-obsidian"
          >
            <RotateCcw className="h-3.5 w-3.5" /> Rematch
          </button>
          <a
            href={`/api/poster/${encodeURIComponent(roomId)}`}
            download={`gilded-gambit-${roomId}.png`}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-gold/40 bg-obsidian px-4 py-2 text-xs font-bold text-white hover:border-goldBright"
          >
            <Download className="h-3.5 w-3.5" /> Verdict Poster
          </a>
        </div>
      </motion.div>
    </div>
  );
}
