export type ColorSide = "white" | "black";
export type RoleOption = "white" | "black" | "spectator";
export type CardFamily = "time" | "space" | "vision" | "bluff";
export type CardId =
  | "tax_collector"
  | "double_tap"
  | "bait"
  | "bodyguard"
  | "smoke_bomb"
  | "x_ray"
  | "gaslight_signal"
  | "loaded_dice";

export type PersonaId = "esports_caster" | "gaslight_coach" | "disappointed_dad";
export type ToneMode = "hype_coach" | "banter" | "gaslight_chaos";

export interface ActiveTrap {
  card_id: CardId;
  owner: ColorSide;
  armed_on_turn: number;
}

export interface HiddenTrapView {
  armed: boolean;
  armed_on_turn: number | null;
}

export interface PlayerStateView {
  player_id: string;
  color: ColorSide;
  hand?: CardId[];
  hand_count?: number;
  momentum: number;
  active_trap?: ActiveTrap | null;
  trap_view: HiddenTrapView;
  shielded_square: string | null;
  bait_square?: string | null;
  forced_piece_type: number | null;
  banned_move_uci?: string | null;
  smoke_hidden_last_move?: boolean;
  persona: PersonaId;
  tone: ToneMode;
  muted: boolean;
  text_only: boolean;
  tilt_score: number;
}

export interface MoveEventView {
  san: string;
  eval_drop: number;
}

export interface GameStatePayload {
  room_id: string;
  fen: string;
  turn: ColorSide;
  turn_number: number;
  move_count: number;
  last_move_card_altered: boolean;
  last_turn_ply_count: number;
  card_played_this_turn: boolean;
  is_check: boolean;
  is_game_over: boolean;
  last_move_uci: string | null;
  eval: number | null;
  smoke_active: boolean;
  smoke_pending: boolean;
  smoke_pending_color: ColorSide | null;
  smoke_active_for: ColorSide | null;
  llm_calls_used: number;
  players: {
    white: PlayerStateView;
    black: PlayerStateView;
  };
  spectator_count: number;
  traps_triggered: number;
  most_chaotic_card: string;
  biggest_choke: MoveEventView | null;
}

export interface DraftOffer {
  offer_id: string;
  player_color: ColorSide;
  options: [CardId, CardId];
  requires_discard: boolean;
  reason: "major_capture" | "momentum_full";
}

export interface CommentaryItem {
  id: string;
  persona: string;
  mood: "hype" | "banter" | "self_roast" | "blunder" | "fake" | "calm";
  moodLabel: string;
  text: string;
  chip?: string;
}

export interface ActionBannerState {
  id: number;
  cardId?: CardId;
  kicker: string;
  title: string;
  subtitle?: string;
  variant: "card" | "trap" | "blunder" | "error" | "smoke";
}

export interface GameOverState {
  result: string;
  traps_triggered: number;
  most_chaotic_card: string;
  biggest_choke: MoveEventView | null;
}
