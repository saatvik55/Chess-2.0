import type { CardFamily, CardId, PersonaId, ToneMode } from "./types";

export interface CardMeta {
  name: string;
  family: CardFamily;
  cost: number;
  trapEligible: boolean;
  targeted?: boolean;
  desc: string;
}

export const CARD_CATALOG: Record<CardId, CardMeta> = {
  tax_collector: {
    name: "Tax Collector",
    family: "time",
    cost: 2,
    trapEligible: true,
    desc: "Undo opponent's last move; ban that UCI.",
  },
  double_tap: {
    name: "Double Tap",
    family: "time",
    cost: 3,
    trapEligible: false,
    desc: "Move the same pawn twice (no double capture).",
  },
  bait: {
    name: "Bait",
    family: "space",
    cost: 1,
    targeted: true,
    trapEligible: true,
    desc: "Mark friendly piece; +2⚡ if captured next turn.",
  },
  bodyguard: {
    name: "Bodyguard",
    family: "space",
    cost: 2,
    targeted: true,
    trapEligible: true,
    desc: "Shields 1 piece until next turn. Moving breaks it.",
  },
  smoke_bomb: {
    name: "Smoke Bomb",
    family: "vision",
    cost: 2,
    trapEligible: false,
    desc: "Hides your next move. Checks clear the smoke.",
  },
  x_ray: {
    name: "X-Ray",
    family: "vision",
    cost: 1,
    trapEligible: false,
    desc: "Private eval bar (1 turn), clear fog & peek trap.",
  },
  gaslight_signal: {
    name: "Gaslight Signal",
    family: "bluff",
    cost: 1,
    trapEligible: true,
    desc: "Fake red blunder flash + booth panic.",
  },
  loaded_dice: {
    name: "Loaded Dice",
    family: "bluff",
    cost: 2,
    trapEligible: true,
    desc: "Force opponent's next piece type.",
  },
};

export const FAMILY_STYLES: Record<
  CardFamily,
  { border: string; text: string; bg: string; hex: string }
> = {
  time: {
    border: "border-t-famTime",
    text: "text-famTime",
    bg: "bg-famTime/10",
    hex: "#22D3EE",
  },
  space: {
    border: "border-t-famSpace",
    text: "text-famSpace",
    bg: "bg-famSpace/10",
    hex: "#34D399",
  },
  vision: {
    border: "border-t-famVision",
    text: "text-famVision",
    bg: "bg-famVision/10",
    hex: "#A78BFA",
  },
  bluff: {
    border: "border-t-famBluff",
    text: "text-famBluff",
    bg: "bg-famBluff/10",
    hex: "#FB7185",
  },
};

export const PIECE_PATHS: Record<string, string> = {
  k: '<path d="M22.5 11.63V6M20 8h5"/><path d="M22.5 25s4.5-7.5 3-10.5c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.5 3 3 10.5 3 10.5"/><path d="M11.5 37c5.5 3.5 15.5 3.5 21 0v-7s9-4.5 6-10.5c-4-6.5-13.5-3.5-16 4V27v-3.5c-3.5-7.5-13-10.5-16-4-3 6 5 10 5 10V37z"/><path d="M11.5 30c5.5-3 15.5-3 21 0m-21 3.5c5.5-3 15.5-3 21 0m-21 3.5c5.5-3 15.5-3 21 0"/>',
  q: '<path d="M9 26c8.5-1.5 21-1.5 27 0l2-12-7 11V11l-5.5 13.5-3-15-3 15-5.5-14V25L7 14l2 12z"/><path d="M9 26c0 2 1.5 2 2.5 4 1 1.5 1 1 .5 3.5-1.5 1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.5 1 16.5 1 23 0 0 0 1.5-1 0-2.5 0 0 .5-1.5-1-2.5-.5-2.5-.5-2 .5-3.5 1-2 2.5-2 2.5-4-8.5-1.5-18.5-1.5-27 0z"/><circle cx="6" cy="12" r="2"/><circle cx="14" cy="9" r="2"/><circle cx="22.5" cy="8" r="2"/><circle cx="31" cy="9" r="2"/><circle cx="39" cy="12" r="2"/>',
  r: '<path d="M9 39h27v-3H9v3zm3.5-7l1.5-2.5h17l1.5 2.5h-20zm-.5 4v-4h21v4H12z"/><path d="M14 29.5v-13h17v13H14z"/><path d="M14 16.5L11 14h23l-3 2.5H14zM11 14V9h4v2h5V9h5v2h5V9h4v5H11z"/>',
  b: '<path d="M9 36c3.39-.97 10.11.43 13.5-2 3.39 2.43 10.11 1.03 13.5 2 0 0 1.65.54 3 2-.68.97-1.65.99-3 .5-3.39-.97-10.11.46-13.5-1-3.39 1.46-10.11.03-13.5 1-1.354.49-2.323.47-3-.5 1.354-1.94 3-2 3-2z"/><path d="M15 32c2.5 2.5 12.5 2.5 15 0 .5-1.5 0-2 0-2 0-2.5-2.5-4-2.5-4 5.5-1.5 6-11.5-5-15.5-11 4-10.5 14-5 15.5 0 0-2.5 1.5-2.5 4 0 0-.5.5 0 2z"/><circle cx="22.5" cy="8" r="2.5"/><path d="M17.5 26h10M15 30h15m-7.5-14.5v5M20 18h5"/>',
  n: '<path d="M22 10c10.5 1 16.5 8 16 29H15c0-9 10-6.5 8-21"/><path d="M24 18c.38 2.91-5.55 7.37-8 9-3 2-2.82 4.34-5 4-1.042-.94 1.41-3.04 0-3-1 0 .19 1.23-1 2-1 0-4.003 1-4-4 0-2 6-12 6-12s1.89-1.9 2-3.5c-.73-.994-.5-2-.5-3 1-1 3 2.5 3 2.5h2s.78-1.992 2.5-3c1 0 1 3 1 3"/><circle cx="15" cy="14.5" r="1"/>',
  p: '<path d="M22.5 9c-2.21 0-4 1.79-4 4 0 .89.29 1.71.78 2.38C17.33 16.5 16 18.59 16 21c0 2.03.94 3.84 2.41 5.03-3 1.06-7.41 5.55-7.41 13.47h23c0-7.92-4.41-12.41-7.41-13.47 1.47-1.19 2.41-3 2.41-5.03 0-2.41-1.33-4.5-3.28-5.62.49-.67.78-1.49.78-2.38 0-2.21-1.79-4-4-4z"/>',
};

