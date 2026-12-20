(() => {
  "use strict";

  // -------- Inline SVG Chess Pieces (crisp silhouettes, zero external images) --------
  const PIECE_PATHS = {
    k: '<path d="M22.5 11.63V6M20 8h5"/><path d="M22.5 25s4.5-7.5 3-10.5c0 0-1-2.5-3-2.5s-3 2.5-3 2.5c-1.5 3 3 10.5 3 10.5"/><path d="M11.5 37c5.5 3.5 15.5 3.5 21 0v-7s9-4.5 6-10.5c-4-6.5-13.5-3.5-16 4V27v-3.5c-3.5-7.5-13-10.5-16-4-3 6 5 10 5 10V37z"/><path d="M11.5 30c5.5-3 15.5-3 21 0m-21 3.5c5.5-3 15.5-3 21 0m-21 3.5c5.5-3 15.5-3 21 0"/>',
    q: '<path d="M9 26c8.5-1.5 21-1.5 27 0l2-12-7 11V11l-5.5 13.5-3-15-3 15-5.5-14V25L7 14l2 12z"/><path d="M9 26c0 2 1.5 2 2.5 4 1 1.5 1 1 .5 3.5-1.5 1-1.5 2.5-1.5 2.5-1.5 1.5.5 2.5.5 2.5 6.5 1 16.5 1 23 0 0 0 1.5-1 0-2.5 0 0 .5-1.5-1-2.5-.5-2.5-.5-2 .5-3.5 1-2 2.5-2 2.5-4-8.5-1.5-18.5-1.5-27 0z"/><circle cx="6" cy="12" r="2"/><circle cx="14" cy="9" r="2"/><circle cx="22.5" cy="8" r="2"/><circle cx="31" cy="9" r="2"/><circle cx="39" cy="12" r="2"/>',
    r: '<path d="M9 39h27v-3H9v3zm3.5-7l1.5-2.5h17l1.5 2.5h-20zm-.5 4v-4h21v4H12z"/><path d="M14 29.5v-13h17v13H14z"/><path d="M14 16.5L11 14h23l-3 2.5H14zM11 14V9h4v2h5V9h5v2h5V9h4v5H11z"/>',
    b: '<path d="M9 36c3.39-.97 10.11.43 13.5-2 3.39 2.43 10.11 1.03 13.5 2 0 0 1.65.54 3 2-.68.97-1.65.99-3 .5-3.39-.97-10.11.46-13.5-1-3.39 1.46-10.11.03-13.5 1-1.354.49-2.323.47-3-.5 1.354-1.94 3-2 3-2z"/><path d="M15 32c2.5 2.5 12.5 2.5 15 0 .5-1.5 0-2 0-2 0-2.5-2.5-4-2.5-4 5.5-1.5 6-11.5-5-15.5-11 4-10.5 14-5 15.5 0 0-2.5 1.5-2.5 4 0 0-.5.5 0 2z"/><circle cx="22.5" cy="8" r="2.5"/><path d="M17.5 26h10M15 30h15m-7.5-14.5v5M20 18h5"/>',
    n: '<path d="M22 10c10.5 1 16.5 8 16 29H15c0-9 10-6.5 8-21"/><path d="M24 18c.38 2.91-5.55 7.37-8 9-3 2-2.82 4.34-5 4-1.042-.94 1.41-3.04 0-3-1 0 .19 1.23-1 2-1 0-4.003 1-4-4 0-2 6-12 6-12s1.89-1.9 2-3.5c-.73-.994-.5-2-.5-3 1-1 3 2.5 3 2.5h2s.78-1.992 2.5-3c1 0 1 3 1 3"/><circle cx="15" cy="14.5" r="1"/>',
    p: '<path d="M22.5 9c-2.21 0-4 1.79-4 4 0 .89.29 1.71.78 2.38C17.33 16.5 16 18.59 16 21c0 2.03.94 3.84 2.41 5.03-3 1.06-7.41 5.55-7.41 13.47h23c0-7.92-4.41-12.41-7.41-13.47 1.47-1.19 2.41-3 2.41-5.03 0-2.41-1.33-4.5-3.28-5.62.49-.67.78-1.49.78-2.38 0-2.21-1.79-4-4-4z"/>',
  };

  function pieceSvg(ch) {
    const isWhite = ch === ch.toUpperCase();
    const key = ch.toLowerCase();
    const fill = isWhite ? "#fbf7ee" : "#1a1d26";
    const stroke = isWhite ? "#2a2016" : "#d8dee9";
    return `<svg viewBox="0 0 45 45" fill="${fill}" stroke="${stroke}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${PIECE_PATHS[key] || ""}</svg>`;
  }

  // -------- Custom Inline SVG Card Emblems --------
  const CARD_EMBLEMS = {
    tax_collector: '<svg viewBox="0 0 32 32" fill="none" stroke="#22d3ee" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="16" cy="16" r="11"/><path d="M16 9v14M19.5 12.5c0-1.5-1.6-2.5-3.5-2.5s-3.5 1-3.5 2.5 1.6 2.2 3.5 2.5 3.5 1 3.5 2.5-1.6 2.5-3.5 2.5-3.5-1-3.5-2.5"/></svg>',
    double_tap: '<svg viewBox="0 0 32 32" fill="none" stroke="#22d3ee" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 16h12M13 10l6 6-6 6"/><path d="M14 16h12M21 10l6 6-6 6" opacity="0.65"/></svg>',
    bodyguard: '<svg viewBox="0 0 32 32" fill="none" stroke="#34d399" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 4l10 4v8c0 6.5-4.3 10.7-10 12-5.7-1.3-10-5.5-10-12V8l10-4z"/><path d="M12 16l3 3 5-6"/></svg>',
    bait: '<svg viewBox="0 0 32 32" fill="none" stroke="#f7d56e" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 5v11"/><circle cx="16" cy="8" r="2.2"/><path d="M16 16c0 6-5 10-8 7s-1-6 2-5"/><path d="M22 10l4 4m0-4l-4 4" stroke="#34d399"/></svg>',
    smoke_bomb: '<svg viewBox="0 0 32 32" fill="none" stroke="#a78bfa" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 22h14a5 5 0 0 0 .5-9.95A6.5 6.5 0 0 0 11 10.5a4.5 4.5 0 0 0-2 11.5z"/><path d="M12 26h8" opacity="0.6"/></svg>',
    x_ray: '<svg viewBox="0 0 32 32" fill="none" stroke="#a78bfa" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 16s5-8 13-8 13 8 13 8-5 8-13 8S3 16 3 16z"/><circle cx="16" cy="16" r="3.5" fill="#a78bfa"/></svg>',
    gaslight_signal: '<svg viewBox="0 0 32 32" fill="none" stroke="#fb7185" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 22v-6a6 6 0 0 1 12 0v6"/><path d="M7 22h18v3H7z"/><path d="M16 4v3M6 10l2 2M26 10l-2 2"/></svg>',
    loaded_dice: '<svg viewBox="0 0 32 32" fill="none" stroke="#fb7185" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="6" width="20" height="20" rx="4"/><circle cx="12" cy="12" r="1.4" fill="#fb7185"/><circle cx="20" cy="20" r="1.4" fill="#fb7185"/><circle cx="16" cy="16" r="1.4" fill="#fb7185"/></svg>',
  };

  // -------- Card Catalog (exact match to app/cards.py) --------
  const CARD_CATALOG = {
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
      desc: "Mark friendly piece; if captured, gain +2⚡.",
    },
    bodyguard: {
      name: "Bodyguard",
      family: "space",
      cost: 2,
      targeted: true,
      trapEligible: true,
      desc: "Shields 1 friendly piece until your next turn. Moving it breaks the shield.",
    },
    smoke_bomb: {
      name: "Smoke Bomb",
      family: "vision",
      cost: 2,
      trapEligible: false,
      desc: "Hides your next move from the opponent. Checks clear the smoke.",
    },
    x_ray: {
      name: "X-Ray",
      family: "vision",
      cost: 1,
      trapEligible: false,
      desc: "Clear fog, show eval & reveal enemy trap.",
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

  const PIECE_VALUES = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 };
  const STARTING_COUNTS = { p: 8, n: 2, b: 2, r: 2, q: 1 };
  const PIECE_UNICODE_MINI = {
    p: "♟", n: "♞", b: "♝", r: "♜", q: "♛",
    P: "♙", N: "♘", B: "♗", R: "♖", Q: "♕",
  };

  const PIECE_TYPE_NAMES = {
    1: "Pawn", 2: "Knight", 3: "Bishop", 4: "Rook", 5: "Queen", 6: "King",
  };

  const PERSONA_LABELS = {
    esports_caster: "ESPORTS CASTER",
    gaslight_coach: "GASLIGHT COACH",
    disappointed_dad: "DISAPPOINTED DAD",
  };

  const PERSONA_AVATARS = {
    esports_caster: "🎙",
    gaslight_coach: "🎭",
    disappointed_dad: "☕",
  };

  const FILES = ["a", "b", "c", "d", "e", "f", "g", "h"];

  // -------- State --------
  let ws = null;
  let manualClose = false;
  let reconnectTimer = null;
  let reconnectAttempts = 0;

  let currentRoom = "gambit-1";
  let currentRole = "white";
  let currentPersona = "esports_caster";
  let currentTone = "hype_coach";
  let playerId = getOrCreatePlayerId();
  let muted = false;

  let gameState = null;
  let boardMap = new Map();
  let selectedSquare = null;
  let dragFromSquare = null;
  let legalTargets = new Set();

  let selectedCardIndex = null;
  let pendingCardTarget = null;
  let prevSelfMomentum = null;
  let liveEvalWhite = 0.0;
  let xrayActive = false;
  let xrayTurnNumber = null;

  let activeDraft = null;
  let draftChosen = null;
  let draftDiscard = null;

  let audioCtx = null;
  let flashTimer = null;
  let castTimer = null;
  let vignetteTimer = null;

  // -------- DOM Refs --------
  const $ = (id) => document.getElementById(id);
  const el = {
    arena: $("arena"),
    vignette: $("vignette"),
    lobbyModal: $("lobby-modal"),
    joinForm: $("join-form"),
    roomInput: $("room-input"),
    roleGrid: $("role-grid"),
    openLobbyBtn: $("open-lobby-btn"),
    headerRoomCode: $("header-room-code"),
    copyLinkBtn: $("copy-link-btn"),
    headerRematchBtn: $("header-rematch-btn"),
    personaPills: $("persona-pills"),
    tonePills: $("tone-pills"),
    personaAvatar: $("persona-avatar"),
    muteBtn: $("mute-btn"),
    statusPill: $("connection-status"),
    statusText: $("status-text"),
    turnBar: $("turn-bar"),
    turnBarText: $("turn-bar-text"),
    turnBarMeta: $("turn-bar-meta"),
    boardFrame: $("board-frame"),
    board: $("chessboard"),
    targetingBanner: $("targeting-banner"),
    smokeBanner: $("smoke-banner"),
    forcedBanner: $("forced-banner"),
    oppStrip: $("opp-strip"),
    oppAvatar: $("opp-avatar"),
    oppLabel: $("opp-label"),
    oppTurnBadge: $("opp-turn-badge"),
    oppForcedBadge: $("opp-forced-badge"),
    oppShieldBadge: $("opp-shield-badge"),
    oppMomentumNum: $("opp-momentum-num"),
    oppPips: $("opp-pips"),
    oppTrapSlot: $("opp-trap-slot"),
    oppTrapLabel: $("opp-trap-label"),
    evalPanel: $("eval-panel"),
    evalValue: $("eval-value"),
    evalTrack: $("eval-track"),
    evalFill: $("eval-fill"),
    evalTag: $("eval-tag"),
    capByWhite: $("captured-by-white"),
    capByBlack: $("captured-by-black"),
    selfHud: $("self-hud"),
    selfAvatar: $("self-avatar"),
    selfLabel: $("self-label"),
    selfTurnBadge: $("self-turn-badge"),
    cardUsedPill: $("card-used-pill"),
    selfForcedBadge: $("self-forced-badge"),
    selfShieldBadge: $("self-shield-badge"),
    selfTrapSlot: $("self-trap-slot"),
    selfTrapLabel: $("self-trap-label"),
    selfPips: $("self-pips"),
    momentumCount: $("momentum-count"),
    momentumFloats: $("momentum-floats"),
    handCount: $("hand-count"),
    cardModeHint: $("card-mode-hint"),
    cardHand: $("card-hand"),
    commentaryFeed: $("commentary-feed"),
    llmBudget: $("llm-budget"),
    spectatorCount: $("spectator-count"),
    turnCounter: $("turn-counter"),
    eventLog: $("event-log"),
    castBanner: $("card-cast-banner"),
    castIcon: $("cast-icon"),
    castKicker: $("cast-kicker"),
    castName: $("cast-name"),
    castDesc: $("cast-desc"),
    flashOverlay: $("flash-overlay"),
    flashBadge: $("flash-badge"),
    flashTitle: $("flash-title"),
    flashSubtitle: $("flash-subtitle"),
    draftModal: $("draft-modal"),
    draftSubtitle: $("draft-subtitle"),
    draftOptions: $("draft-options"),
    discardSection: $("discard-section"),
    discardOptions: $("discard-options"),
    draftConfirmBtn: $("draft-confirm-btn"),
    gameoverModal: $("gameover-modal"),
    gameoverResult: $("gameover-result"),
    statChoke: $("stat-choke"),
    statTraps: $("stat-traps"),
    statCard: $("stat-card"),
    rematchBtn: $("rematch-btn"),
    posterLink: $("poster-link"),
    spectatorBanner: $("spectator-banner"),
    specTurnMeta: $("spec-turn-meta"),
    specWhiteCard: $("spec-white-card"),
    specWhiteTurn: $("spec-white-turn"),
    specWhiteId: $("spec-white-id"),
    specWhiteMom: $("spec-white-mom"),
    specWhitePips: $("spec-white-pips"),
    specWhiteHand: $("spec-white-hand"),
    specWhiteTrap: $("spec-white-trap"),
    specWhiteShield: $("spec-white-shield"),
    specWhiteForced: $("spec-white-forced"),
    specBlackCard: $("spec-black-card"),
    specBlackTurn: $("spec-black-turn"),
    specBlackId: $("spec-black-id"),
    specBlackMom: $("spec-black-mom"),
    specBlackPips: $("spec-black-pips"),
    specBlackHand: $("spec-black-hand"),
    specBlackTrap: $("spec-black-trap"),
    specBlackShield: $("spec-black-shield"),
    specBlackForced: $("spec-black-forced"),
  };

  function getOrCreatePlayerId() {
    if (window.crypto?.randomUUID) {
      return `p-${window.crypto.randomUUID().slice(0, 8)}`;
    }
    return `p-${Math.random().toString(36).slice(2, 10)}`;
  }

  // -------- Web Audio Synthesized SFX --------
  function ensureAudio() {
    if (muted) return null;
    if (!audioCtx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return null;
      audioCtx = new Ctx();
    }
    if (audioCtx.state === "suspended") audioCtx.resume().catch(() => {});
    return audioCtx;
  }

  function playTone(freq, duration, type = "sine", gainPeak = 0.14, freqEnd = null) {
    const ctx = ensureAudio();
    if (!ctx) return;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, now);
    if (freqEnd !== null) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(20, freqEnd), now + duration);
    }
    gain.gain.setValueAtTime(0.001, now);
    gain.gain.linearRampToValueAtTime(gainPeak, now + 0.014);
    gain.gain.exponentialRampToValueAtTime(0.001, now + duration);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + duration + 0.02);
  }

  function playSfx(name) {
    if (muted) return;
    switch (name) {
      case "move": playTone(430, 0.06, "triangle", 0.12, 230); break;
      case "capture": playTone(175, 0.14, "sawtooth", 0.17, 62); break;
      case "card_hover": playTone(680, 0.03, "sine", 0.04, 840); break;
      case "card_play":
        playTone(320, 0.16, "triangle", 0.15, 760);
        setTimeout(() => playTone(640, 0.14, "sine", 0.1, 960), 60);
        break;
      case "trap":
        playTone(540, 0.12, "sawtooth", 0.14, 1020);
        setTimeout(() => playTone(820, 0.24, "triangle", 0.15, 1240), 90);
        break;
      case "blunder":
      case "vine_boom":
        playTone(108, 0.4, "sawtooth", 0.22, 40);
        break;
      case "airhorn":
        playTone(520, 0.16, "sawtooth", 0.12);
        setTimeout(() => playTone(520, 0.2, "sawtooth", 0.12), 110);
        setTimeout(() => playTone(520, 0.34, "sawtooth", 0.12), 220);
        break;
      case "cricket":
        playTone(2600, 0.055, "sine", 0.06);
        setTimeout(() => playTone(2600, 0.055, "sine", 0.06), 110);
        setTimeout(() => playTone(2600, 0.055, "sine", 0.06), 220);
        break;
      default: break;
    }
  }

  // -------- Juice Helpers (GSAP + canvas-confetti + VanillaTilt) --------
  function fireConfetti(preset = "gold") {
    if (typeof window.confetti !== "function") return;
    if (preset === "victory") {
      const end = Date.now() + 1800;
      const colors = ["#f7d56e", "#d4af37", "#ffffff", "#34d399", "#22d3ee"];
      (function frame() {
        window.confetti({ particleCount: 5, angle: 60, spread: 65, origin: { x: 0, y: 0.65 }, colors });
        window.confetti({ particleCount: 5, angle: 120, spread: 65, origin: { x: 1, y: 0.65 }, colors });
        if (Date.now() < end) requestAnimationFrame(frame);
      })();
      return;
    }
    if (preset === "trap") {
      window.confetti({
        particleCount: 55,
        spread: 85,
        startVelocity: 38,
        origin: { y: 0.52 },
        colors: ["#f7d56e", "#ff4757", "#d4af37"],
      });
      return;
    }
    window.confetti({
      particleCount: 38,
      spread: 68,
      startVelocity: 30,
      origin: { y: 0.6 },
      colors: ["#f7d56e", "#d4af37", "#34d399", "#22d3ee"],
    });
  }

  function applyCardTilt(node) {
    if (window.VanillaTilt && node) {
      window.VanillaTilt.init(node, {
        max: 11,
        speed: 350,
        glare: true,
        "max-glare": 0.24,
        scale: 1.03,
      });
    }
  }

  function triggerShake(withRedVignette = false) {
    if (window.gsap) {
      window.gsap.fromTo(
        el.boardFrame,
        { x: -9, rotation: -0.6 },
        { x: 0, rotation: 0, duration: 0.48, ease: "elastic.out(1.2, 0.28)" }
      );
    } else {
      el.arena.classList.remove("shake");
      void el.arena.offsetWidth;
      el.arena.classList.add("shake");
    }
    if (withRedVignette) {
      clearTimeout(vignetteTimer);
      el.vignette.classList.add("active");
      vignetteTimer = setTimeout(() => el.vignette.classList.remove("active"), 550);
    }
  }

  function glitchEvalBar() {
    if (!xrayActive) return;
    el.evalTrack.classList.remove("glitch");
    void el.evalTrack.offsetWidth;
    el.evalTrack.classList.add("glitch");
    const prevVal = el.evalValue.textContent;
    el.evalValue.textContent = "-9.4";
    el.evalTag.textContent = "?? BLUNDER";
    el.evalFill.style.height = "12%";
    setTimeout(() => {
      if (!xrayActive) return;
      el.evalValue.textContent = prevVal;
      updateEvalBar(liveEvalWhite);
    }, 1400);
  }

  function showCastBanner(cardId, kicker = "CARD PLAYED", customDesc = null) {
    const def = CARD_CATALOG[cardId] || { name: cardId, desc: "" };
    clearTimeout(castTimer);
    el.castIcon.innerHTML = CARD_EMBLEMS[cardId] || "✦";
    el.castKicker.textContent = kicker;
    el.castName.textContent = def.name;
    el.castDesc.textContent = customDesc || def.desc;
    el.castBanner.classList.remove("hidden");
    if (window.gsap) {
      window.gsap.fromTo(
        el.castBanner,
        { y: -22, scale: 0.86, opacity: 0 },
        { y: 0, scale: 1, opacity: 1, duration: 0.38, ease: "back.out(1.8)" }
      );
    }
    castTimer = setTimeout(() => el.castBanner.classList.add("hidden"), 2100);
  }

  function showFlash(badge, title, subtitle, isTrap = false) {
    clearTimeout(flashTimer);
    el.flashOverlay.classList.remove("hidden", "trap-flash");
    if (isTrap) el.flashOverlay.classList.add("trap-flash");
    el.flashBadge.textContent = badge;
    el.flashTitle.textContent = title;
    el.flashSubtitle.textContent = subtitle || "";
    triggerShake(!isTrap);
    flashTimer = setTimeout(() => el.flashOverlay.classList.add("hidden"), 1850);
  }

  function spawnMomentumFloat(delta, suffix = "") {
    if (!delta) return;
    const node = document.createElement("span");
    node.className = delta > 0 ? "momentum-float" : "momentum-float spend";
    node.textContent = `${delta > 0 ? "+" : ""}${delta}⚡${suffix ? ` ${suffix}` : ""}`;
    el.momentumFloats.appendChild(node);
    setTimeout(() => node.remove(), 1100);
  }

  function setStatus(online, label) {
    const dot = el.statusPill.querySelector(".dot");
    dot.classList.toggle("online", online);
    dot.classList.toggle("offline", !online);
    el.statusText.textContent = label;
  }

  function addLog(text) {
    const item = document.createElement("div");
    item.className = "log-entry";
    item.textContent = text;
    el.eventLog.prepend(item);
    while (el.eventLog.children.length > 30) el.eventLog.lastChild.remove();
  }

  function addCommentary(personaKey, moodLabel, text, moodClass = "calm", chipLabel = null) {
    el.commentaryFeed.querySelectorAll(".ticker-item.latest").forEach((n) => n.classList.remove("latest"));
    const item = document.createElement("div");
    item.className = `ticker-item mood-${moodClass} latest`;

    const meta = document.createElement("div");
    meta.className = "ticker-meta";
    const pBadge = document.createElement("span");
    pBadge.className = "persona-badge";
    pBadge.textContent = PERSONA_LABELS[personaKey] || String(personaKey).toUpperCase();
    const mPill = document.createElement("span");
    mPill.className = "mood-pill";
    mPill.textContent = moodLabel;
    meta.append(pBadge, mPill);

    if (chipLabel) {
      const chip = document.createElement("span");
      chip.className = "event-chip";
      chip.textContent = chipLabel;
      meta.appendChild(chip);
    }

    const p = document.createElement("p");
    p.className = "type-cursor";
    item.append(meta, p);
    el.commentaryFeed.prepend(item);
    el.commentaryFeed.scrollTo({ top: 0, behavior: "smooth" });

    const fullText = String(text || "");
    let idx = 0;
    const step = Math.max(1, Math.ceil(fullText.length / 26));
    const timer = setInterval(() => {
      idx += step;
      if (idx >= fullText.length) {
        p.textContent = fullText;
        p.classList.remove("type-cursor");
        clearInterval(timer);
      } else {
        p.textContent = fullText.slice(0, idx);
      }
    }, 18);

    while (el.commentaryFeed.children.length > 25) el.commentaryFeed.lastChild.remove();
  }

  function sendWS(payload) {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      addLog("Not connected to server.");
      return false;
    }
    ws.send(JSON.stringify(payload));
    return true;
  }

  // -------- Chess Helpers --------
  function parseFen(fen) {
    const map = new Map();
    const placement = fen.split(" ")[0];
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

  function isWhitePiece(ch) {
    return Boolean(ch && ch === ch.toUpperCase());
  }

  function myColorKey() {
    if (!gameState) return null;
    if (gameState.players.white?.player_id === playerId) return "white";
    if (gameState.players.black?.player_id === playerId) return "black";
    return null;
  }

  function computeMaterialAndCaptured() {
    const whitePresent = { p: 0, n: 0, b: 0, r: 0, q: 0 };
    const blackPresent = { p: 0, n: 0, b: 0, r: 0, q: 0 };
    let matWhite = 0;
    let matBlack = 0;

    for (const ch of boardMap.values()) {
      const k = ch.toLowerCase();
      if (isWhitePiece(ch)) {
        if (k in whitePresent) whitePresent[k] += 1;
        matWhite += PIECE_VALUES[k] || 0;
      } else {
        if (k in blackPresent) blackPresent[k] += 1;
        matBlack += PIECE_VALUES[k] || 0;
      }
    }

    const capByW = [];
    const capByB = [];
    for (const k of ["q", "r", "b", "n", "p"]) {
      for (let i = 0; i < Math.max(0, STARTING_COUNTS[k] - blackPresent[k]); i++) {
        capByW.push(PIECE_UNICODE_MINI[k]);
      }
      for (let i = 0; i < Math.max(0, STARTING_COUNTS[k] - whitePresent[k]); i++) {
        capByB.push(PIECE_UNICODE_MINI[k.toUpperCase()]);
      }
    }
    el.capByWhite.textContent = capByW.length ? capByW.join("") : "—";
    el.capByBlack.textContent = capByB.length ? capByB.join("") : "—";
    return matWhite - matBlack;
  }

  function updateEvalBar(scoreWhite) {
    liveEvalWhite = scoreWhite;
    const clamped = Math.max(-8, Math.min(8, scoreWhite));
    const pct = 50 + (clamped / 8) * 45;
    el.evalFill.style.height = `${pct}%`;
    el.evalValue.textContent = `${scoreWhite >= 0 ? "+" : ""}${scoreWhite.toFixed(1)}`;
    el.evalTag.textContent =
      Math.abs(scoreWhite) < 0.4 ? "EVEN" : scoreWhite > 0 ? "WHITE +" : "BLACK +";
  }

  function computePseudoLegalTargets(fromSq) {
    const targets = new Set();
    const piece = boardMap.get(fromSq);
    if (!piece) return targets;
    const white = isWhitePiece(piece);
    const f0 = FILES.indexOf(fromSq[0]);
    const r0 = Number(fromSq[1]);
    const p = piece.toLowerCase();

    const addIfValid = (f, r) => {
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

    const slide = (dirs) => {
      for (const [df, dr] of dirs) {
        let f = f0 + df;
        let r = r0 + dr;
        while (addIfValid(f, r)) {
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
      ]) addIfValid(f0 + df, r0 + dr);
    } else if (p === "b") {
      slide([[-1, -1], [-1, 1], [1, -1], [1, 1]]);
    } else if (p === "r") {
      slide([[-1, 0], [1, 0], [0, -1], [0, 1]]);
    } else if (p === "q") {
      slide([
        [-1, -1], [-1, 1], [1, -1], [1, 1],
        [-1, 0], [1, 0], [0, -1], [0, 1],
      ]);
    } else if (p === "k") {
      for (let df = -1; df <= 1; df++) {
        for (let dr = -1; dr <= 1; dr++) {
          if (df || dr) addIfValid(f0 + df, r0 + dr);
        }
      }
    }
    return targets;
  }

  function findKingSquare(colorKey) {
    const target = colorKey === "white" ? "K" : "k";
    for (const [sq, ch] of boardMap.entries()) {
      if (ch === target) return sq;
    }
    return null;
  }

  function submitMove(fromSq, toSq) {
    const myColor = myColorKey();
    if (!myColor || !gameState || gameState.turn !== myColor) return;
    const movingPiece = boardMap.get(fromSq);
    const isPromotion =
      movingPiece &&
      movingPiece.toLowerCase() === "p" &&
      ((myColor === "white" && toSq.endsWith("8")) ||
        (myColor === "black" && toSq.endsWith("1")));
    const uci = `${fromSq}${toSq}${isPromotion ? "q" : ""}`;
    const bannedUci = gameState?.players?.[myColor]?.banned_move_uci;
    if (bannedUci && uci === bannedUci) {
      showCastBanner("tax_collector", "MOVE BANNED", `Tax Collector forbids replaying ${bannedUci}.`);
      addLog(`Blocked banned move ${bannedUci}`);
      selectedSquare = null;
      dragFromSquare = null;
      legalTargets.clear();
      return;
    }
    const wasCapture = Boolean(boardMap.get(toSq));
    sendWS({ type: "MOVE", uci });
    playSfx(wasCapture ? "capture" : "move");
    if (wasCapture) triggerShake(false);
    selectedSquare = null;
    dragFromSquare = null;
    legalTargets.clear();
  }

  // -------- Rendering --------
  function renderPips(container, value, animate = false) {
    container.innerHTML = "";
    for (let i = 1; i <= 5; i++) {
      const pip = document.createElement("span");
      pip.className = i <= value ? "pip filled" : "pip";
      if (animate && i === value) pip.classList.add("pop");
      container.appendChild(pip);
    }
  }

  function renderBoard() {
    el.board.innerHTML = "";
    const myColor = myColorKey();
    const viewColor = myColor || (currentRole === "black" ? "black" : "white");
    const flip = viewColor === "black";

    const lastUci = gameState?.last_move_uci || null;
    const lastFrom = lastUci ? lastUci.slice(0, 2) : null;
    const lastTo = lastUci ? lastUci.slice(2, 4) : null;
    const smokeFog =
      myColor !== null &&
      Boolean(gameState?.smoke_active || gameState?.players?.[myColor]?.smoke_hidden_last_move);

    const whiteShield = gameState?.players?.white?.shielded_square || null;
    const blackShield = gameState?.players?.black?.shielded_square || null;
    const myBaitSquare = myColor !== null ? gameState?.players?.[myColor]?.bait_square || null : null;
    const bannedUci = myColor !== null ? gameState?.players?.[myColor]?.banned_move_uci || null : null;
    const bannedFrom = bannedUci ? bannedUci.slice(0, 2) : null;
    const bannedTo = bannedUci ? bannedUci.slice(2, 4) : null;
    const checkedKingSq = gameState?.is_check ? findKingSquare(gameState.turn) : null;

    for (let row = 0; row < 8; row++) {
      const rank = flip ? row + 1 : 8 - row;
      for (let col = 0; col < 8; col++) {
        const fileIdx = flip ? 7 - col : col;
        const sq = `${FILES[fileIdx]}${rank}`;
        const isLight = (fileIdx + rank) % 2 === 1;

        const sqEl = document.createElement("div");
        sqEl.className = `square ${isLight ? "light" : "dark"}`;
        sqEl.dataset.square = sq;
        sqEl.setAttribute("role", "gridcell");

        if (sq === selectedSquare) sqEl.classList.add("selected");
        if (!smokeFog && (sq === lastFrom || sq === lastTo)) sqEl.classList.add("last-move");
        if (smokeFog && sq === lastTo) sqEl.classList.add("last-move-fog");
        if (sq === whiteShield || sq === blackShield) sqEl.classList.add("shielded");
        if (sq === myBaitSquare) sqEl.classList.add("baited");
        if (sq === checkedKingSq) sqEl.classList.add("in-check");
        if (bannedUci && selectedSquare === bannedFrom && sq === bannedTo) {
          sqEl.classList.add("banned-hover");
        }

        const piece = boardMap.get(sq);
        const mine =
          piece &&
          myColor !== null &&
          (myColor === "white" ? isWhitePiece(piece) : !isWhitePiece(piece));

        if (pendingCardTarget && mine && piece.toLowerCase() !== "k") {
          sqEl.classList.add("targetable");
        }

        if (legalTargets.has(sq)) {
          sqEl.classList.add("legal");
          if (piece) sqEl.classList.add("occupied");
        }

        if (piece) {
          const pEl = document.createElement("div");
          pEl.className = "piece-svg";
          pEl.innerHTML = pieceSvg(piece);
          pEl.draggable = Boolean(mine && !pendingCardTarget && gameState?.turn === myColor);
          pEl.addEventListener("dragstart", (e) => {
            if (!pEl.draggable) {
              e.preventDefault();
              return;
            }
            dragFromSquare = sq;
            selectedSquare = sq;
            legalTargets = computePseudoLegalTargets(sq);
            e.dataTransfer?.setData("text/plain", sq);
            setTimeout(() => renderBoard(), 0);
          });
          sqEl.appendChild(pEl);
        }

        sqEl.addEventListener("dragover", (e) => {
          if (dragFromSquare && dragFromSquare !== sq) {
            e.preventDefault();
            sqEl.classList.add("drag-over");
          }
        });
        sqEl.addEventListener("dragleave", () => sqEl.classList.remove("drag-over"));
        sqEl.addEventListener("drop", (e) => {
          e.preventDefault();
          sqEl.classList.remove("drag-over");
          const from = dragFromSquare || e.dataTransfer?.getData("text/plain");
          if (!from || from === sq) return;
          submitMove(from, sq);
          renderBoard();
        });

        if (row === 7) {
          const fCoord = document.createElement("span");
          fCoord.className = "sq-coord file";
          fCoord.textContent = FILES[fileIdx];
          sqEl.appendChild(fCoord);
        }
        if (col === 0) {
          const rCoord = document.createElement("span");
          rCoord.className = "sq-coord rank";
          rCoord.textContent = String(rank);
          sqEl.appendChild(rCoord);
        }

        sqEl.addEventListener("click", () => onSquareClick(sq));
        el.board.appendChild(sqEl);
      }
    }
  }

  function renderHand(selfState, isMyTurn) {
    el.cardHand.innerHTML = "";
    const hand = selfState?.hand || [];
    el.handCount.textContent = `(${hand.length}/3)`;
    if (selectedCardIndex !== null && selectedCardIndex >= hand.length) {
      selectedCardIndex = null;
    }

    if (!hand.length) {
      const empty = document.createElement("div");
      empty.className = "empty-hand";
      empty.textContent = myColorKey()
        ? "No cards in hand — draft on Q/R capture or hitting 5⚡ Momentum."
        : "Spectating — fire Crowd SFX from the right rail.";
      el.cardHand.appendChild(empty);
      return;
    }

    const momentum = selfState.momentum || 0;
    const trapArmed = Boolean(selfState.active_trap || selfState.trap_view?.armed);
    const cardUsedThisTurn = Boolean(isMyTurn && gameState?.card_played_this_turn);
    el.cardUsedPill.classList.toggle("hidden", !cardUsedThisTurn);

    if (cardUsedThisTurn) {
      el.cardModeHint.textContent = "1 card per turn used — make your chess move!";
    } else if (!pendingCardTarget) {
      el.cardModeHint.textContent = "Click a card to play or arm as a trap.";
    }

    hand.forEach((cardId, handIdx) => {
      const def = CARD_CATALOG[cardId] || {
        name: cardId,
        family: "bluff",
        cost: 1,
        trapEligible: true,
        desc: "Rule Breaker card.",
      };
      const affordable = momentum >= def.cost;
      const isSelected = selectedCardIndex === handIdx;

      const card = document.createElement("article");
      card.className = "game-card";
      card.dataset.family = def.family;
      if (isMyTurn && affordable && !cardUsedThisTurn) card.classList.add("playable");
      if (!affordable || cardUsedThisTurn) card.classList.add("locked");
      if (isSelected) card.classList.add("selected");
      card.title = def.desc;

      card.addEventListener("mouseenter", () => playSfx("card_hover"));
      card.addEventListener("click", () => {
        selectedCardIndex = isSelected ? null : handIdx;
        renderHand(selfState, isMyTurn);
      });

      card.innerHTML = `
        <div class="card-top">
          <span class="card-family">${def.family}</span>
          <span class="card-cost">${def.cost}⚡</span>
        </div>
        <div class="card-emblem">${CARD_EMBLEMS[cardId] || "✦"}</div>
        <div class="card-name">${def.name}</div>
        <p class="card-desc">${def.desc}</p>
      `;

      if (!affordable && !isSelected) {
        const lock = document.createElement("div");
        lock.className = "lock-hint";
        lock.textContent = `Need ${def.cost}⚡`;
        card.appendChild(lock);
      }

      if (isSelected) {
        const bar = document.createElement("div");
        bar.className = "card-action-bar";

        const playBtn = document.createElement("button");
        playBtn.type = "button";
        playBtn.className = "btn btn-primary";
        playBtn.textContent = def.targeted ? "Select Piece" : "Play Now";

        let disableReason = null;
        if (!isMyTurn) disableReason = "Wait for your turn";
        else if (cardUsedThisTurn) disableReason = "1 card per turn used";
        else if (!affordable) disableReason = `Need ${def.cost}⚡ Momentum`;
        else if (cardId === "tax_collector" && (gameState?.move_count || 0) === 0) {
          disableReason = "No previous move to undo";
        }
        playBtn.disabled = Boolean(disableReason);
        if (disableReason) {
          playBtn.title = disableReason;
          playBtn.textContent = disableReason;
        }
        playBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          onPlayCard(cardId);
        });
        bar.appendChild(playBtn);

        if (def.trapEligible !== false) {
          const trapBtn = document.createElement("button");
          trapBtn.type = "button";
          trapBtn.className = "btn";
          let trapDisableReason = null;
          if (!isMyTurn) trapDisableReason = "Wait for your turn";
          else if (cardUsedThisTurn) trapDisableReason = "1 card per turn used";
          else if (trapArmed) trapDisableReason = "Trap Slot Full";
          else if (momentum < 1) trapDisableReason = "Need 1⚡ Momentum";

          trapBtn.textContent = trapDisableReason || "Set as Trap (1⚡)";
          trapBtn.disabled = Boolean(trapDisableReason);
          if (trapDisableReason) trapBtn.title = trapDisableReason;
          trapBtn.addEventListener("click", (e) => {
            e.stopPropagation();
            sendWS({ type: "SET_TRAP", card_id: cardId });
            playSfx("card_play");
            showCastBanner(cardId, "TRAP ARMED", "Hidden face-down for 1⚡ Momentum.");
            selectedCardIndex = null;
            addLog("Armed face-down trap (-1⚡)");
          });
          bar.appendChild(trapBtn);
        }

        card.appendChild(bar);
      }

      el.cardHand.appendChild(card);
      if (!isSelected) applyCardTilt(card);
    });
  }

  function renderGameState() {
    if (!gameState) return;
    boardMap = parseFen(gameState.fen);
    computeMaterialAndCaptured();

    const isSpectator = myColorKey() === null;
    const selfKey = myColorKey() || "white";
    const oppKey = selfKey === "white" ? "black" : "white";
    const selfState = gameState.players[selfKey];
    const oppState = gameState.players[oppKey];
    const isMyTurn = !isSpectator && gameState.turn === selfKey && !gameState.is_game_over;

    // X-Ray eval bar is visible ONLY to the caster and disappears once their turn ends.
    if (
      xrayActive &&
      (!isMyTurn || gameState.turn_number !== xrayTurnNumber || gameState.is_game_over)
    ) {
      xrayActive = false;
      xrayTurnNumber = null;
    }
    el.evalPanel.classList.toggle("hidden", !xrayActive);

    // Toggle dedicated symmetric Spectator Broadcast Screen
    el.arena.classList.toggle("spectator-mode", isSpectator);
    el.spectatorBanner.classList.toggle("hidden", !isSpectator);
    if (isSpectator) {
      el.specTurnMeta.textContent = `MOVE ${gameState.turn_number}`;
      const renderSpecSide = (sideKey, refs) => {
        const s = gameState.players[sideKey];
        const isTurn = gameState.turn === sideKey && !gameState.is_game_over;
        refs.card.classList.toggle("active-turn", isTurn);
        refs.turn.classList.toggle("hidden", !isTurn);
        refs.id.textContent =
          s.player_id && !s.player_id.startsWith("pending-")
            ? s.player_id
            : "Waiting for player…";
        refs.mom.textContent = String(s.momentum || 0);
        renderPips(refs.pips, s.momentum || 0, false);
        const hCount = typeof s.hand_count === "number" ? s.hand_count : (s.hand?.length || 0);
        refs.hand.textContent = `🃏 ${hCount}/3`;
        const armed = Boolean(s.trap_view?.armed);
        refs.trap.classList.toggle("trap-armed", armed);
        refs.trap.textContent = armed ? "🂠 Trap Armed" : "🂠 No Trap";
        refs.shield.classList.toggle("hidden", !s.shielded_square);
        if (s.shielded_square) refs.shield.textContent = `🛡 ${s.shielded_square}`;
        refs.forced.classList.toggle("hidden", !s.forced_piece_type);
        if (s.forced_piece_type) {
          refs.forced.textContent = `🎲 ${PIECE_TYPE_NAMES[s.forced_piece_type] || "Piece"}`;
        }
      };
      renderSpecSide("white", {
        card: el.specWhiteCard,
        turn: el.specWhiteTurn,
        id: el.specWhiteId,
        mom: el.specWhiteMom,
        pips: el.specWhitePips,
        hand: el.specWhiteHand,
        trap: el.specWhiteTrap,
        shield: el.specWhiteShield,
        forced: el.specWhiteForced,
      });
      renderSpecSide("black", {
        card: el.specBlackCard,
        turn: el.specBlackTurn,
        id: el.specBlackId,
        mom: el.specBlackMom,
        pips: el.specBlackPips,
        hand: el.specBlackHand,
        trap: el.specBlackTrap,
        shield: el.specBlackShield,
        forced: el.specBlackForced,
      });
    }

    el.headerRoomCode.textContent = currentRoom;
    el.turnCounter.textContent = `Move ${gameState.turn_number}`;
    el.turnBarMeta.textContent = `MOVE ${gameState.turn_number}`;
    el.llmBudget.textContent = `AI ${gameState.llm_calls_used || 0}/10`;
    el.spectatorCount.textContent = `${gameState.spectator_count || 0} LIVE`;

    el.selfAvatar.textContent = selfKey === "white" ? "♔" : "♚";
    el.oppAvatar.textContent = oppKey === "white" ? "♔" : "♚";
    el.selfLabel.textContent = isSpectator ? "WHITE" : `You (${selfKey.toUpperCase()})`;
    el.oppLabel.textContent = `Opponent (${oppKey.toUpperCase()})`;

    el.selfTurnBadge.classList.toggle("hidden", !isMyTurn);
    el.oppTurnBadge.classList.toggle("hidden", gameState.turn !== oppKey);
    el.selfHud.classList.toggle("active-turn", isMyTurn);
    el.oppStrip.classList.toggle("active-turn", gameState.turn === oppKey && !gameState.is_game_over);
    el.boardFrame.classList.toggle("your-turn", isMyTurn);
    el.turnBar.classList.toggle("your-turn", isMyTurn);

    if (gameState.is_game_over) {
      el.turnBarText.textContent = "MATCH COMPLETE";
    } else if (isSpectator) {
      el.turnBarText.textContent = `SPECTATING · ${gameState.turn.toUpperCase()} TO MOVE`;
    } else if (gameState.is_check && isMyTurn) {
      el.turnBarText.textContent = "⚠ CHECK! Protect your King";
    } else {
      el.turnBarText.textContent = isMyTurn ? "⚡ YOUR TURN — Play a card or move" : "OPPONENT'S TURN";
    }

    const curMom = selfState.momentum || 0;
    const animateMom = prevSelfMomentum !== null && prevSelfMomentum !== curMom && !isSpectator;
    if (animateMom) spawnMomentumFloat(curMom - prevSelfMomentum);
    prevSelfMomentum = curMom;

    renderPips(el.selfPips, curMom, animateMom);
    el.momentumCount.textContent = String(curMom);
    renderPips(el.oppPips, oppState.momentum || 0, false);
    el.oppMomentumNum.textContent = String(oppState.momentum || 0);

    // Opponent trap slot (always hidden ID!)
    const oppArmed = Boolean(oppState.trap_view?.armed);
    el.oppTrapSlot.classList.toggle("armed", oppArmed);
    el.oppTrapLabel.textContent = oppArmed ? "TRAP ARMED!" : "Trap Empty";

    // Self trap slot
    const selfArmed = Boolean(selfState.active_trap || selfState.trap_view?.armed);
    el.selfTrapSlot.classList.toggle("armed", selfArmed);
    if (selfState.active_trap) {
      const def = CARD_CATALOG[selfState.active_trap.card_id];
      el.selfTrapLabel.textContent = `Trap: ${def ? def.name : selfState.active_trap.card_id}`;
    } else {
      el.selfTrapLabel.textContent = selfArmed ? "Trap Armed" : "Trap Empty";
    }

    // Status chips & floating banners
    if (selfState.forced_piece_type) {
      const name = PIECE_TYPE_NAMES[selfState.forced_piece_type] || "Piece";
      el.selfForcedBadge.textContent = `FORCED: ${name}`;
      el.selfForcedBadge.classList.remove("hidden");
      if (!isSpectator) {
        el.forcedBanner.textContent = `🎲 Loaded Dice! You must move a ${name} (if legal).`;
        el.forcedBanner.classList.remove("hidden");
      } else {
        el.forcedBanner.classList.add("hidden");
      }
    } else if (selfState.banned_move_uci) {
      el.selfForcedBadge.textContent = `BANNED: ${selfState.banned_move_uci}`;
      el.selfForcedBadge.classList.remove("hidden");
      if (!isSpectator) {
        el.forcedBanner.textContent = `⏳ Tax Collector! Play anything except ${selfState.banned_move_uci}.`;
        el.forcedBanner.classList.remove("hidden");
      } else {
        el.forcedBanner.classList.add("hidden");
      }
    } else {
      el.selfForcedBadge.classList.add("hidden");
      el.forcedBanner.classList.add("hidden");
    }

    el.oppForcedBadge.classList.toggle("hidden", !oppState.forced_piece_type);
    if (oppState.forced_piece_type) {
      el.oppForcedBadge.textContent = `FORCED: ${PIECE_TYPE_NAMES[oppState.forced_piece_type] || "Piece"}`;
    }

    el.oppShieldBadge.classList.toggle("hidden", !oppState.shielded_square);
    if (oppState.shielded_square) el.oppShieldBadge.textContent = `🛡 ${oppState.shielded_square}`;

    el.selfShieldBadge.classList.toggle("hidden", !selfState.shielded_square);
    if (selfState.shielded_square) el.selfShieldBadge.textContent = `🛡 ${selfState.shielded_square}`;

    const smokeActive =
      !isSpectator && Boolean(gameState?.smoke_active || selfState.smoke_hidden_last_move);
    el.boardFrame.classList.toggle("smoked", smokeActive);
    el.smokeBanner.classList.toggle("hidden", !smokeActive);
    if (smokeActive) {
      el.smokeBanner.textContent =
        "SMOKE BOMB ACTIVE — Opponent's last move is hidden (Play X-Ray or move cautiously)";
      if (xrayActive) {
        el.evalPanel.classList.add("hidden");
        xrayActive = false;
      }
    } else if (!isSpectator && gameState?.smoke_pending_color === myColorKey()) {
      el.smokeBanner.textContent = "Smoke armed — avoid checks to keep it hidden";
      el.smokeBanner.classList.remove("hidden");
    } else if (gameState?.smoke_active_for && !isSpectator) {
      el.turnBarText.textContent += " · 🌫 Smoke active on opponent";
    }
    el.targetingBanner.classList.toggle("hidden", !pendingCardTarget);
    if (pendingCardTarget === "bait") {
      el.targetingBanner.innerHTML = '🪤 Click a friendly non-King piece to set as Bait <span>(Esc to cancel)</span>';
    } else if (pendingCardTarget === "bodyguard") {
      el.targetingBanner.innerHTML = '🛡 Click a friendly non-King piece to shield <span>(Esc to cancel)</span>';
    }

    renderBoard();
    renderHand(isSpectator ? { hand: [], momentum: 0 } : selfState, isMyTurn);
  }

  // -------- Interactions --------
  function cancelTargeting() {
    pendingCardTarget = null;
    el.targetingBanner.classList.add("hidden");
    renderGameState();
  }

  function onSquareClick(sq) {
    if (!gameState || gameState.is_game_over) return;
    const myColor = myColorKey();
    if (!myColor) return;

    if (pendingCardTarget === "bodyguard" || pendingCardTarget === "bait") {
      sendWS({ type: "PLAY_CARD", card_id: pendingCardTarget, target_square: sq });
      selectedCardIndex = null;
      cancelTargeting();
      return;
    }

    if (gameState.turn !== myColor) {
      addLog("Not your turn.");
      return;
    }

    const piece = boardMap.get(sq);
    const mine = piece && (myColor === "white" ? isWhitePiece(piece) : !isWhitePiece(piece));

    if (!selectedSquare) {
      if (!mine) return;
      selectedSquare = sq;
      legalTargets = computePseudoLegalTargets(sq);
      if (gameState?.players?.[myColor]?.shielded_square === sq) {
        el.forcedBanner.textContent = "⚠ Moving this piece will break its shield";
        el.forcedBanner.classList.remove("hidden");
      }
      renderBoard();
      return;
    }

    if (sq === selectedSquare) {
      selectedSquare = null;
      legalTargets.clear();
      if (!gameState?.players?.[myColor]?.forced_piece_type && !gameState?.players?.[myColor]?.banned_move_uci) {
        el.forcedBanner.classList.add("hidden");
      }
      renderBoard();
      return;
    }

    if (mine) {
      selectedSquare = sq;
      legalTargets = computePseudoLegalTargets(sq);
      if (gameState?.players?.[myColor]?.shielded_square === sq) {
        el.forcedBanner.textContent = "⚠ Moving this piece will break its shield";
        el.forcedBanner.classList.remove("hidden");
      } else if (!gameState?.players?.[myColor]?.forced_piece_type && !gameState?.players?.[myColor]?.banned_move_uci) {
        el.forcedBanner.classList.add("hidden");
      }
      renderBoard();
      return;
    }

    submitMove(selectedSquare, sq);
    renderBoard();
  }

  function onPlayCard(cardId) {
    if (cardId === "bodyguard" || cardId === "bait") {
      pendingCardTarget = cardId;
      renderGameState();
      return;
    }
    if (cardId === "double_tap") {
      const secondMove = window.prompt("Enter your second pawn move UCI (e.g. e4e5):");
      if (!secondMove) return;
      sendWS({
        type: "PLAY_CARD",
        card_id: cardId,
        second_move_uci: secondMove.trim().toLowerCase(),
      });
      selectedCardIndex = null;
      return;
    }
    sendWS({ type: "PLAY_CARD", card_id: cardId });
    selectedCardIndex = null;
  }

  // -------- Draft Modal --------
  function openDraftModal(offer) {
    activeDraft = offer;
    draftChosen = null;
    draftDiscard = null;
    el.draftSubtitle.textContent =
      offer.reason === "major_capture"
        ? "Major capture bonus! Draft 1 Rule Breaker card."
        : "Max Momentum (5⚡) reached! Draft 1 Rule Breaker card.";

    el.draftOptions.innerHTML = "";
    for (const cardId of offer.options) {
      const def = CARD_CATALOG[cardId] || { name: cardId, family: "bluff", cost: 1, desc: "" };
      const card = document.createElement("article");
      card.className = "game-card draft-choice playable";
      card.dataset.family = def.family;
      card.innerHTML = `
        <div class="card-top">
          <span class="card-family">${def.family}</span>
          <span class="card-cost">${def.cost}⚡</span>
        </div>
        <div class="card-emblem">${CARD_EMBLEMS[cardId] || "✦"}</div>
        <div class="card-name">${def.name}</div>
        <p class="card-desc">${def.desc}</p>
      `;
      card.addEventListener("mouseenter", () => playSfx("card_hover"));
      card.addEventListener("click", () => {
        draftChosen = cardId;
        el.draftOptions.querySelectorAll(".draft-choice").forEach((c) => c.classList.remove("selected"));
        card.classList.add("selected");
        updateDraftConfirmState();
      });
      el.draftOptions.appendChild(card);
      applyCardTilt(card);
    }

    const selfKey = myColorKey();
    const myHand = selfKey && gameState?.players[selfKey]?.hand ? gameState.players[selfKey].hand : [];
    const needsDiscard = offer.requires_discard && myHand.length >= 3;
    el.discardSection.classList.toggle("hidden", !needsDiscard);
    el.discardOptions.innerHTML = "";
    if (needsDiscard) {
      for (const hCard of myHand) {
        const def = CARD_CATALOG[hCard];
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn discard-btn";
        btn.textContent = def ? def.name : hCard;
        btn.addEventListener("click", () => {
          draftDiscard = hCard;
          el.discardOptions.querySelectorAll(".discard-btn").forEach((b) => b.classList.remove("selected"));
          btn.classList.add("selected");
          updateDraftConfirmState();
        });
        el.discardOptions.appendChild(btn);
      }
    }

    updateDraftConfirmState();
    el.draftModal.classList.remove("hidden");
  }

  function updateDraftConfirmState() {
    if (!activeDraft) {
      el.draftConfirmBtn.disabled = true;
      return;
    }
    const needsDiscard = !el.discardSection.classList.contains("hidden");
    el.draftConfirmBtn.disabled = !draftChosen || (needsDiscard && !draftDiscard);
  }

  el.draftConfirmBtn.addEventListener("click", () => {
    if (!activeDraft || !draftChosen) return;
    const payload = {
      type: "PICK_DRAFT",
      offer_id: activeDraft.offer_id,
      chosen_card: draftChosen,
    };
    if (draftDiscard) payload.discard_card = draftDiscard;
    sendWS(payload);
    playSfx("card_play");
    fireConfetti("gold");
    activeDraft = null;
    el.draftModal.classList.add("hidden");
  });

  // -------- WebSocket Handling --------
  function buildWsUrl(roomId, roleVal) {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const roleParam = roleVal === "spectator" ? "spectator" : "player";
    const idParam = roleVal === "spectator" ? `spec-${playerId}` : playerId;
    const colorParam = roleVal === "white" || roleVal === "black" ? `&color=${roleVal}` : "";
    return `${proto}//${window.location.host}/ws/${encodeURIComponent(roomId)}?player_id=${encodeURIComponent(idParam)}&role=${roleParam}${colorParam}`;
  }

  function connect() {
    clearTimeout(reconnectTimer);
    if (ws) {
      manualClose = true;
      ws.close();
    }
    manualClose = false;

    const url = buildWsUrl(currentRoom, currentRole);
    setStatus(false, "Connecting…");
    ws = new WebSocket(url);

    ws.addEventListener("open", () => {
      reconnectAttempts = 0;
      el.lobbyModal.classList.add("hidden");
      el.headerRoomCode.textContent = currentRoom;
      setStatus(true, `LIVE`);
      addLog(`Joined ${currentRoom}`);
      if (currentRole !== "spectator") {
        sendWS({ type: "SET_PERSONA", persona: currentPersona });
        sendWS({ type: "SET_TONE", tone: currentTone });
        sendWS({ type: "TOGGLE_MUTE", muted });
      }
    });

    ws.addEventListener("message", (event) => {
      let msg;
      try { msg = JSON.parse(event.data); } catch { return; }
      handleServerMessage(msg);
    });

    ws.addEventListener("close", () => {
      setStatus(false, "Offline");
      if (!manualClose) {
        reconnectAttempts += 1;
        const delay = Math.min(8000, 1000 * 2 ** Math.min(reconnectAttempts, 3));
        addLog(`Reconnecting in ${Math.round(delay / 1000)}s…`);
        reconnectTimer = setTimeout(connect, delay);
      }
    });

    ws.addEventListener("error", () => setStatus(false, "Error"));
  }

  function handleServerMessage(msg) {
    const p = msg.payload || {};
    switch (msg.type) {
      case "game_state":
        gameState = p;
        if (!gameState.is_game_over) el.gameoverModal.classList.add("hidden");
        renderGameState();
        break;

      case "bait_triggered":
        playSfx("trap");
        fireConfetti("gold");
        if (p.owner === myColorKey()) spawnMomentumFloat(p.bonus || 2, "BAIT!");
        showCastBanner("bait", p.from_trap ? "BAIT TRAP SPRUNG" : "TOOK THE BAIT!", p.message);
        addCommentary("OFFICIAL REF", "BAIT!", p.message || "+2⚡ Momentum!", "hype", "BAIT +2⚡");
        addLog(`🪤 ${p.message || "Bait +2⚡"}`);
        break;

      case "card_result":
        playSfx("card_play");
        showCastBanner(p.card_id, `${(p.actor || "").toUpperCase()} PLAYED`, p.message);
        addLog(`${p.actor?.toUpperCase()}: ${p.message}`);
        if (
          p.card_id === "x_ray" &&
          p.actor === myColorKey() &&
          p.effect_data &&
          "revealed_eval" in p.effect_data
        ) {
          const ev = p.effect_data.revealed_eval;
          xrayActive = true;
          xrayTurnNumber = gameState?.turn_number ?? 0;
          el.evalPanel.classList.remove("hidden");
          if (typeof ev === "number") updateEvalBar(ev);
          else {
            el.evalValue.textContent = "—";
            el.evalTag.textContent = "PENDING";
            el.evalFill.style.height = "50%";
          }
          const evText = ev === null || ev === undefined ? "pending" : Number(ev).toFixed(2);
          const trapInfo = p.effect_data.revealed_trap
            ? `Trap: ${p.effect_data.revealed_trap.replace("_", " ").toUpperCase()}`
            : "No trap armed";
          addCommentary(currentPersona, "X-RAY", `Eval ${evText} · ${trapInfo}`, "hype", "X-RAY");
        }
        break;

      case "tax_applied":
        addCommentary("OFFICIAL REF", "TAXED", p.message || "Last move rewound!", "blunder", "TAX COLLECTOR");
        break;

      case "smoke_revealed":
        el.boardFrame.classList.add("smoke-clearing");
        setTimeout(() => {
          el.boardFrame.classList.remove("smoked", "smoke-clearing");
        }, 420);
        if (p.reason === "collision" || p.reason === "check" || p.reason === "x_ray") {
          showCastBanner(
            p.reason === "x_ray" ? "x_ray" : "smoke_bomb",
            "SMOKE CLEARED",
            p.message || "The fog has lifted!"
          );
          addCommentary("OFFICIAL REF", "SMOKE CLEARED", p.message || "The fog lifted!", "hype", "SMOKE");
        }
        addLog(`🌫 ${p.message || "Smoke cleared."}`);
        break;

      case "card_fizzled":
      case "trap_fizzled":
        showCastBanner(p.card_id || "tax_collector", msg.type === "trap_fizzled" ? "TRAP FIZZLED" : "CARD FIZZLED", p.message);
        addCommentary("OFFICIAL REF", "FIZZLED", p.message || "Card refunded.", "banter", "FIZZLED");
        addLog(`FIZZLED: ${p.message}`);
        break;

      case "trap_event": {
        playSfx("trap");
        fireConfetti("trap");
        el.oppTrapSlot.classList.add("flipping");
        setTimeout(() => el.oppTrapSlot.classList.remove("flipping"), 650);
        const trapName = CARD_CATALOG[p.card_id]?.name || "SURPRISE!";
        showFlash("TRAP FLIPPED", trapName.toUpperCase(), p.message, true);
        addCommentary("OFFICIAL REF", "TRAP FLIP", p.message || "Trap sprung!", "blunder", `TRAP: ${trapName.toUpperCase()}`);
        addLog(`TRAP: ${p.message}`);
        break;
      }

      case "blunder_flash":
        playSfx("blunder");
        if (p.fake) glitchEvalBar();
        showFlash(
          p.fake ? "FAKE ALERT" : "BLUNDER",
          p.fake ? "?? BLUNDER -9.4" : "EVAL COLLAPSE",
          p.fake ? "Gaslight Signal fired — don't trust the sirens!" : "Massive swing on the board.",
          false
        );
        addCommentary("gaslight_coach", p.fake ? "FAKE ALERT" : "BLUNDER", "Alarm bells ringing!", p.fake ? "fake" : "blunder", p.fake ? "GASLIGHT SIGNAL" : "BLUNDER");
        break;

      case "draft_offer":
        openDraftModal(p);
        addLog("Draft offer received!");
        break;

      case "commentary":
        if (p.type === "spectator_sfx") {
          playSfx(p.sfx);
          addCommentary("CROWD", "SFX", `Triggered ${p.sfx.replace("_", " ")}!`, "banter", p.sfx.toUpperCase());
        } else if (p.text) {
          const isBlunder = Boolean(p.blunder_flash || p.event_type === "blunder");
          const moodKey = isBlunder
            ? "blunder"
            : p.emotion === "self_roast"
              ? "self_roast"
              : p.emotion === "hype"
                ? "hype"
                : "banter";
          const moodLabel =
            p.event_type === "ref_self_roast"
              ? "SELF-ROAST"
              : isBlunder
                ? "BLUNDER"
                : moodKey.toUpperCase();
          const chip = p.event_type ? p.event_type.replace("_", " ").toUpperCase() : null;
          addCommentary(p.persona || currentPersona, moodLabel, p.text, moodKey, chip);
          if (p.audio_url && !muted) new Audio(p.audio_url).play().catch(() => {});
          else if (isBlunder) {
            playSfx("blunder");
            triggerShake(true);
          }
        }
        break;

      case "game_over": {
        const choke = p.biggest_choke || gameState?.biggest_choke;
        el.gameoverResult.textContent = `Result: ${p.result || "complete"}`;
        el.statChoke.textContent = choke ? `${choke.san} (-${Number(choke.eval_drop).toFixed(1)})` : "None";
        el.statTraps.textContent = String(p.traps_triggered ?? gameState?.traps_triggered ?? 0);
        el.statCard.textContent = p.most_chaotic_card || gameState?.most_chaotic_card || "None";
        el.posterLink.href = `/api/poster/${encodeURIComponent(currentRoom)}`;
        el.posterLink.setAttribute("download", `gilded-gambit-${currentRoom}.png`);
        el.gameoverModal.classList.remove("hidden");
        fireConfetti("victory");
        addCommentary("OFFICIAL REF", "FINAL", `Game Over! Result: ${p.result || "complete"}.`, "hype", "GG");
        addLog(`Game Over: ${p.result || "complete"}`);
        break;
      }

      case "error":
        showCastBanner("tax_collector", "REJECTED", p.message || "Action rejected.");
        addLog(`! ${p.message || "Action rejected."}`);
        break;

      default: break;
    }
  }

  // -------- Event Listeners --------
  el.roleGrid.querySelectorAll(".role-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentRole = btn.dataset.role;
      el.roleGrid.querySelectorAll(".role-card").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
    });
  });

  el.joinForm.addEventListener("submit", (e) => {
    e.preventDefault();
    ensureAudio();
    currentRoom = el.roomInput.value.trim() || "gambit-1";
    selectedSquare = null;
    dragFromSquare = null;
    legalTargets.clear();
    selectedCardIndex = null;
    pendingCardTarget = null;
    prevSelfMomentum = null;
    connect();
  });

  el.openLobbyBtn.addEventListener("click", () => el.lobbyModal.classList.remove("hidden"));

  el.copyLinkBtn.addEventListener("click", async () => {
    const shareUrl = `${window.location.origin}/?room=${encodeURIComponent(currentRoom)}`;
    try {
      await navigator.clipboard.writeText(shareUrl);
      el.copyLinkBtn.textContent = "COPIED!";
      setTimeout(() => { el.copyLinkBtn.textContent = "COPY LINK"; }, 1400);
    } catch {
      window.prompt("Copy room link:", shareUrl);
    }
  });

  el.headerRematchBtn.addEventListener("click", () => {
    sendWS({ type: "REMATCH" });
    el.gameoverModal.classList.add("hidden");
  });

  el.personaPills.querySelectorAll(".toggle-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentPersona = btn.dataset.persona;
      el.personaAvatar.textContent = PERSONA_AVATARS[currentPersona] || "🎙";
      el.personaPills.querySelectorAll(".toggle-pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      sendWS({ type: "SET_PERSONA", persona: currentPersona });
    });
  });

  el.tonePills.querySelectorAll(".toggle-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentTone = btn.dataset.tone;
      el.tonePills.querySelectorAll(".toggle-pill").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      sendWS({ type: "SET_TONE", tone: currentTone });
    });
  });

  el.muteBtn.addEventListener("click", () => {
    muted = !muted;
    el.muteBtn.setAttribute("aria-pressed", String(muted));
    el.muteBtn.textContent = muted ? "🔇 Muted" : "🔊 SFX + Voice";
    sendWS({ type: "TOGGLE_MUTE", muted });
  });

  document.querySelectorAll(".sfx-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      ensureAudio();
      const sfx = btn.dataset.sfx;
      playSfx(sfx);
      sendWS({ type: "SPECTATOR_SFX", sfx });
    });
  });

  el.rematchBtn.addEventListener("click", () => {
    sendWS({ type: "REMATCH" });
    el.gameoverModal.classList.add("hidden");
  });

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && pendingCardTarget) cancelTargeting();
  });

  // Pre-fill room code from ?room=... URL parameter if shared!
  const urlRoom = new URLSearchParams(window.location.search).get("room");
  if (urlRoom) {
    currentRoom = urlRoom.slice(0, 32);
    el.roomInput.value = currentRoom;
    el.headerRoomCode.textContent = currentRoom;
  }

  // Initial board render behind lobby modal + hydrate Lucide icons
  if (window.lucide) window.lucide.createIcons();
  boardMap = parseFen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
  computeMaterialAndCaptured();
  renderBoard();
})();
