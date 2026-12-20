import { useCallback, useEffect, useRef, useState } from "react";
import { playSfx } from "../constants";
import type {
  ActionBannerState,
  CardId,
  CommentaryItem,
  DraftOffer,
  GameOverState,
  GameStatePayload,
  PersonaId,
  RoleOption,
  ToneMode,
} from "../types";

export interface UseGameSocketResult {
  connected: boolean;
  connecting: boolean;
  playerId: string;
  gameState: GameStatePayload | null;
  draftOffer: DraftOffer | null;
  gameOver: GameOverState | null;
  commentary: CommentaryItem[];
  banner: ActionBannerState | null;
  evalGlitch: boolean;
  xrayEval: number | null;
  xrayVisible: boolean;
  lastBaitBonus: number | null;
  logs: string[];
  connect: (roomId: string, role: RoleOption) => void;
  send: (payload: Record<string, unknown>) => boolean;
  clearDraft: () => void;
  clearGameOver: () => void;
  dismissBanner: () => void;
}

function makePlayerId(): string {
  if (window.crypto?.randomUUID) {
    return `p-${window.crypto.randomUUID().slice(0, 8)}`;
  }
  return `p-${Math.random().toString(36).slice(2, 10)}`;
}

export function useGameSocket(
  muted: boolean,
  persona: PersonaId,
  tone: ToneMode,
): UseGameSocketResult {
  const [playerId] = useState<string>(() => makePlayerId());
  const [connected, setConnected] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [gameState, setGameState] = useState<GameStatePayload | null>(null);
  const [draftOffer, setDraftOffer] = useState<DraftOffer | null>(null);
  const [gameOver, setGameOver] = useState<GameOverState | null>(null);
  const [commentary, setCommentary] = useState<CommentaryItem[]>([
    {
      id: "welcome",
      persona: "OFFICIAL REF",
      mood: "calm",
      moodLabel: "LIVE",
      text: "Welcome to Gilded Gambit. Play bold, spring traps, and blame the engine.",
    },
  ]);
  const [banner, setBanner] = useState<ActionBannerState | null>(null);
  const [evalGlitch, setEvalGlitch] = useState(false);
  const [xrayEval, setXrayEval] = useState<number | null>(null);
  const [xrayTurn, setXrayTurn] = useState<number | null>(null);
  const [lastBaitBonus, setLastBaitBonus] = useState<number | null>(null);
  const [logs, setLogs] = useState<string[]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const manualCloseRef = useRef(false);
  const reconnectTimerRef = useRef<number | null>(null);
  const attemptsRef = useRef(0);
  const bannerTimerRef = useRef<number | null>(null);
  const mutedRef = useRef(muted);
  const personaRef = useRef(persona);
  const toneRef = useRef(tone);
  const roomRef = useRef("gambit-1");
  const roleRef = useRef<RoleOption>("white");

  mutedRef.current = muted;
  personaRef.current = persona;
  toneRef.current = tone;

  const pushLog = useCallback((text: string) => {
    setLogs((prev) => [text, ...prev].slice(0, 30));
  }, []);

  const pushCommentary = useCallback((item: Omit<CommentaryItem, "id">) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    setCommentary((prev) => [{ ...item, id }, ...prev].slice(0, 28));
  }, []);

  const showBanner = useCallback((next: Omit<ActionBannerState, "id">) => {
    if (bannerTimerRef.current) window.clearTimeout(bannerTimerRef.current);
    setBanner({ ...next, id: Date.now() });
    bannerTimerRef.current = window.setTimeout(() => setBanner(null), 2200);
  }, []);

  const send = useCallback((payload: Record<string, unknown>) => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      return false;
    }
    wsRef.current.send(JSON.stringify(payload));
    return true;
  }, []);

  const handleMessage = useCallback(
    (msg: { type: string; payload?: Record<string, unknown> }) => {
      const p = msg.payload ?? {};
      switch (msg.type) {
        case "game_state": {
          const state = p as unknown as GameStatePayload;
          setGameState(state);
          if (!state.is_game_over) setGameOver(null);
          // Hide X-Ray once the caster's turn ends
          const myColor =
            state.players.white.player_id === playerId
              ? "white"
              : state.players.black.player_id === playerId
                ? "black"
                : null;
          setXrayTurn((prevTurn) => {
            if (prevTurn === null) return null;
            if (state.turn !== myColor || state.turn_number !== prevTurn || state.is_game_over) {
              setXrayEval(null);
              return null;
            }
            return prevTurn;
          });
          break;
        }
        case "card_result": {
          const cardId = p.card_id as CardId | undefined;
          const actor = String(p.actor ?? "").toUpperCase();
          const message = String(p.message ?? "");
          const effectData = (p.effect_data ?? {}) as Record<string, unknown>;
          playSfx("card_play", mutedRef.current);
          showBanner({
            cardId,
            kicker: `${actor} PLAYED`,
            title: cardId ? cardId.replace(/_/g, " ").toUpperCase() : "CARD",
            subtitle: message,
            variant: "card",
          });
          pushLog(`${actor}: ${message}`);
          if (cardId === "x_ray" && "revealed_eval" in effectData) {
            const ev = typeof effectData.revealed_eval === "number" ? effectData.revealed_eval : null;
            setXrayEval(ev);
            setXrayTurn((prev) => prev ?? gameState?.turn_number ?? 0);
            const trapName =
              typeof effectData.revealed_trap === "string"
                ? effectData.revealed_trap.replace(/_/g, " ").toUpperCase()
                : "NONE";
            pushCommentary({
              persona: personaRef.current,
              mood: "hype",
              moodLabel: "X-RAY",
              text: `Eval ${ev !== null ? ev.toFixed(2) : "pending"} · Trap: ${trapName}`,
              chip: "X-RAY",
            });
          }
          break;
        }
        case "bait_triggered": {
          const bonus = Number(p.bonus ?? 2);
          playSfx("trap", mutedRef.current);
          setLastBaitBonus(bonus);
          window.setTimeout(() => setLastBaitBonus(null), 1200);
          showBanner({
            cardId: "bait",
            kicker: p.from_trap ? "BAIT TRAP SPRUNG" : "TOOK THE BAIT!",
            title: `+${bonus}⚡ MOMENTUM`,
            subtitle: String(p.message ?? ""),
            variant: "trap",
          });
          pushCommentary({
            persona: "OFFICIAL REF",
            mood: "hype",
            moodLabel: "BAIT!",
            text: String(p.message ?? "Hook, line, and sinker!"),
            chip: "BAIT +2⚡",
          });
          break;
        }
        case "trap_event": {
          const cardId = p.card_id as CardId | undefined;
          playSfx("trap", mutedRef.current);
          showBanner({
            cardId,
            kicker: "TRAP FLIPPED",
            title: cardId ? cardId.replace(/_/g, " ").toUpperCase() : "SURPRISE!",
            subtitle: String(p.message ?? ""),
            variant: "trap",
          });
          pushCommentary({
            persona: "OFFICIAL REF",
            mood: "blunder",
            moodLabel: "TRAP FLIP",
            text: String(p.message ?? "A face-down trap just sprang!"),
            chip: "TRAP",
          });
          break;
        }
        case "smoke_revealed": {
          showBanner({
            cardId: "smoke_bomb",
            kicker: "SMOKE CLEARED",
            title: "FOG LIFTED",
            subtitle: String(p.message ?? "Board synced to true position."),
            variant: "smoke",
          });
          pushLog(String(p.message ?? "Smoke cleared."));
          break;
        }
        case "tax_applied": {
          pushCommentary({
            persona: "OFFICIAL REF",
            mood: "blunder",
            moodLabel: "TAXED",
            text: String(p.message ?? "Last move rewound!"),
            chip: "TAX COLLECTOR",
          });
          break;
        }
        case "card_fizzled":
        case "trap_fizzled": {
          showBanner({
            cardId: p.card_id as CardId | undefined,
            kicker: msg.type === "trap_fizzled" ? "TRAP FIZZLED" : "CARD FIZZLED",
            title: "NOTICE",
            subtitle: String(p.message ?? ""),
            variant: "card",
          });
          pushLog(`FIZZLED: ${String(p.message ?? "")}`);
          break;
        }
        case "blunder_flash": {
          playSfx("blunder", mutedRef.current);
          const isFake = Boolean(p.fake);
          if (isFake) {
            setEvalGlitch(true);
            window.setTimeout(() => setEvalGlitch(false), 1400);
          }
          showBanner({
            cardId: "gaslight_signal",
            kicker: isFake ? "FAKE ALERT" : "BLUNDER",
            title: isFake ? "?? BLUNDER -9.4" : "EVAL COLLAPSE",
            subtitle: isFake
              ? "Gaslight Signal fired — don't trust the sirens!"
              : "Massive swing on the board.",
            variant: "blunder",
          });
          pushCommentary({
            persona: "gaslight_coach",
            mood: isFake ? "fake" : "blunder",
            moodLabel: isFake ? "FAKE ALERT" : "BLUNDER",
            text: isFake ? "Alarm bells ringing! Check your pulse, not the eval!" : "Huge eval swing!",
            chip: isFake ? "GASLIGHT" : "BLUNDER",
          });
          break;
        }
        case "draft_offer": {
          setDraftOffer(p as unknown as DraftOffer);
          pushLog("Draft offer received!");
          break;
        }
        case "commentary": {
          if (p.type === "spectator_sfx") {
            const sfx = String(p.sfx ?? "vine_boom");
            playSfx(sfx, mutedRef.current);
            pushCommentary({
              persona: "CROWD",
              mood: "banter",
              moodLabel: "SFX",
              text: `Triggered ${sfx.replace(/_/g, " ")}!`,
              chip: sfx.toUpperCase(),
            });
          } else if (typeof p.text === "string") {
            const isBlunder = Boolean(p.blunder_flash || p.event_type === "blunder");
            const mood = isBlunder
              ? "blunder"
              : p.emotion === "self_roast"
                ? "self_roast"
                : p.emotion === "hype"
                  ? "hype"
                  : "banter";
            pushCommentary({
              persona: String(p.persona ?? personaRef.current),
              mood,
              moodLabel:
                p.event_type === "ref_self_roast" ? "SELF-ROAST" : mood.toUpperCase(),
              text: p.text,
              chip: p.event_type ? String(p.event_type).replace(/_/g, " ").toUpperCase() : undefined,
            });
            if (typeof p.audio_url === "string" && !mutedRef.current) {
              new Audio(p.audio_url).play().catch(() => {});
            } else if (isBlunder) {
              playSfx("blunder", mutedRef.current);
            }
          }
          break;
        }
        case "game_over": {
          setGameOver(p as unknown as GameOverState);
          pushCommentary({
            persona: "OFFICIAL REF",
            mood: "hype",
            moodLabel: "FINAL",
            text: `Game Over! Result: ${String(p.result ?? "complete")}.`,
            chip: "GG",
          });
          break;
        }
        case "error": {
          const message = String(p.message ?? "Action rejected.");
          showBanner({
            kicker: "REJECTED",
            title: "ACTION BLOCKED",
            subtitle: message,
            variant: "error",
          });
          pushLog(`! ${message}`);
          break;
        }
        default:
          break;
      }
    },
    [gameState?.turn_number, playerId, pushCommentary, pushLog, showBanner],
  );

  const connect = useCallback(
    (roomId: string, role: RoleOption) => {
      if (reconnectTimerRef.current) window.clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) {
        manualCloseRef.current = true;
        wsRef.current.close();
      }
      manualCloseRef.current = false;
      roomRef.current = roomId;
      roleRef.current = role;
      setConnecting(true);

      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const roleParam = role === "spectator" ? "spectator" : "player";
      const idParam = role === "spectator" ? `spec-${playerId}` : playerId;
      const colorParam = role === "white" || role === "black" ? `&color=${role}` : "";
      const url = `${proto}//${window.location.host}/ws/${encodeURIComponent(roomId)}?player_id=${encodeURIComponent(idParam)}&role=${roleParam}${colorParam}`;

      const socket = new WebSocket(url);
      wsRef.current = socket;

      socket.addEventListener("open", () => {
        attemptsRef.current = 0;
        setConnected(true);
        setConnecting(false);
        pushLog(`Joined room ${roomId}`);
        if (role !== "spectator") {
          socket.send(JSON.stringify({ type: "SET_PERSONA", persona: personaRef.current }));
          socket.send(JSON.stringify({ type: "SET_TONE", tone: toneRef.current }));
          socket.send(JSON.stringify({ type: "TOGGLE_MUTE", muted: mutedRef.current }));
        }
      });

      socket.addEventListener("message", (ev) => {
        try {
          handleMessage(JSON.parse(ev.data as string));
        } catch {
          // ignore malformed frames
        }
      });

      socket.addEventListener("close", () => {
        setConnected(false);
        setConnecting(false);
        if (!manualCloseRef.current) {
          attemptsRef.current += 1;
          const delay = Math.min(8000, 1000 * 2 ** Math.min(attemptsRef.current, 3));
          reconnectTimerRef.current = window.setTimeout(() => {
            connect(roomRef.current, roleRef.current);
          }, delay);
        }
      });
    },
    [handleMessage, playerId, pushLog],
  );

  useEffect(() => {
    return () => {
      manualCloseRef.current = true;
      if (reconnectTimerRef.current) window.clearTimeout(reconnectTimerRef.current);
      if (bannerTimerRef.current) window.clearTimeout(bannerTimerRef.current);
      wsRef.current?.close();
    };
  }, []);

  return {
    connected,
    connecting,
    playerId,
    gameState,
    draftOffer,
    gameOver,
    commentary,
    banner,
    evalGlitch,
    xrayEval,
    xrayVisible: xrayTurn !== null,
    lastBaitBonus,
    logs,
    connect,
    send,
    clearDraft: () => setDraftOffer(null),
    clearGameOver: () => setGameOver(null),
    dismissBanner: () => setBanner(null),
  };
}
