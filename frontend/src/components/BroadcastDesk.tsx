import { AnimatePresence, motion } from "framer-motion";
import { Megaphone, Mic, Volume2, VolumeX, Zap } from "lucide-react";
import { PERSONA_OPTIONS, TONE_OPTIONS } from "../constants";
import type { CommentaryItem, PersonaId, ToneMode } from "../types";

interface BroadcastDeskProps {
  commentary: CommentaryItem[];
  persona: PersonaId;
  tone: ToneMode;
  muted: boolean;
  llmCallsUsed: number;
  spectatorCount: number;
  onPersona: (p: PersonaId) => void;
  onTone: (t: ToneMode) => void;
  onToggleMute: () => void;
  onSfx: (sfx: "vine_boom" | "airhorn" | "cricket") => void;
}

const MOOD_BORDER: Record<CommentaryItem["mood"], string> = {
  hype: "border-l-goldBright",
  banter: "border-l-famTime",
  self_roast: "border-l-famVision",
  blunder: "border-l-famBluff",
  fake: "border-l-famBluff animate-pulse",
  calm: "border-l-gold/50",
};

export function BroadcastDesk({
  commentary,
  persona,
  tone,
  muted,
  llmCallsUsed,
  spectatorCount,
  onPersona,
  onTone,
  onToggleMute,
  onSfx,
}: BroadcastDeskProps) {
  return (
    <div className="flex flex-col gap-3">
      <section className="panel-hairline flex flex-col gap-2.5 rounded-2xl p-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg border border-gold/30 bg-gold/10 text-goldBright">
              <Mic className="h-4 w-4" />
            </span>
            <h2 className="font-display text-xs font-bold tracking-widest text-goldBright">
              BROADCAST
            </h2>
          </div>
          <span className="rounded-full border border-gold/25 bg-obsidian/60 px-2 py-0.5 font-mono text-[10px] tabular-nums text-[#93A0BA]">
            AI {llmCallsUsed}/10
          </span>
        </div>

        {/* Persona Pills */}
        <div className="grid grid-cols-3 gap-1">
          {PERSONA_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => onPersona(opt.id)}
              className={[
                "rounded-lg border px-1.5 py-1 text-[10px] font-bold transition",
                persona === opt.id
                  ? "border-goldBright bg-gold/20 text-goldBright"
                  : "border-white/10 bg-obsidian/50 text-[#93A0BA] hover:border-gold/40",
              ].join(" ")}
            >
              {opt.label}
            </button>
          ))}
        </div>

        {/* Tone Pills */}
        <div className="grid grid-cols-3 gap-1">
          {TONE_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              onClick={() => onTone(opt.id)}
              className={[
                "rounded-lg border px-1.5 py-1 text-[10px] font-bold transition",
                tone === opt.id
                  ? "border-famTime bg-famTime/15 text-famTime"
                  : "border-white/10 bg-obsidian/50 text-[#93A0BA] hover:border-gold/40",
              ].join(" ")}
            >
              {opt.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={onToggleMute}
          className="flex items-center justify-center gap-1.5 rounded-lg border border-gold/25 bg-obsidian/60 px-2 py-1 text-[10px] font-bold text-white transition hover:border-goldBright"
        >
          {muted ? <VolumeX className="h-3.5 w-3.5 text-famBluff" /> : <Volume2 className="h-3.5 w-3.5 text-goldBright" />}
          {muted ? "Audio Muted" : "SFX + Voice On"}
        </button>

        {/* Live Commentary Feed */}
        <div className="flex max-h-[300px] flex-col gap-2 overflow-y-auto pr-1">
          <AnimatePresence initial={false}>
            {commentary.map((item) => (
              <motion.div
                key={item.id}
                initial={{ opacity: 0, x: 18 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0 }}
                transition={{ duration: 0.22 }}
                className={`rounded-xl border border-white/5 border-l-4 bg-obsidian/70 p-2.5 text-xs leading-snug ${MOOD_BORDER[item.mood]}`}
              >
                <div className="mb-1 flex flex-wrap items-center gap-1.5">
                  <span className="text-[9px] font-extrabold tracking-wider text-goldBright">
                    {item.persona.replace(/_/g, " ").toUpperCase()}
                  </span>
                  <span className="rounded-full bg-white/10 px-1.5 py-0.5 text-[8px] font-extrabold uppercase text-white">
                    {item.moodLabel}
                  </span>
                  {item.chip && (
                    <span className="rounded bg-white/5 px-1.5 py-0.5 font-mono text-[8px] font-bold text-[#93A0BA]">
                      {item.chip}
                    </span>
                  )}
                </div>
                <p className="text-[#E8ECF4]">{item.text}</p>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      </section>

      {/* Crowd SFX Soundboard */}
      <section className="panel-hairline rounded-2xl p-3">
        <div className="mb-2 flex items-center justify-between">
          <h2 className="font-display text-xs font-bold tracking-widest text-goldBright">
            SOUNDBOARD
          </h2>
          <span className="font-mono text-[10px] tabular-nums text-[#93A0BA]">
            {spectatorCount} LIVE
          </span>
        </div>
        <div className="grid grid-cols-3 gap-1.5">
          <motion.button
            whileTap={{ scale: 0.92 }}
            type="button"
            onClick={() => onSfx("vine_boom")}
            className="flex flex-col items-center gap-1 rounded-xl border border-gold/25 bg-obsidian/70 py-2 text-[9px] font-bold text-white hover:border-goldBright"
          >
            <Zap className="h-4 w-4 text-goldBright" />
            VINE BOOM
          </motion.button>
          <motion.button
            whileTap={{ scale: 0.92 }}
            type="button"
            onClick={() => onSfx("airhorn")}
            className="flex flex-col items-center gap-1 rounded-xl border border-gold/25 bg-obsidian/70 py-2 text-[9px] font-bold text-white hover:border-goldBright"
          >
            <Megaphone className="h-4 w-4 text-goldBright" />
            AIRHORN
          </motion.button>
          <motion.button
            whileTap={{ scale: 0.92 }}
            type="button"
            onClick={() => onSfx("cricket")}
            className="flex flex-col items-center gap-1 rounded-xl border border-gold/25 bg-obsidian/70 py-2 text-[9px] font-bold text-white hover:border-goldBright"
          >
            <VolumeX className="h-4 w-4 text-goldBright" />
            CRICKET
          </motion.button>
        </div>
      </section>
    </div>
  );
}