export const PIECE_TYPE_NAMES: Record<number, string> = {
  1: "Pawn",
  2: "Knight",
  3: "Bishop",
  4: "Rook",
  5: "Queen",
  6: "King",
};

export const PERSONA_OPTIONS: { id: PersonaId; label: string; tag: string }[] = [
  { id: "esports_caster", label: "Caster", tag: "ESPORTS CASTER" },
  { id: "gaslight_coach", label: "Coach", tag: "GASLIGHT COACH" },
  { id: "disappointed_dad", label: "Dad", tag: "DISAPPOINTED DAD" },
];

export const TONE_OPTIONS: { id: ToneMode; label: string }[] = [
  { id: "hype_coach", label: "Hype" },
  { id: "banter", label: "Banter" },
  { id: "gaslight_chaos", label: "Chaos" },
];

export const FILES = ["a", "b", "c", "d", "e", "f", "g", "h"];
export const STARTING_FEN =
  "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

export function parseFen(fen: string): Map<string, string> {
  const map = new Map<string, string>();
  const placement = fen.split(" ")[0] ?? "";
  placement.split("/").forEach((row, rIdx) => {
    let fileIdx = 0;
    const rank = 8 - rIdx;
    for (const ch of row) {
      if (ch >= "1" && ch <= "8") fileIdx += Number(ch);
      else {
        map.set(`${FILES[fileIdx]}${rank}`, ch);
        fileIdx += 1;
      }
    }
  });
  return map;
}

export function isWhitePiece(ch: string | undefined): boolean {
  return Boolean(ch && ch === ch.toUpperCase());
}

// Lightweight Web Audio API synthesizer (zero external MP3 assets needed)
let sharedAudioCtx: AudioContext | null = null;

function getCtx(muted: boolean): AudioContext | null {
  if (muted) return null;
  if (!sharedAudioCtx) {
    const Ctx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!Ctx) return null;
    sharedAudioCtx = new Ctx();
  }
  if (sharedAudioCtx.state === "suspended") {
    sharedAudioCtx.resume().catch(() => {});
  }
  return sharedAudioCtx;
}

function tone(
  muted: boolean,
  freq: number,
  dur: number,
  type: OscillatorType = "sine",
  gainPeak = 0.14,
  endFreq?: number,
) {
  const ctx = getCtx(muted);
  if (!ctx) return;
  const now = ctx.currentTime;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, now);
  if (endFreq !== undefined) {
    osc.frequency.exponentialRampToValueAtTime(Math.max(20, endFreq), now + dur);
  }
  gain.gain.setValueAtTime(0.001, now);
  gain.gain.linearRampToValueAtTime(gainPeak, now + 0.014);
  gain.gain.exponentialRampToValueAtTime(0.001, now + dur);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + dur + 0.02);
}

export function playSfx(name: string, muted: boolean) {
  if (muted) return;
  switch (name) {
    case "move":
      tone(muted, 430, 0.06, "triangle", 0.11, 230);
      break;
    case "capture":
      tone(muted, 175, 0.14, "sawtooth", 0.16, 60);
      break;
    case "card_play":
      tone(muted, 320, 0.15, "triangle", 0.14, 760);
      setTimeout(() => tone(muted, 640, 0.13, "sine", 0.1, 960), 60);
      break;
    case "trap":
      tone(muted, 540, 0.12, "sawtooth", 0.13, 1020);
      setTimeout(() => tone(muted, 820, 0.22, "triangle", 0.14, 1240), 90);
      break;
    case "blunder":
    case "vine_boom":
      tone(muted, 108, 0.38, "sawtooth", 0.22, 42);
      break;
    case "airhorn":
      tone(muted, 520, 0.15, "sawtooth", 0.12);
      setTimeout(() => tone(muted, 520, 0.2, "sawtooth", 0.12), 110);
      setTimeout(() => tone(muted, 520, 0.32, "sawtooth", 0.12), 220);
      break;
    case "cricket":
      tone(muted, 2600, 0.05, "sine", 0.06);
      setTimeout(() => tone(muted, 2600, 0.05, "sine", 0.06), 110);
      setTimeout(() => tone(muted, 2600, 0.05, "sine", 0.06), 220);
      break;
    default:
      break;
  }
}
