(() => {
  "use strict";

  // -------- Card Catalog (exact match to app/cards.py) --------
  const CARD_CATALOG = {
    tax_collector: {
      name: "Tax Collector",
      family: "time",
      icon: "⏳",
      cost: 2,
      desc: "Undo opponent's last move; they must play a different legal move.",
    },
    double_tap: {
      name: "Double Tap",
      family: "time",
      icon: "⚡",
      cost: 3,
      desc: "Move the same pawn twice in one turn (no double capture).",
    },
    panic_button: {
      name: "Panic Button",
      family: "space",
      icon: "🌀",
      cost: 1,
      desc: "Swap 2 random unpinned friendly pawns safely.",
    },
    bodyguard: {
      name: "Bodyguard",
      family: "space",
      icon: "🛡",
      cost: 2,
      targeted: true,
      desc: "Give 1 friendly non-King piece a 1-turn capture shield.",
    },
    smoke_bomb: {
      name: "Smoke Bomb",
      family: "vision",
      icon: "🌫",
      cost: 2,
      desc: "Hide your last move from the opponent's UI for 1 turn.",
    },
    x_ray: {
      name: "X-Ray",
      family: "vision",
      icon: "👁",
      cost: 1,
      desc: "Reveal Stockfish's real eval of the opponent's last move.",
    },
    gaslight_signal: {
      name: "Gaslight Signal",
      family: "bluff",
      icon: "🚨",
      cost: 1,
      desc: "Trigger a fake red blunder flash & commentary on opponent.",
    },
    loaded_dice: {
      name: "Loaded Dice",
      family: "bluff",
      icon: "🎲",
      cost: 2,
      desc: "Force opponent to move a randomly chosen piece type if legal.",
    },
  };

  const PIECE_UNICODE = {
    K: "♔", Q: "♕", R: "♖", B: "♗", N: "♘", P: "♙",
    k: "♚", q: "♛", r: "♜", b: "♝", n: "♞", p: "♟",
  };

  const PIECE_TYPE_NAMES = {
    1: "Pawn", 2: "Knight", 3: "Bishop", 4: "Rook", 5: "Queen", 6: "King",
  };

  const PERSONA_LABELS = {
    esports_caster: "ESPORTS CASTER",
    gaslight_coach: "GASLIGHT COACH",
    disappointed_dad: "DISAPPOINTED DAD",
  };

  const FILES = ["a", "b", "c", "d", "e", "f", "g", "h"];

  // -------- State --------
  let ws = null;
  let manualClose = false;
  let reconnectTimer = null;
  let reconnectAttempts = 0;

  let currentRoom = "gambit-1";
  let currentRole = "white";
  let playerId = getOrCreatePlayerId();
  let muted = false;

  let gameState = null;
  let boardMap = new Map();
  let selectedSquare = null;
  let dragFromSquare = null;
  let legalTargets = new Set();

  let selectedCardIndex = null;
  let pendingCardTarget = null; // e.g. "bodyguard"
  let prevSelfMomentum = null;
  let swappedHighlight = new Set();
  let swappedTimer = null;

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
    joinForm: $("join-form"),
    roomInput: $("room-input"),
    roleSelect: $("role-select"),
    personaSelect: $("persona-select"),
    toneSelect: $("tone-select"),
    muteBtn: $("mute-btn"),
    statusPill: $("connection-status"),
    statusText: $("status-text"),
    turnBar: $("turn-bar"),
    turnBarText: $("turn-bar-text"),
    turnBarMeta: $("turn-bar-meta"),
    board: $("chessboard"),
    targetingBanner: $("targeting-banner"),
    smokeBanner: $("smoke-banner"),
    forcedBanner: $("forced-banner"),
    oppStrip: $("opp-strip"),
    oppLabel: $("opp-label"),
    oppTurnBadge: $("opp-turn-badge"),
    oppForcedBadge: $("opp-forced-badge"),
    oppMomentumNum: $("opp-momentum-num"),
    oppPips: $("opp-pips"),
    oppTrapSlot: $("opp-trap-slot"),
    oppTrapLabel: $("opp-trap-label"),
    selfHud: $("self-hud"),
    selfLabel: $("self-label"),
    selfTurnBadge: $("self-turn-badge"),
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
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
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
      case "move":
        playTone(430, 0.06, "triangle", 0.12, 230);
        break;
      case "capture":
        playTone(175, 0.14, "sawtooth", 0.17, 62);
        break;
      case "card_hover":
        playTone(680, 0.035, "sine", 0.04, 820);
        break;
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
      default:
        break;
    }
  }

  // -------- Juice Helpers --------
  function triggerShake(withRedVignette = false) {
    el.arena.classList.remove("shake");
    void el.arena.offsetWidth;
    el.arena.classList.add("shake");
    if (withRedVignette) {
      clearTimeout(vignetteTimer);
      el.vignette.classList.add("active");
      vignetteTimer = setTimeout(() => el.vignette.classList.remove("active"), 520);
    }
  }

  function showCastBanner(cardId, kicker = "CARD PLAYED", customDesc = null) {
    const def = CARD_CATALOG[cardId] || { icon: "✦", name: cardId, desc: "" };
    clearTimeout(castTimer);
    el.castIcon.textContent = def.icon;
    el.castKicker.textContent = kicker;
    el.castName.textContent = def.name;
    el.castDesc.textContent = customDesc || def.desc;
    el.castBanner.classList.remove("hidden");
    castTimer = setTimeout(() => el.castBanner.classList.add("hidden"), 2000);
  }

  function showFlash(badge, title, subtitle, isTrap = false) {
    clearTimeout(flashTimer);
    el.flashOverlay.classList.remove("hidden", "trap-flash");
    if (isTrap) el.flashOverlay.classList.add("trap-flash");
    el.flashBadge.textContent = badge;
    el.flashTitle.textContent = title;
    el.flashSubtitle.textContent = subtitle || "";
    triggerShake(!isTrap);
    flashTimer = setTimeout(() => el.flashOverlay.classList.add("hidden"), 1800);
  }

  function spawnMomentumFloat(delta) {
    if (!delta) return;
    const node = document.createElement("span");
    node.className = delta > 0 ? "momentum-float" : "momentum-float spend";
    node.textContent = `${delta > 0 ? "+" : ""}${delta}⚡`;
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
    while (el.eventLog.children.length > 30) {
      el.eventLog.lastChild.remove();
    }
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

    // Fast typewriter reveal for crisp sports-desk feel.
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

    while (el.commentaryFeed.children.length > 25) {
      el.commentaryFeed.lastChild.remove();
    }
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
    const rows = placement.split("/");
    rows.forEach((row, rIdx) => {
      let fileIdx = 0;
      const rank = 8 - rIdx;
      for (const ch of row) {
        if (ch >= "1" && ch <= "8") {
          fileIdx += Number(ch);
        } else {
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
      ]) {
        addIfValid(f0 + df, r0 + dr);
      }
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
      addLog(`⚠️ Move blocked: Tax Collector banned ${bannedUci}.`);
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
    const myColor = myColorKey() || (currentRole === "black" ? "black" : "white");
    const oppKey = myColor === "white" ? "black" : "white";
    const flip = myColor === "black";

    const lastUci = gameState?.last_move_uci || null;
    const lastFrom = lastUci ? lastUci.slice(0, 2) : null;
    const lastTo = lastUci ? lastUci.slice(2, 4) : null;
    const smokeFog =
      myColorKey() !== null && Boolean(gameState?.players?.[myColorKey()]?.smoke_hidden_last_move);

    const whiteShield = gameState?.players?.white?.shielded_square || null;
    const blackShield = gameState?.players?.black?.shielded_square || null;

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
        if (swappedHighlight.has(sq)) sqEl.classList.add("targetable");

        const piece = boardMap.get(sq);
        const mine =
          piece &&
          myColorKey() !== null &&
          (myColorKey() === "white" ? isWhitePiece(piece) : !isWhitePiece(piece));

        if (pendingCardTarget === "bodyguard" && mine && piece.toLowerCase() !== "k") {
          sqEl.classList.add("targetable");
        }

        if (legalTargets.has(sq)) {
          sqEl.classList.add("legal");
          if (piece) sqEl.classList.add("occupied");
        }

        if (piece) {
          const pEl = document.createElement("span");
          pEl.className = `piece ${isWhitePiece(piece) ? "white-piece" : "black-piece"}`;
          pEl.textContent = PIECE_UNICODE[piece] || piece;
          pEl.draggable = Boolean(mine && !pendingCardTarget && gameState?.turn === myColorKey());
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

        if (row === 7 || col === 7) {
          const coord = document.createElement("span");
          coord.className = "sq-coord";
          coord.textContent = row === 7 && col === 7 ? sq : row === 7 ? FILES[fileIdx] : String(rank);
          sqEl.appendChild(coord);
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
        ? "No cards in hand — draft arrives every 4th turn or on a Q/R capture."
        : "Spectating — use Crowd SFX to stir the chaos.";
      el.cardHand.appendChild(empty);
      return;
    }

    const momentum = selfState.momentum || 0;
    const trapArmed = Boolean(selfState.active_trap || selfState.trap_view?.armed);

    hand.forEach((cardId, handIdx) => {
      const def = CARD_CATALOG[cardId] || {
        name: cardId,
        family: "bluff",
        icon: "✦",
        cost: 1,
        desc: "Rule Breaker card.",
      };
      const affordable = momentum >= def.cost;
      const isSelected = selectedCardIndex === handIdx;

      const card = document.createElement("article");
      card.className = "game-card";
      card.dataset.family = def.family;
      if (isMyTurn && affordable) card.classList.add("playable");
      if (!affordable) card.classList.add("locked");
      if (isSelected) card.classList.add("selected");
      card.title = def.desc;

      card.addEventListener("mouseenter", () => playSfx("card_hover"));
      card.addEventListener("click", () => {
        selectedCardIndex = isSelected ? null : handIdx;
        renderHand(selfState, isMyTurn);
      });

      const top = document.createElement("div");
      top.className = "card-top";
      top.innerHTML = `<span class="card-family">${def.icon} ${def.family}</span><span class="card-cost">${def.cost}⚡</span>`;

      const name = document.createElement("div");
      name.className = "card-name";
      name.textContent = def.name;

      const desc = document.createElement("p");
      desc.className = "card-desc";
      desc.textContent = def.desc;

      card.append(top, name, desc);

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
        if (!affordable) {
          disableReason = `Need ${def.cost}⚡ Momentum`;
        } else if (cardId === "tax_collector") {
          if (!isMyTurn) {
            disableReason = "Wait for your turn";
          } else if ((gameState?.move_count || 0) === 0) {
            disableReason = "No previous move to undo";
          } else if (gameState?.last_move_card_altered) {
            disableReason = "Cannot tax a card-altered turn";
          }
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

        const trapBtn = document.createElement("button");
        trapBtn.type = "button";
        trapBtn.className = "btn";
        trapBtn.textContent = trapArmed ? "Trap Slot Full" : "Set as Trap (1⚡)";
        trapBtn.disabled = trapArmed || momentum < 1;
        trapBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          sendWS({ type: "SET_TRAP", card_id: cardId });
          playSfx("card_play");
          showCastBanner(cardId, "TRAP ARMED", "Hidden face-down for 1⚡ Momentum.");
          selectedCardIndex = null;
          addLog("Armed a face-down trap (-1⚡).");
        });

        bar.append(playBtn, trapBtn);
        card.appendChild(bar);
      }

      el.cardHand.appendChild(card);
    });
  }

  function renderGameState() {
    if (!gameState) return;
    boardMap = parseFen(gameState.fen);

    const isSpectator = myColorKey() === null;
    const selfKey = myColorKey() || "white";
    const oppKey = selfKey === "white" ? "black" : "white";
    const selfState = gameState.players[selfKey];
    const oppState = gameState.players[oppKey];
    const isMyTurn = !isSpectator && gameState.turn === selfKey && !gameState.is_game_over;

    el.turnCounter.textContent = `Move ${gameState.turn_number}`;
    el.turnBarMeta.textContent = `Turn ${gameState.turn_number}`;
    el.llmBudget.textContent = `AI ${gameState.llm_calls_used || 0}/10`;
    el.spectatorCount.textContent = `${gameState.spectator_count || 0} watching`;

    el.selfLabel.textContent = isSpectator ? "WHITE" : `You (${selfKey.toUpperCase()})`;
    el.oppLabel.textContent = `Opponent (${oppKey.toUpperCase()})`;

    el.selfTurnBadge.classList.toggle("hidden", !isMyTurn);
    el.oppTurnBadge.classList.toggle("hidden", gameState.turn !== oppKey);
    el.selfHud.classList.toggle("active-turn", isMyTurn);
    el.oppStrip.classList.toggle("active-turn", gameState.turn === oppKey && !gameState.is_game_over);

    el.turnBar.classList.toggle("your-turn", isMyTurn);
    if (gameState.is_game_over) {
      el.turnBarText.textContent = "MATCH COMPLETE";
    } else if (isSpectator) {
      el.turnBarText.textContent = `SPECTATING · ${gameState.turn.toUpperCase()} TO MOVE`;
    } else {
      el.turnBarText.textContent = isMyTurn ? "⚡ YOUR TURN — Move or play a card" : "OPPONENT'S TURN";
    }

    // Momentum diff animation
    const curMom = selfState.momentum || 0;
    const animateMom = prevSelfMomentum !== null && prevSelfMomentum !== curMom && !isSpectator;
    if (animateMom) {
      spawnMomentumFloat(curMom - prevSelfMomentum);
    }
    prevSelfMomentum = curMom;

    renderPips(el.selfPips, curMom, animateMom);
    el.momentumCount.textContent = `${curMom}/5`;
    renderPips(el.oppPips, oppState.momentum || 0, false);
    el.oppMomentumNum.textContent = String(oppState.momentum || 0);

    // Opponent trap slot (always hidden ID!)
    const oppArmed = Boolean(oppState.trap_view?.armed);
    el.oppTrapSlot.classList.toggle("armed", oppArmed);
    el.oppTrapLabel.textContent = oppArmed ? "TRAP ARMED!" : "No Trap";

    // Self trap slot
    const selfArmed = Boolean(selfState.active_trap || selfState.trap_view?.armed);
    el.selfTrapSlot.classList.toggle("armed", selfArmed);
    if (selfState.active_trap) {
      const def = CARD_CATALOG[selfState.active_trap.card_id];
      el.selfTrapLabel.textContent = `Trap: ${def ? def.name : selfState.active_trap.card_id}`;
    } else {
      el.selfTrapLabel.textContent = selfArmed ? "Trap Armed" : "Trap Empty";
    }

    // Badges & banners (loaded_dice + tax_collector)
    if (selfState.forced_piece_type) {
      const name = PIECE_TYPE_NAMES[selfState.forced_piece_type] || "Piece";
      el.selfForcedBadge.textContent = `Forced: ${name}`;
      el.selfForcedBadge.classList.remove("hidden");
      if (!isSpectator) {
        el.forcedBanner.textContent = `🎲 Loaded Dice! You must move a ${name} (if legal).`;
        el.forcedBanner.classList.remove("hidden");
      } else {
        el.forcedBanner.classList.add("hidden");
      }
    } else if (selfState.banned_move_uci) {
      el.selfForcedBadge.textContent = `No ${selfState.banned_move_uci}`;
      el.selfForcedBadge.classList.remove("hidden");
      if (!isSpectator) {
        el.forcedBanner.textContent = `⏳ Tax Collector! Pick a move other than ${selfState.banned_move_uci}.`;
        el.forcedBanner.classList.remove("hidden");
      } else {
        el.forcedBanner.classList.add("hidden");
      }
    } else {
      el.selfForcedBadge.classList.add("hidden");
      el.forcedBanner.classList.add("hidden");
    }

    if (oppState.forced_piece_type) {
      el.oppForcedBadge.textContent = `Forced: ${PIECE_TYPE_NAMES[oppState.forced_piece_type] || "Piece"}`;
      el.oppForcedBadge.classList.remove("hidden");
    } else {
      el.oppForcedBadge.classList.add("hidden");
    }

    if (selfState.shielded_square) {
      el.selfShieldBadge.textContent = `🛡 ${selfState.shielded_square}`;
      el.selfShieldBadge.classList.remove("hidden");
    } else {
      el.selfShieldBadge.classList.add("hidden");
    }

    const smokeActive = !isSpectator && Boolean(selfState.smoke_hidden_last_move);
    el.smokeBanner.classList.toggle("hidden", !smokeActive);
    el.targetingBanner.classList.toggle("hidden", !pendingCardTarget);

    renderBoard();
    renderHand(isSpectator ? { hand: [], momentum: 0 } : selfState, isMyTurn);
  }

  // -------- Interactions --------
  function cancelTargeting() {
    pendingCardTarget = null;
    el.targetingBanner.classList.add("hidden");
    el.cardModeHint.textContent = "Click a card to inspect, play, or arm as a trap.";
    renderGameState();
  }

  function onSquareClick(sq) {
    if (!gameState || gameState.is_game_over) return;
    const myColor = myColorKey();
    if (!myColor) return;

    if (pendingCardTarget === "bodyguard") {
      sendWS({
        type: "PLAY_CARD",
        card_id: "bodyguard",
        target_square: sq,
      });
      selectedCardIndex = null;
      cancelTargeting();
      return;
    }

    if (gameState.turn !== myColor) {
      addLog("It is not your turn.");
      return;
    }

    const piece = boardMap.get(sq);
    const mine = piece && (myColor === "white" ? isWhitePiece(piece) : !isWhitePiece(piece));

    if (!selectedSquare) {
      if (!mine) return;
      selectedSquare = sq;
      legalTargets = computePseudoLegalTargets(sq);
      renderBoard();
      return;
    }

    if (sq === selectedSquare) {
      selectedSquare = null;
      legalTargets.clear();
      renderBoard();
      return;
    }

    if (mine) {
      selectedSquare = sq;
      legalTargets = computePseudoLegalTargets(sq);
      renderBoard();
      return;
    }

    submitMove(selectedSquare, sq);
    renderBoard();
  }

  function onPlayCard(cardId) {
    const def = CARD_CATALOG[cardId];
    if (cardId === "bodyguard") {
      pendingCardTarget = "bodyguard";
      el.cardModeHint.textContent = "Targeting mode — click a friendly non-King piece (Esc to cancel).";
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
        : "Turn interval bonus! Draft 1 Rule Breaker card.";

    el.draftOptions.innerHTML = "";
    for (const cardId of offer.options) {
      const def = CARD_CATALOG[cardId] || { name: cardId, family: "bluff", icon: "✦", cost: 1, desc: "" };
      const card = document.createElement("article");
      card.className = "game-card draft-choice playable";
      card.dataset.family = def.family;
      card.innerHTML = `
        <div class="card-top">
          <span class="card-family">${def.icon} ${def.family}</span>
          <span class="card-cost">${def.cost}⚡</span>
        </div>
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
        btn.textContent = def ? `${def.icon} ${def.name}` : hCard;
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
      setStatus(true, `Live · ${currentRoom}`);
      addLog(`Connected to room "${currentRoom}".`);
      if (currentRole !== "spectator") {
        sendWS({ type: "SET_PERSONA", persona: el.personaSelect.value });
        sendWS({ type: "SET_TONE", tone: el.toneSelect.value });
        sendWS({ type: "TOGGLE_MUTE", muted });
      }
    });

    ws.addEventListener("message", (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }
      handleServerMessage(msg);
    });

    ws.addEventListener("close", () => {
      setStatus(false, "Disconnected");
      if (!manualClose) {
        reconnectAttempts += 1;
        const delay = Math.min(8000, 1000 * 2 ** Math.min(reconnectAttempts, 3));
        addLog(`Dropped. Reconnecting in ${Math.round(delay / 1000)}s…`);
        reconnectTimer = setTimeout(connect, delay);
      }
    });

    ws.addEventListener("error", () => setStatus(false, "Socket Error"));
  }

  function handleServerMessage(msg) {
    const p = msg.payload || {};
    switch (msg.type) {
      case "game_state":
        gameState = p;
        if (!gameState.is_game_over) el.gameoverModal.classList.add("hidden");
        renderGameState();
        break;

      case "card_result":
        playSfx("card_play");
        showCastBanner(p.card_id, `${(p.actor || "").toUpperCase()} PLAYED`, p.message);
        addLog(`${p.actor?.toUpperCase()}: ${p.message}`);
        if (p.card_id === "panic_button" && Array.isArray(p.effect_data?.swapped)) {
          clearTimeout(swappedTimer);
          swappedHighlight = new Set(p.effect_data.swapped);
          renderBoard();
          swappedTimer = setTimeout(() => {
            swappedHighlight.clear();
            renderBoard();
          }, 1600);
        }
        if (p.card_id === "x_ray" && p.effect_data?.revealed_eval !== undefined) {
          const ev =
            p.effect_data.revealed_eval === null
              ? "pending"
              : Number(p.effect_data.revealed_eval).toFixed(2);
          addCommentary(
            el.personaSelect.value,
            "X-RAY",
            `Stockfish eval: ${ev}`,
            "hype",
            "X-RAY"
          );
        }
        break;

      case "trap_event": {
        playSfx("trap");
        el.oppTrapSlot.classList.add("flipping");
        setTimeout(() => el.oppTrapSlot.classList.remove("flipping"), 650);
        const trapName = CARD_CATALOG[p.card_id]?.name || "SURPRISE!";
        showFlash("TRAP FLIPPED", trapName, p.message, true);
        addCommentary(
          "OFFICIAL REF",
          "TRAP FLIP",
          p.message || "A trap just sprang!",
          "blunder",
          `TRAP: ${trapName.toUpperCase()}`
        );
        addLog(`TRAP: ${p.message}`);
        break;
      }

      case "blunder_flash":
        playSfx("blunder");
        showFlash(
          p.fake ? "FAKE ALERT" : "BLUNDER",
          p.fake ? "BLUNDER DETECTED!!" : "EVAL COLLAPSE",
          p.fake ? "Was that a Gaslight Signal?" : "Huge swing on the board.",
          false
        );
        addCommentary(
          "gaslight_coach",
          p.fake ? "FAKE ALERT" : "BLUNDER",
          p.fake ? "False alarm — psychological warfare!" : "Alarm bells ringing!",
          p.fake ? "fake" : "blunder",
          p.fake ? "GASLIGHT SIGNAL" : "EVAL SWING"
        );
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
          const chip = p.event_type
            ? p.event_type.replace("_", " ").toUpperCase()
            : null;
          addCommentary(p.persona || "esports_caster", moodLabel, p.text, moodKey, chip);
          if (p.audio_url && !muted) {
            new Audio(p.audio_url).play().catch(() => {});
          } else if (isBlunder) {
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
        addCommentary("OFFICIAL REF", "FINAL", `Game Over! Result: ${p.result || "complete"}.`, "hype");
        addLog(`Game Over: ${p.result || "complete"}.`);
        break;
      }

      case "tax_applied":
        addCommentary(
          "OFFICIAL REF",
          "TAX APPLIED",
          p.message || "Last move rewound — play a different legal move!",
          "blunder",
          "TAX COLLECTOR"
        );
        break;

      case "card_fizzled":
      case "trap_fizzled":
        showCastBanner(
          p.card_id || "tax_collector",
          msg.type === "trap_fizzled" ? "TRAP FIZZLED" : "CARD FIZZLED",
          p.message || "No alternative legal move existed — ban cleared."
        );
        addCommentary(
          "OFFICIAL REF",
          "FIZZLED",
          p.message || "Ban fizzled — no alternative move exists.",
          "banter",
          "FIZZLED"
        );
        addLog(`FIZZLED: ${p.message}`);
        break;

      case "error":
        showCastBanner("tax_collector", "ACTION REJECTED", p.message || "Action rejected.");
        addLog(`⚠️ ${p.message || "Action rejected."}`);
        break;

      default:
        break;
    }
  }

  // -------- Event Listeners --------
  el.joinForm.addEventListener("submit", (e) => {
    e.preventDefault();
    ensureAudio();
    currentRoom = el.roomInput.value.trim() || "gambit-1";
    currentRole = el.roleSelect.value;
    selectedSquare = null;
    dragFromSquare = null;
    legalTargets.clear();
    selectedCardIndex = null;
    pendingCardTarget = null;
    prevSelfMomentum = null;
    connect();
  });

  el.personaSelect.addEventListener("change", () => {
    sendWS({ type: "SET_PERSONA", persona: el.personaSelect.value });
  });

  el.toneSelect.addEventListener("change", () => {
    sendWS({ type: "SET_TONE", tone: el.toneSelect.value });
  });

  el.muteBtn.addEventListener("click", () => {
    muted = !muted;
    el.muteBtn.setAttribute("aria-pressed", String(muted));
    el.muteBtn.textContent = muted ? "🔇 Off" : "🔊 On";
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
    addLog("Starting a fresh rematch!");
  });

  window.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && pendingCardTarget) {
      cancelTargeting();
    }
  });

  // Initial board render
  boardMap = parseFen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1");
  renderBoard();
})();
