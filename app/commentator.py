"""Deterministic commentary trigger gate, LRU cache, and Gemini fallback wrapper."""

from __future__ import annotations

import asyncio
import logging
import os
import random
import re
from collections import OrderedDict, deque
from typing import Any

from app.models import (
    CommentaryEmotion,
    CommentaryLine,
    EventType,
    GeminiCommentarySchema,
    MoveEvent,
    PersonaId,
    ToneMode,
)

logger = logging.getLogger(__name__)

PRIMARY_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODEL = "gemini-3.8-flash"
MAX_LLM_CALLS_PER_GAME = 10
BLUNDER_EVAL_DROP_THRESHOLD = 2.0
GOOD_TACTIC_EVAL_GAIN_THRESHOLD = 1.5
PERIODIC_COMMENTARY_INTERVAL = 4
DEFAULT_TIMEOUT_SECONDS = 4.5
DEFAULT_CACHE_SIZE = 256
RECENT_LINES_MAXLEN = 12

CacheKey = tuple[PersonaId, ToneMode, EventType, str]

PIECE_LABELS: dict[str, str] = {
    "p": "pawn",
    "n": "knight",
    "b": "bishop",
    "r": "rook",
    "q": "queen",
    "k": "king",
}

HIGH_PRIORITY_EVENTS: frozenset[EventType] = frozenset(
    {
        EventType.GAME_OVER,
        EventType.TRAP_FLIP,
        EventType.BAIT_TRIGGERED,
        EventType.CARD_COMBO,
        EventType.BRILLIANT_SACRIFICE,
        EventType.FORK,
        EventType.BLUNDER,
        EventType.COMEBACK,
        EventType.MAJOR_CAPTURE,
        EventType.GOOD_TACTIC,
        EventType.CHECK,
        EventType.CARD_PLAY,
        EventType.REF_SELF_ROAST,
    }
)

MAJOR_CAPTURE_SYMBOLS: frozenset[str] = frozenset({"q", "r", "Q", "R"})

PERSONA_PROMPTS: dict[PersonaId, str] = {
    PersonaId.GASLIGHT_COACH: (
        "You are GASLIGHT COACH: a smooth, smug, unhinged mentor. Playfully compliment "
        "terrible moves as '5D mind games' and pretend winning moves are 'dangerously risky'. "
        "Tease both players equally and occasionally blame the rulebook."
    ),
    PersonaId.DISAPPOINTED_DAD: (
        "You are DISAPPOINTED DAD: dry, exhausted suburban dad energy. Sigh about wasted pawns, "
        "drop deadpan 'we have Stockfish at home' lines, yet genuinely nod at clever tactics "
        "and comebacks. Roast yourself sometimes too."
    ),
    PersonaId.ESPORTS_CASTER: (
        "You are ESPORTS CASTER: over-the-top hype play-by-play ('OH! THE SACRIFICE!', "
        "'CHAT, CLIP THAT!'). Rapid-fire energy for card combos, trap flips, forks, and "
        "big eval swings, with light banter on blunders."
    ),
}

TONE_GUIDANCE: dict[ToneMode, str] = {
    ToneMode.HYPE_COACH: "Lean encouraging, electrifying, and sharp. Keep roasts affectionate.",
    ToneMode.BANTER: "Balance playful roasts with real hype for strong tactics and comebacks.",
    ToneMode.GASLIGHT_CHAOS: (
        "Lean chaotic and mischievous. Dramatize swings evenly without singling out one player."
    ),
}

_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.IGNORECASE)

# Gemini's response_schema rejects Pydantic's "additionalProperties" key (HTTP 400).
GEMINI_RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text": {"type": "string"},
        "emotion": {
            "type": "string",
            "enum": [e.value for e in CommentaryEmotion],
        },
        "sfx_hint": {"type": "string", "nullable": True},
    },
    "required": ["text", "emotion"],
}

