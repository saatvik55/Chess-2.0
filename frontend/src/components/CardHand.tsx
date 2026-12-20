import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import { CARD_CATALOG, FAMILY_STYLES } from "../constants";
import type { CardId } from "../types";
import { CardIcon } from "./CardIcon";

interface CardHandProps {
  hand: CardId[];
  momentum: number;
  isMyTurn: boolean;
  isSpectator: boolean;
  cardUsedThisTurn: boolean;
  trapArmed: boolean;
  moveCount: number;
  onPlayCard: (cardId: CardId) => void;
  onSetTrap: (cardId: CardId) => void;
}

export function CardHand({
  hand,
  momentum,
  isMyTurn,
  isSpectator,
  cardUsedThisTurn,
  trapArmed,
  moveCount,
  onPlayCard,
  onSetTrap,
}: CardHandProps) {
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null);

  if (isSpectator) {
    return (
      <div className="rounded-xl border border-dashed border-gold/25 py-3 text-center text-xs text-[#93A0BA]">
        Spectating — fire Crowd SFX from the Broadcast Desk.
      </div>
    );
  }

  if (hand.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-gold/25 py-3 text-center text-xs text-[#93A0BA]">
        No cards in hand — draft on Q/R capture or hitting 5⚡ Momentum.
      </div>
    );
  }

  const fanRotations = hand.length === 3 ? [-3, 0, 3] : hand.length === 2 ? [-2, 2] : [0];

  return (
    <div className="relative grid grid-cols-3 items-start gap-2.5 pt-2">
      {hand.map((cardId, idx) => {
        const meta = CARD_CATALOG[cardId];
        const fam = FAMILY_STYLES[meta.family];
        const affordable = momentum >= meta.cost;
        const locked = !isMyTurn || !affordable || cardUsedThisTurn;
        const isSelected = selectedIdx === idx;
        const baseRotate = fanRotations[idx] ?? 0;

        let playDisableReason: string | null = null;
        if (!isMyTurn) playDisableReason = "Wait for your turn";
        else if (cardUsedThisTurn) playDisableReason = "1 card used";
        else if (!affordable) playDisableReason = `Need ${meta.cost}⚡`;
        else if (cardId === "tax_collector" && moveCount === 0) playDisableReason = "No move to undo";

        return (
          <motion.div
            key={`${cardId}-${idx}`}
            initial={{ opacity: 0, y: 20 }}
            animate={{
              opacity: locked && !isSelected ? 0.58 : 1,
              y: isSelected ? -16 : idx === 1 && hand.length === 3 ? -4 : 0,
              rotate: isSelected ? 0 : baseRotate,
              scale: isSelected ? 1.06 : 1,
            }}
            whileHover={{ y: -16, scale: 1.06, rotate: 0 }}
            transition={{ type: "spring", stiffness: 360, damping: 24 }}
            onClick={() => setSelectedIdx(isSelected ? null : idx)}
            className={[
              "group relative cursor-pointer overflow-visible rounded-xl border border-t-4 bg-gradient-to-br from-[#1d2334] to-[#0f121b] p-2.5 shadow-xl",
              fam.border,
              isMyTurn && affordable && !cardUsedThisTurn
                ? "border-gold/55 shadow-[0_0_16px_rgba(229,192,123,0.18)]"
                : "border-white/10",
              isSelected ? "z-20 ring-2 ring-goldBright" : "z-10 hover:z-20",
            ].join(" ")}
          >
            {/* Metallic sheen sweep */}
            <div className="pointer-events-none absolute inset-0 overflow-hidden rounded-xl">
              <div className="card-sheen absolute inset-0" />
            </div>

            <div className="mb-1.5 flex items-center justify-between">
              <span className={`text-[10px] font-extrabold uppercase tracking-wider ${fam.text}`}>
                {meta.family}
              </span>
              <span
                className={[
                  "rounded-full border px-1.5 py-0.5 font-mono text-[10px] font-bold tabular-nums",
                  affordable
                    ? "border-goldBright bg-gold/15 text-goldBright"
                    : "border-white/15 text-[#93A0BA]",
                ].join(" ")}
              >
                {meta.cost}⚡
              </span>
            </div>

            <div className={`mb-1.5 flex h-9 items-center justify-center rounded-lg ${fam.bg} ${fam.text}`}>
              <CardIcon cardId={cardId} className="h-5 w-5" />
            </div>

            <div className="font-display text-xs font-bold leading-tight text-white">{meta.name}</div>
            <p className="mt-0.5 line-clamp-2 text-[10px] leading-snug text-[#93A0BA]">{meta.desc}</p>

            {/* Floating Action Bar (does NOT shift sibling card heights!) */}
            <AnimatePresence>
              {isSelected && (
                <motion.div
                  initial={{ opacity: 0, y: -6, scale: 0.96 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -4, scale: 0.96 }}
                  className="absolute left-[-1px] right-[-1px] top-[calc(100%+6px)] z-30 flex flex-col gap-1 rounded-xl border border-goldBright bg-[#0F121B]/95 p-1.5 shadow-2xl"
                >
                  <button
                    type="button"
                    disabled={Boolean(playDisableReason)}
                    onClick={(e) => {
                      e.stopPropagation();
                      onPlayCard(cardId);
                      setSelectedIdx(null);
                    }}
                    className="w-full rounded-lg bg-gradient-to-r from-goldBright to-[#c9972c] px-2 py-1 text-[10px] font-extrabold text-[#120E06] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    {playDisableReason ?? (meta.targeted ? "Select Piece" : "Play Now")}
                  </button>

                  {meta.trapEligible && (
                    <button
                      type="button"
                      disabled={!isMyTurn || cardUsedThisTurn || trapArmed || momentum < 1}
                      onClick={(e) => {
                        e.stopPropagation();
                        onSetTrap(cardId);
                        setSelectedIdx(null);
                      }}
                      className="w-full rounded-lg border border-gold/40 bg-slatePanel px-2 py-1 text-[10px] font-bold text-goldBright transition hover:border-goldBright disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      {trapArmed ? "Trap Slot Full" : "SET_TRAP (1⚡)"}
                    </button>
                  )}
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        );
      })}
    </div>
  );
}