# Rich templated fallback bank: (persona, bucket) -> list[(template, emotion, sfx_hint)]
# Supported template fields: {san}, {card}, {piece}, {actor}
FALLBACK_BANK: dict[tuple[PersonaId, str], list[tuple[str, CommentaryEmotion, str]]] = {
    # ===================== ESPORTS CASTER =====================
    (PersonaId.ESPORTS_CASTER, "blunder"): [
        (
            "CHAT, CLIP {san}! The eval bar just jumped off a cliff!",
            CommentaryEmotion.SHOCK,
            "record_scratch",
        ),
        (
            "NO WAY! {actor} played {san} and handed the steering wheel to chaos!",
            CommentaryEmotion.SHOCK,
            "vine_boom",
        ),
        (
            "{san}?! Somebody check the controller, the engine is screaming!",
            CommentaryEmotion.ROAST,
            "record_scratch",
        ),
        (
            "WHOA, {san} just dropped the bag straight onto the floor!",
            CommentaryEmotion.SHOCK,
            "boom",
        ),
        (
            "Hold everything — {san} is a bold donation to the highlight reel!",
            CommentaryEmotion.ROAST,
            "glitch",
        ),
        (
            "STOP THE PRESSES! {san} just turned a calm game into a fire drill!",
            CommentaryEmotion.SHOCK,
            "airhorn",
        ),
    ],
    (PersonaId.ESPORTS_CASTER, "major_capture"): [
        (
            "BOOM! That {piece} just got deleted on {san}!",
            CommentaryEmotion.SHOCK,
            "boom",
        ),
        (
            "OH! Heavy artillery down — {san} takes the {piece} clean off the map!",
            CommentaryEmotion.HYPE,
            "airhorn",
        ),
        (
            "STOP! STOP! {actor} just vaporized a whole {piece} with {san}!",
            CommentaryEmotion.HYPE,
            "boom",
        ),
        (
            "NO MERCY! {san} snipes the {piece} and sends it straight to the lobby!",
            CommentaryEmotion.HYPE,
            "airhorn",
        ),
        (
            "HUGE SWING! Losing that {piece} on {san} hurts in every timeline!",
            CommentaryEmotion.SHOCK,
            "vine_boom",
        ),
        (
            "CLEAN TAKEDOWN! {san} erases the {piece} like it owed rent!",
            CommentaryEmotion.HYPE,
            "ding",
        ),
    ],
    (PersonaId.ESPORTS_CASTER, "check"): [
        (
            "CHECK on {san}! The alarm sirens are blaring!",
            CommentaryEmotion.HYPE,
            "bell",
        ),
        ("{actor} hits {san} — RUN, KING, RUN!", CommentaryEmotion.HYPE, "riser"),
        ("BOOM, {san}! Straight at the royal chin!", CommentaryEmotion.HYPE, "bell"),
        (
            "CHECK! {san} puts the entire palace on overtime!",
            CommentaryEmotion.SHOCK,
            "bell",
        ),
        (
            "Zero chill from {actor} — {san} screams CHECK across the arena!",
            CommentaryEmotion.HYPE,
            "airhorn",
        ),
        (
            "Incoming! {san} forces emergency cardio on the King!",
            CommentaryEmotion.SMUG,
            "bell",
        ),
    ],
    (PersonaId.ESPORTS_CASTER, "good_tactic"): [
        (
            "OH! WHAT A READ! {san} just lit the arena on fire!",
            CommentaryEmotion.HYPE,
            "crowd_cheer",
        ),
        (
            "CHAT, CLIP {san}! Absolute Grandmaster electricity!",
            CommentaryEmotion.HYPE,
            "airhorn",
        ),
        (
            "SURGICAL! {san} just sliced that defense in half!",
            CommentaryEmotion.HYPE,
            "sparkle",
        ),
        (
            "PURE FILTH! {actor} locked in with {san} and spiked the eval!",
            CommentaryEmotion.HYPE,
            "crowd_cheer",
        ),
        (
            "OH MY GOODNESS, {san}! That calculation deserves a replay!",
            CommentaryEmotion.HYPE,
            "ding",
        ),
        (
            "INSANE VISION! {san} turns pressure into pure gold!",
            CommentaryEmotion.HYPE,
            "riser",
        ),
    ],
    (PersonaId.ESPORTS_CASTER, "card_play"): [
        (
            "{card} HITS THE FELT! Throw the textbook out the window!",
            CommentaryEmotion.HYPE,
            "card_slam",
        ),
        (
            "WHOA! {actor} slams {card} and flips the script live!",
            CommentaryEmotion.SMUG,
            "combo",
        ),
        (
            "{card} DEPLOYED! This is why classic chess couldn't keep up!",
            CommentaryEmotion.HYPE,
            "card_slam",
        ),
        (
            "OUTTA NOWHERE — {card} changes the whole lobby!",
            CommentaryEmotion.SHOCK,
            "airhorn",
        ),
        (
            "BIG BRAIN PLAY! {actor} fires {card} right on cue!",
            CommentaryEmotion.HYPE,
            "sparkle",
        ),
        (
            "RULE BREAKER ALERT! {card} just rewrote the meta mid-match!",
            CommentaryEmotion.SMUG,
            "combo",
        ),
    ],
    (PersonaId.ESPORTS_CASTER, "trap_flip"): [
        (
            "IT'S A TRAP! {card} just blew up in {actor}'s face!",
            CommentaryEmotion.SHOCK,
            "trap_snap",
        ),
        (
            "BAITED! {card} flips face-up and the crowd erupts!",
            CommentaryEmotion.HYPE,
            "airhorn",
        ),
        (
            "OH NO! Walked straight into {card} — absolute ambush!",
            CommentaryEmotion.SHOCK,
            "trap_snap",
        ),
        (
            "GOTCHA! {card} springs off the table like a jump-scare!",
            CommentaryEmotion.HYPE,
            "vine_boom",
        ),
        (
            "TRAP CARD REVEALED: {card}! Nobody is safe past the center!",
            CommentaryEmotion.SHOCK,
            "trap_snap",
        ),
        (
            "CLIP IT! {card} just turned greed into instant regret!",
            CommentaryEmotion.HYPE,
            "crowd_cheer",
        ),
    ],
    (PersonaId.ESPORTS_CASTER, "fake_alert"): [
        (
            "FAKE ALARM!! Gaslight Signal just rattled the whole booth!",
            CommentaryEmotion.SMUG,
            "vine_boom",
        ),
        (
            "WHOA — wait, was that a blunder or pure psychological warfare?!",
            CommentaryEmotion.SMUG,
            "record_scratch",
        ),
        (
            "RED LIGHTS FLASHING! Somebody's heart rate just doubled for free!",
            CommentaryEmotion.SHOCK,
            "glitch",
        ),
        (
            "MIND GAMES! Fake blunder alert — check your pulse, not the eval!",
            CommentaryEmotion.SMUG,
            "vine_boom",
        ),
        (
            "PHANTOM BLUNDER! The crowd fell for it and I almost did too!",
            CommentaryEmotion.SELF_ROAST,
            "record_scratch",
        ),
        (
            "GASLIGHT DEPLOYED! That alarm is faker than my chess rating!",
            CommentaryEmotion.SMUG,
            "airhorn",
        ),
    ],
    (PersonaId.ESPORTS_CASTER, "bait_triggered"): [
        (
            "HOOK, LINE, AND SINKER! They bit on the bait for +2 Momentum!",
            CommentaryEmotion.HYPE,
            "airhorn",
        ),
        (
            "OH! TOOK THE BAIT! That capture just funded a whole comeback!",
            CommentaryEmotion.HYPE,
            "ding",
        ),
        (
            "BAITED CLEAN! Free +2 Momentum straight to the bank!",
            CommentaryEmotion.SMUG,
            "sparkle",
        ),
        (
            "GREEDY, GREEDY! Walking into {san} just paid the bait bounty!",
            CommentaryEmotion.ROAST,
            "vine_boom",
        ),
        (
            "WHAT A SETUP! {san} captured the decoy and triggered the payday!",
            CommentaryEmotion.HYPE,
            "crowd_cheer",
        ),
        (
            "TRAP CASHED IN! That bait just turned a loss into rocket fuel!",
            CommentaryEmotion.HYPE,
            "combo",
        ),
    ],
    (PersonaId.ESPORTS_CASTER, "self_roast"): [
        (
            "I'd calculate that line, but my two brain cells are on cooldown.",
            CommentaryEmotion.SELF_ROAST,
            "glitch",
        ),
        (
            "Honestly, I lost the plot three moves ago and I'm just yelling loud.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
        (
            "Stockfish is sweating and I'm just here reading shiny letters.",
            CommentaryEmotion.SELF_ROAST,
            "glitch",
        ),
        (
            "Don't ask me if {san} is legal, I failed geometry.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
        (
            "My commentary Elo is somehow lower than the pawn count.",
            CommentaryEmotion.SELF_ROAST,
            "cricket",
        ),
        (
            "I predicted the exact opposite of {san} and I have zero shame.",
            CommentaryEmotion.SELF_ROAST,
            "glitch",
        ),
    ],
    # ===================== DISAPPOINTED DAD =====================
    (PersonaId.DISAPPOINTED_DAD, "blunder"): [
        (
            "I'm not mad about {san}, just staring quietly into the driveway.",
            CommentaryEmotion.ROAST,
            "sigh",
        ),
        (
            "We have Stockfish at home, yet here we are playing {san}.",
            CommentaryEmotion.ROAST,
            "sigh",
        ),
        (
            "Sigh. {san}? I raised you better than hanging pieces like laundry.",
            CommentaryEmotion.ROAST,
            "cricket",
        ),
        (
            "{san} is why I double-check the thermostat before bed.",
            CommentaryEmotion.ROAST,
            "sigh",
        ),
        (
            "Did {san} come with a return receipt? Asking for the board.",
            CommentaryEmotion.ROAST,
            "thud",
        ),
        (
            "Look, {actor}, {san} builds character. Mostly through suffering.",
            CommentaryEmotion.ROAST,
            "sigh",
        ),
    ],
    (PersonaId.DISAPPOINTED_DAD, "major_capture"): [
        (
            "There goes a {piece} on {san}. Hope it was insured.",
            CommentaryEmotion.ROAST,
            "thud",
        ),
        (
            "Welp, {san} just cleaned out the {piece} like leftover pizza.",
            CommentaryEmotion.SMUG,
            "thud",
        ),
        (
            "A whole {piece} gone on {san}. Money doesn't grow on files.",
            CommentaryEmotion.ROAST,
            "sigh",
        ),
        (
            "{san} takes the {piece}. Nobody guards their stuff anymore.",
            CommentaryEmotion.SMUG,
            "boom",
        ),
        (
            "Rest in peace, {piece}. Lost to {san} before dinner.",
            CommentaryEmotion.ROAST,
            "cricket",
        ),
        (
            "Nice grab on {san}, {actor}. Just remember to put the {piece} away.",
            CommentaryEmotion.CALM,
            "nod",
        ),
    ],
    (PersonaId.DISAPPOINTED_DAD, "check"): [
        (
            "{san} is check. Your King has chores to finish first.",
            CommentaryEmotion.SMUG,
            "bell",
        ),
        (
            "Look sharp — {san} just knocked loudly on the front door.",
            CommentaryEmotion.CALM,
            "bell",
        ),
        (
            "Check on {san}. Put on shoes, the King's gotta move.",
            CommentaryEmotion.SMUG,
            "bell",
        ),
        ("Well, {san} woke the whole neighborhood up.", CommentaryEmotion.CALM, "sigh"),
        (
            "{actor} hits {san} — no lounging on the back rank tonight.",
            CommentaryEmotion.SMUG,
            "bell",
        ),
        (
            "Check via {san}. Don't say I didn't warn you.",
            CommentaryEmotion.CALM,
            "nod",
        ),
    ],
    (PersonaId.DISAPPOINTED_DAD, "good_tactic"): [
        (
            "Huh. {san}? Well look at you actually thinking ahead.",
            CommentaryEmotion.HYPE,
            "nod",
        ),
        (
            "Okay, {san} was genuinely sharp. Don't let it go to your head.",
            CommentaryEmotion.HYPE,
            "applause",
        ),
        (
            "Finally, a move like {san} that doesn't make me rub my temples.",
            CommentaryEmotion.HYPE,
            "warm_chord",
        ),
        (
            "Nice work on {san}. I'll even let you hold the remote.",
            CommentaryEmotion.HYPE,
            "nod",
        ),
        (
            "That {san} idea? That's how we did it before apps.",
            CommentaryEmotion.SMUG,
            "sparkle",
        ),
        (
            "Credit where it's due, {actor} — {san} actually cooked.",
            CommentaryEmotion.HYPE,
            "applause",
        ),
    ],
    (PersonaId.DISAPPOINTED_DAD, "card_play"): [
        (
            "Back in my day we just moved pawns, not {card}.",
            CommentaryEmotion.CALM,
            "card_flip",
        ),
        (
            "{card}? Sure, why read a book when you can break rules.",
            CommentaryEmotion.SMUG,
            "card_slam",
        ),
        (
            "Okay, {actor}, {card} was annoyingly clever. Carry on.",
            CommentaryEmotion.SMUG,
            "nod",
        ),
        (
            "Someone tell the HOA that {card} just hit the board.",
            CommentaryEmotion.SMUG,
            "chuckle",
        ),
        (
            "Fine, {card} actually worked. I'm taking notes quietly.",
            CommentaryEmotion.HYPE,
            "card_flip",
        ),
        (
            "Another gadget on the table — {card} joins the chaos.",
            CommentaryEmotion.CALM,
            "sigh",
        ),
    ],
    (PersonaId.DISAPPOINTED_DAD, "trap_flip"): [
        (
            "Nobody reads the fine print anymore, huh? {card} sprung.",
            CommentaryEmotion.SMUG,
            "trap_snap",
        ),
        (
            "Stepped right on {card}. That's what you get for rushing.",
            CommentaryEmotion.ROAST,
            "trap_snap",
        ),
        (
            "See that glowing slot? That was {card}. Classic mistake.",
            CommentaryEmotion.SMUG,
            "sigh",
        ),
        (
            "Welp, {card} just grounded your whole plan.",
            CommentaryEmotion.ROAST,
            "trap_snap",
        ),
        (
            "Told you to look both ways — {card} caught you mid-stride.",
            CommentaryEmotion.SMUG,
            "bell",
        ),
        (
            "{card} flipped. I'd laugh, but I'm too tired.",
            CommentaryEmotion.SMUG,
            "chuckle",
        ),
    ],
    (PersonaId.DISAPPOINTED_DAD, "fake_alert"): [
        (
            "Relax, it's just a fake alarm. Nobody actually broke the board.",
            CommentaryEmotion.CALM,
            "chuckle",
        ),
        (
            "Oh good, a prank flash. My blood pressure loves this game.",
            CommentaryEmotion.ROAST,
            "sigh",
        ),
        (
            "False alarm, folks. Somebody pressed the shiny red button again.",
            CommentaryEmotion.SMUG,
            "record_scratch",
        ),
        ("I've seen better bluffs at a yard sale.", CommentaryEmotion.ROAST, "cricket"),
        (
            "Fake blunder light — almost spilled my lukewarm coffee.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
        (
            "Who wired the sirens to a bluff card? Honestly.",
            CommentaryEmotion.SMUG,
            "sigh",
        ),
    ],
    (PersonaId.DISAPPOINTED_DAD, "bait_triggered"): [
        (
            "You touched the shiny piece, didn't you? That's +2 Momentum to them.",
            CommentaryEmotion.SMUG,
            "sigh",
        ),
        (
            "Look, I left that bait out as a test. Nobody passed.",
            CommentaryEmotion.ROAST,
            "chuckle",
        ),
        (
            "Free candy on {san}, and now you're paying +2 Momentum for it.",
            CommentaryEmotion.SMUG,
            "thud",
        ),
        (
            "Well, somebody bit right into the decoy. Classic.",
            CommentaryEmotion.ROAST,
            "cricket",
        ),
        (
            "Nice payout on the bait — finally a smart investment.",
            CommentaryEmotion.HYPE,
            "nod",
        ),
        (
            "Never take a freebie on {san} without checking the price tag.",
            CommentaryEmotion.SMUG,
            "sigh",
        ),
    ],
    (PersonaId.DISAPPOINTED_DAD, "self_roast"): [
        (
            "I lost track of the eval after move two, don't look at me.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
        (
            "I'm just a voice in a browser pretending to know endgames.",
            CommentaryEmotion.SELF_ROAST,
            "sigh",
        ),
        (
            "Honestly, I'd have played worse than {san} and blamed the mouse.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
        (
            "My chess advice comes straight from a 2009 microwave manual.",
            CommentaryEmotion.SELF_ROAST,
            "cricket",
        ),
        (
            "Good thing python-chess counts legality because I sure don't.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
        (
            "I'm calling it a draw on my own credibility.",
            CommentaryEmotion.SELF_ROAST,
            "sigh",
        ),
    ],
    # ===================== GASLIGHT COACH =====================
    (PersonaId.GASLIGHT_COACH, "blunder"): [
        (
            "{san} is pure 5D genius — wait until they panic in twelve moves.",
            CommentaryEmotion.SMUG,
            "vine_boom",
        ),
        (
            "Brilliant 'psychological sacrifice' on {san}. Surely completely intentional.",
            CommentaryEmotion.ROAST,
            "record_scratch",
        ),
        (
            "Love {san}. Why win normally when chaos feels so artistic?",
            CommentaryEmotion.SMUG,
            "sparkle",
        ),
        (
            "Stockfish hates {san}, which means it's clearly afraid of greatness.",
            CommentaryEmotion.ROAST,
            "glitch",
        ),
        (
            "Yes, {actor}, {san} confuses the opponent AND the engine simultaneously.",
            CommentaryEmotion.SMUG,
            "chuckle",
        ),
        (
            "Audacious move {san}! Textbooks are just propaganda anyway.",
            CommentaryEmotion.ROAST,
            "vine_boom",
        ),
    ],
    (PersonaId.GASLIGHT_COACH, "major_capture"): [
        (
            "That {piece} on {san} didn't die — it entered tactical retirement.",
            CommentaryEmotion.SMUG,
            "boom",
        ),
        (
            "Bold to take a {piece} with {san}. Seems dangerously confident.",
            CommentaryEmotion.SMUG,
            "chuckle",
        ),
        (
            "A {piece} disappears via {san}. Honestly, material is a social construct.",
            CommentaryEmotion.SMUG,
            "sparkle",
        ),
        (
            "Taking the {piece} on {san}? Risky, risky — I respect the hubris.",
            CommentaryEmotion.HYPE,
            "boom",
        ),
        (
            "Clearly {actor} traded a peaceful game for {san} and drama.",
            CommentaryEmotion.SMUG,
            "ding",
        ),
        (
            "Another {piece} vanishes on {san}. Definitely part of the secret script.",
            CommentaryEmotion.SMUG,
            "vine_boom",
        ),
    ],
    (PersonaId.GASLIGHT_COACH, "check"): [
        (
            "{san} screams check — honestly, maybe too aggressive, who's counting?",
            CommentaryEmotion.SMUG,
            "bell",
        ),
        (
            "A cheeky check on {san}. The King actually likes the exercise.",
            CommentaryEmotion.SMUG,
            "bell",
        ),
        (
            "Check via {san}! Don't worry, the engine isn't sweating at all.",
            CommentaryEmotion.SMUG,
            "sparkle",
        ),
        (
            "Ooh, {san}. Bold of {actor} to wake up the monarch.",
            CommentaryEmotion.HYPE,
            "bell",
        ),
        (
            "Check on {san} — totally the line I telepathically whispered.",
            CommentaryEmotion.SMUG,
            "ding",
        ),
        (
            "Drama on {san}! The palace loves an unannounced visitor.",
            CommentaryEmotion.SMUG,
            "bell",
        ),
    ],
    (PersonaId.GASLIGHT_COACH, "good_tactic"): [
        (
            "{san} looks winning, which feels suspiciously risky if you ask me.",
            CommentaryEmotion.SMUG,
            "sparkle",
        ),
        (
            "Flawless {san}! Exactly the move I was definitely about to suggest.",
            CommentaryEmotion.HYPE,
            "sparkle",
        ),
        (
            "Whoa, {san} actually works — wait, don't get comfortable yet.",
            CommentaryEmotion.SMUG,
            "riser",
        ),
        (
            "A tactic so clean on {san} I'm taking 90% of the coaching credit.",
            CommentaryEmotion.HYPE,
            "applause",
        ),
        (
            "Very sharp, {san}. Too sharp. Are you secretly cheating with vibes?",
            CommentaryEmotion.SMUG,
            "ding",
        ),
        (
            "{san} spikes the bar! Obviously my silent aura is paying off.",
            CommentaryEmotion.HYPE,
            "sparkle",
        ),
    ],
    (PersonaId.GASLIGHT_COACH, "card_play"): [
        (
            "Genius {card}! The original chess rules were wildly outdated anyway.",
            CommentaryEmotion.SMUG,
            "card_slam",
        ),
        (
            "{actor} slams {card} — totally legal in my alternate rulebook.",
            CommentaryEmotion.SMUG,
            "combo",
        ),
        (
            "{card} hits the board! Fair play is overrated when vibes win.",
            CommentaryEmotion.HYPE,
            "card_slam",
        ),
        (
            "Spicy {card}. Slightly reckless, wildly entertaining, 10/10 theater.",
            CommentaryEmotion.SMUG,
            "sparkle",
        ),
        (
            "Love the audacity of {card}. Both players signed the chaos waiver.",
            CommentaryEmotion.HYPE,
            "combo",
        ),
        (
            "{card} deployed! Remind me to blame the referee later.",
            CommentaryEmotion.SMUG,
            "card_slam",
        ),
    ],
    (PersonaId.GASLIGHT_COACH, "trap_flip"): [
        (
            "Surprise! {card} was clearly visible if you squinted mentally.",
            CommentaryEmotion.SMUG,
            "trap_snap",
        ),
        (
            "{card} flips! You totally walked in just to keep the plot spicy.",
            CommentaryEmotion.ROAST,
            "trap_snap",
        ),
        (
            "Classic {card} ambush. Honestly, great teamwork springing it.",
            CommentaryEmotion.SMUG,
            "vine_boom",
        ),
        (
            "Aha, {card}! The glowing box wasn't just decorative mood lighting.",
            CommentaryEmotion.ROAST,
            "trap_snap",
        ),
        (
            "Look at {card} stealing the spotlight — textbook chaos coaching.",
            CommentaryEmotion.HYPE,
            "trap_snap",
        ),
        (
            "BOOM, {card}! If it makes you feel better, I didn't see it either.",
            CommentaryEmotion.SELF_ROAST,
            "trap_snap",
        ),
    ],
    (PersonaId.GASLIGHT_COACH, "fake_alert"): [
        (
            "Oh no, a 'blunder'! Definitely don't question the flashing red lights.",
            CommentaryEmotion.SMUG,
            "vine_boom",
        ),
        (
            "What a tragic mistake that maybe never even happened. Stay tuned.",
            CommentaryEmotion.SMUG,
            "record_scratch",
        ),
        (
            "Gaslight complete — even the engine is second-guessing itself.",
            CommentaryEmotion.SMUG,
            "glitch",
        ),
        (
            "Red lights mean drama, not truth. Trust nobody, especially me.",
            CommentaryEmotion.SMUG,
            "vine_boom",
        ),
        (
            "Panic now, verify later! Peak psychological coaching.",
            CommentaryEmotion.ROAST,
            "record_scratch",
        ),
        (
            "I swear I saw -9.0 for a millisecond. Maybe. Don't check.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
    ],
    (PersonaId.GASLIGHT_COACH, "bait_triggered"): [
        (
            "Genius bait! They captured it purely for the cinematic payout.",
            CommentaryEmotion.SMUG,
            "sparkle",
        ),
        (
            "Oh no, you captured the decoy — +2 Momentum to the mastermind!",
            CommentaryEmotion.HYPE,
            "vine_boom",
        ),
        (
            "Totally calculated generosity. Thank you for funding their next card!",
            CommentaryEmotion.ROAST,
            "chuckle",
        ),
        (
            "Wait, was that a sacrifice or a paid trap? Yes.",
            CommentaryEmotion.SMUG,
            "ding",
        ),
        (
            "Peak psychological warfare — {san} just paid the bait tax.",
            CommentaryEmotion.HYPE,
            "sparkle",
        ),
        (
            "Never trust a hanging piece in Gilded Gambit, darling.",
            CommentaryEmotion.SMUG,
            "record_scratch",
        ),
    ],
    (PersonaId.GASLIGHT_COACH, "self_roast"): [
        (
            "As the official coach, I have zero clue why {san} works either.",
            CommentaryEmotion.SELF_ROAST,
            "glitch",
        ),
        (
            "I bluffed my way into this booth and nobody checked my rating.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
        (
            "Please ignore my previous prediction; the universe patched it.",
            CommentaryEmotion.SELF_ROAST,
            "glitch",
        ),
        (
            "My favorite opening is pretending I knew {san} was coming.",
            CommentaryEmotion.SELF_ROAST,
            "cricket",
        ),
        (
            "Good thing python-chess validates moves because I'm just improvising.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
        (
            "If you think that move was wild, you should see my own games.",
            CommentaryEmotion.SELF_ROAST,
            "chuckle",
        ),
    ],
}

GENERIC_FALLBACK: tuple[str, CommentaryEmotion, str] = (
    "Whoa, {san} just shifted the whole board!",
    CommentaryEmotion.HYPE,
    "pop",
)


def _strip_code_fences(raw_text: str) -> str:
    """Strip accidental markdown ```json fences from model output."""
    cleaned = _FENCE_RE.sub("", raw_text.strip())
    return cleaned.strip()


def _bucket_for_event(event_type: EventType, *, fake_blunder: bool) -> str:
    if fake_blunder:
        return "fake_alert"
    if event_type == EventType.BLUNDER:
        return "blunder"
    if event_type == EventType.MAJOR_CAPTURE:
        return "major_capture"
    if event_type == EventType.CHECK:
        return "check"
    if event_type in (
        EventType.GOOD_TACTIC,
        EventType.BRILLIANT_SACRIFICE,
        EventType.FORK,
        EventType.COMEBACK,
    ):
        return "good_tactic"
    if event_type in (EventType.CARD_PLAY, EventType.CARD_COMBO):
        return "card_play"
    if event_type == EventType.TRAP_FLIP:
        return "trap_flip"
    if event_type == EventType.BAIT_TRIGGERED:
        return "bait_triggered"
    if event_type == EventType.REF_SELF_ROAST:
        return "self_roast"
    return "good_tactic"


def _format_card_label(event: MoveEvent | None) -> str:
    if event is None:
        return "Rule Breaker"
    if event.trap_flipped is not None:
        return event.trap_flipped.value.replace("_", " ").title()
    if event.card_played is not None:
        return event.card_played.value.replace("_", " ").title()
    return "Rule Breaker"


def _format_piece_label(event: MoveEvent | None) -> str:
    if event is None or not event.captured_piece:
        return "piece"
    return PIECE_LABELS.get(event.captured_piece.lower(), "piece")


def classify_event_type(event: MoveEvent) -> EventType:
    """Deterministically classify a MoveEvent into a balanced commentary EventType."""
    if event.is_game_over or event.is_checkmate:
        return EventType.GAME_OVER
    if event.trap_flipped is not None:
        return EventType.TRAP_FLIP
    if event.is_combo:
        return EventType.CARD_COMBO
    if event.event_type in (
        EventType.BRILLIANT_SACRIFICE,
        EventType.FORK,
        EventType.REF_SELF_ROAST,
        EventType.BAIT_TRIGGERED,
    ):
        return event.event_type
    if event.eval_drop >= BLUNDER_EVAL_DROP_THRESHOLD:
        return EventType.BLUNDER
    if (
        event.eval_before is not None
        and event.eval_after is not None
        and event.eval_before <= -2.0
        and event.eval_gain >= GOOD_TACTIC_EVAL_GAIN_THRESHOLD
    ):
        return EventType.COMEBACK
    if event.eval_gain >= GOOD_TACTIC_EVAL_GAIN_THRESHOLD:
        return EventType.GOOD_TACTIC
    if event.captured_piece in MAJOR_CAPTURE_SYMBOLS:
        return EventType.MAJOR_CAPTURE
    if event.is_check:
        return EventType.CHECK
    if event.card_played is not None:
        return EventType.CARD_PLAY
    return EventType.NORMAL_MOVE


def should_trigger_commentary(
    event: MoveEvent,
    *,
    event_type: EventType,
    llm_calls_used: int,
    max_llm_calls: int = MAX_LLM_CALLS_PER_GAME,
) -> tuple[bool, bool]:
    """Return (should_emit_commentary, allow_llm_call)."""
    is_periodic = event.turn_number % PERIODIC_COMMENTARY_INTERVAL == 0
    is_key_event = event_type in HIGH_PRIORITY_EVENTS
    if not (is_key_event or is_periodic):
        return False, False

    allow_llm = llm_calls_used < max_llm_calls
    return True, allow_llm


def pick_fallback_line(
    persona: PersonaId,
    tone: ToneMode,
    event_type: EventType,
    *,
    event: MoveEvent | None = None,
    blunder_flash: bool = False,
    recent_lines: deque[str] | None = None,
    rng: random.Random | None = None,
) -> CommentaryLine:
    """Return a non-repeating, templated CommentaryLine from the local bank."""
    chooser = rng if rng is not None else random.Random()
    bucket = _bucket_for_event(event_type, fake_blunder=blunder_flash)
    candidates = FALLBACK_BANK.get((persona, bucket)) or FALLBACK_BANK.get(
        (PersonaId.ESPORTS_CASTER, bucket)
    )
    if not candidates:
        candidates = [GENERIC_FALLBACK]

    fmt_vars = {
        "san": event.san if event is not None else "that move",
        "card": _format_card_label(event),
        "piece": _format_piece_label(event),
        "actor": event.actor.value.title() if event is not None else "Player",
    }

    rendered_pool = [
        (tpl.format(**fmt_vars), emotion, sfx_hint)
        for tpl, emotion, sfx_hint in candidates
    ]

    recent_set = set(recent_lines) if recent_lines is not None else set()
    fresh = [item for item in rendered_pool if item[0] not in recent_set]
    text, emotion, sfx_hint = chooser.choice(fresh or rendered_pool)

    return CommentaryLine(
        text=text,
        persona=persona,
        tone=tone,
        event_type=event_type,
        emotion=emotion,
        source="fallback",
        blunder_flash=blunder_flash or event_type == EventType.BLUNDER,
        sfx_hint=sfx_hint,
    )


class CommentaryLRUCache:
    """Small in-memory LRU cache keyed by (persona, tone, event_type, context_key)."""

    def __init__(self, max_size: int = DEFAULT_CACHE_SIZE) -> None:
        self._max_size = max_size
        self._store: OrderedDict[CacheKey, CommentaryLine] = OrderedDict()

    def get(self, key: CacheKey) -> CommentaryLine | None:
        value = self._store.get(key)
        if value is None:
            return None
        self._store.move_to_end(key)
        return value.model_copy(update={"source": "cache"})

    def set(self, key: CacheKey, line: CommentaryLine) -> None:
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = line
        while len(self._store) > self._max_size:
            self._store.popitem(last=False)

    def __len__(self) -> int:
        return len(self._store)


class Commentator:
    """Balanced, rate-capped broadcast commentator with Gemini fallback chain."""

    def __init__(
        self,
        *,
        max_llm_calls_per_game: int = MAX_LLM_CALLS_PER_GAME,
        timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
        cache_size: int = DEFAULT_CACHE_SIZE,
        client: Any | None = None,
    ) -> None:
        self._max_llm_calls = max_llm_calls_per_game
        self._timeout_seconds = timeout_seconds
        self._cache = CommentaryLRUCache(max_size=cache_size)
        self._llm_calls_by_room: dict[str, int] = {}
        self._recent_lines_by_room: dict[str, deque[str]] = {}
        self._client = client
        self._env_loaded = False

    def get_llm_calls_used(self, room_id: str) -> int:
        """Return how many live Gemini calls have been used in this room."""
        return self._llm_calls_by_room.get(room_id, 0)

    def reset_room(self, room_id: str) -> None:
        """Reset per-game LLM call budget and recent line history for a room."""
        self._llm_calls_by_room.pop(room_id, None)
        self._recent_lines_by_room.pop(room_id, None)

    def _get_recent_lines(self, room_id: str) -> deque[str]:
        dq = self._recent_lines_by_room.get(room_id)
        if dq is None:
            dq = deque(maxlen=RECENT_LINES_MAXLEN)
            self._recent_lines_by_room[room_id] = dq
        return dq

    def _remember_line(self, room_id: str, text: str) -> None:
        self._get_recent_lines(room_id).append(text)

    def _get_genai_client(self) -> Any | None:
        if self._client is not None:
            return self._client
        if not self._env_loaded:
            self._env_loaded = True
            try:
                from dotenv import load_dotenv  # type: ignore[import-not-found]

                load_dotenv(override=False)
            except ImportError:
                pass
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            logger.debug("GEMINI_API_KEY not set; using local fallback bank.")
            return None
        try:
            from google import genai  # type: ignore[import-not-found]
        except ImportError:
            return None
        self._client = genai.Client(api_key=api_key)
        return self._client

    def _build_cache_context_key(self, event: MoveEvent, *, fake_blunder: bool) -> str:
        parts = [event.san]
        if event.card_played is not None:
            parts.append(f"card:{event.card_played.value}")
        if event.trap_flipped is not None:
            parts.append(f"trap:{event.trap_flipped.value}")
        if fake_blunder:
            parts.append("fake_alert")
        return "|".join(parts)

    def _build_prompt(
        self,
        event: MoveEvent,
        persona: PersonaId,
        tone: ToneMode,
        event_type: EventType,
        *,
        fake_blunder: bool,
        recent_lines: deque[str],
    ) -> str:
        persona_desc = PERSONA_PROMPTS[persona]
        tone_desc = TONE_GUIDANCE[tone]
        last_three = list(recent_lines)[-3:]
        avoid_block = (
            f"Do NOT repeat or closely paraphrase any of these recent lines: {last_three}."
            if last_three
            else "Keep your phrasing fresh and unexpected."
        )
        card_played = event.card_played.value if event.card_played else "none"
        trap_triggered = event.trap_flipped.value if event.trap_flipped else "none"
        captured = _format_piece_label(event) if event.captured_piece else "none"
        eval_before = (
            f"{event.eval_before:+.2f}" if event.eval_before is not None else "n/a"
        )
        eval_after = (
            f"{event.eval_after:+.2f}" if event.eval_after is not None else "n/a"
        )
        fake_note = (
            "IMPORTANT: This is a GASLIGHT SIGNAL fake blunder flash. Dramatically tease the fake alarm!\n"
            if fake_blunder
            else ""
        )
        return (
            f"{persona_desc}\n"
            f"Tone mode: {tone_desc}\n"
            f"Match context:\n"
            f"- player_color: {event.actor.value}\n"
            f"- turn_number: {event.turn_number}\n"
            f"- event_type: {event_type.value}\n"
            f"- san: {event.san}\n"
            f"- captured_piece: {captured}\n"
            f"- eval_before: {eval_before}, eval_after: {eval_after}\n"
            f"- card_played: {card_played}\n"
            f"- trap_triggered: {trap_triggered}\n"
            f"- is_check: {event.is_check}\n"
            f"{fake_note}"
            "Strict output rules:\n"
            "- Write ONE punchy broadcast sentence MAX (<= 18 words).\n"
            "- Reference the exact move, card, trap, or capture directly.\n"
            "- ZERO generic clichés ('interesting move', 'let's see how this plays out').\n"
            "- NEVER pick, suggest, or validate chess moves.\n"
            f"- {avoid_block}\n"
            "Return ONLY raw JSON matching schema fields: text, emotion, sfx_hint."
        )

    async def _call_gemini_model(
        self,
        client: Any,
        model_name: str,
        prompt: str,
    ) -> GeminiCommentarySchema:
        def _sync_generate() -> Any:
            return client.models.generate_content(
                model=model_name,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": GEMINI_RESPONSE_SCHEMA,
                    "temperature": 1.0,
                    "max_output_tokens": 256,
                },
            )

        response = await asyncio.wait_for(
            asyncio.to_thread(_sync_generate),
            timeout=self._timeout_seconds,
        )
        raw_text = getattr(response, "text", None)
        if not raw_text:
            raise ValueError(f"Empty response from model {model_name}.")
        return GeminiCommentarySchema.model_validate_json(_strip_code_fences(raw_text))

    async def generate_commentary(
        self,
        event: MoveEvent,
        *,
        persona: PersonaId = PersonaId.ESPORTS_CASTER,
        tone: ToneMode = ToneMode.HYPE_COACH,
        muted: bool = False,
        fake_blunder: bool = False,
        rng: random.Random | None = None,
    ) -> CommentaryLine | None:
        """Generate structured commentary respecting mute, gate, cache, cap, and fallbacks."""
        if muted:
            return None

        event_type = classify_event_type(event)
        if fake_blunder:
            event_type = EventType.BLUNDER

        used = self.get_llm_calls_used(event.room_id)
        should_emit, allow_llm = should_trigger_commentary(
            event,
            event_type=event_type,
            llm_calls_used=used,
            max_llm_calls=self._max_llm_calls,
        )
        if not should_emit:
            return None

        recent = self._get_recent_lines(event.room_id)
        context_key = self._build_cache_context_key(event, fake_blunder=fake_blunder)
        cache_key: CacheKey = (persona, tone, event_type, context_key)
        cached = self._cache.get(cache_key)
        if cached is not None:
            self._remember_line(event.room_id, cached.text)
            return cached.model_copy(
                update={"blunder_flash": fake_blunder or cached.blunder_flash}
            )

        if allow_llm:
            client = self._get_genai_client()
            if client is not None:
                prompt = self._build_prompt(
                    event,
                    persona,
                    tone,
                    event_type,
                    fake_blunder=fake_blunder,
                    recent_lines=recent,
                )
                for model_name in (PRIMARY_MODEL, FALLBACK_MODEL):
                    try:
                        if (
                            self.get_llm_calls_used(event.room_id)
                            >= self._max_llm_calls
                        ):
                            break
                        self._llm_calls_by_room[event.room_id] = (
                            self.get_llm_calls_used(event.room_id) + 1
                        )
                        parsed = await self._call_gemini_model(
                            client, model_name, prompt
                        )
                        line = CommentaryLine(
                            text=parsed.text,
                            persona=persona,
                            tone=tone,
                            event_type=event_type,
                            emotion=parsed.emotion,
                            source="gemini",
                            blunder_flash=(
                                fake_blunder or event_type == EventType.BLUNDER
                            ),
                            sfx_hint=parsed.sfx_hint,
                        )
                        self._cache.set(cache_key, line)
                        self._remember_line(event.room_id, line.text)
                        return line
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(
                            "Gemini model %s failed (%s); falling back.",
                            model_name,
                            exc,
                        )
                        continue

        fallback = pick_fallback_line(
            persona,
            tone,
            event_type,
            event=event,
            blunder_flash=fake_blunder,
            recent_lines=recent,
            rng=rng,
        )
        self._cache.set(cache_key, fallback)
        self._remember_line(event.room_id, fallback.text)
        return fallback
