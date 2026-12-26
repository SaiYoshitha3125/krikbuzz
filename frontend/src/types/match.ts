export interface User {
  id: number;
  username: string;
  email: string;
  role: string;
  favorite_team: string;
  avatar_color: string;
}

export interface Innings {
  innings_number: number;
  batting_team: string;
  bowling_team: string;
  runs: number;
  wickets: number;
  legal_balls: number;
  overs_display: string;
  extras: number;
  run_rate: number;
  required_run_rate: number | null;
  target_runs: number | null;
  is_completed: boolean;
}

export type DataSource = "ipl_live" | "demo";
export type ProviderStatus = "LIVE" | "DELAYED" | "DATA UNAVAILABLE";
export type MatchStatus = "live" | "upcoming" | "completed";

export interface DataAvailability {
  scorecard_available: boolean;
  ball_by_ball_available: boolean;
  message: string | null;
}

export interface Match {
  id: string;
  title: string;
  tournament: string;
  venue: string;
  team_a: string;
  team_a_short: string;
  team_b: string;
  team_b_short: string;
  team_a_logo?: string | null;
  team_b_logo?: string | null;
  overs_limit: number;
  status: MatchStatus | string;
  current_innings_number: number;
  toss_info: string;
  start_time?: string | null;
  result_summary?: string | null;
  data_source?: DataSource;
  provider_status?: ProviderStatus;
  last_updated_at?: string | null;
  innings: Innings[];
}

export interface BallEvent {
  id: number;
  match_id: string;
  innings_number: number;
  seq: number;
  over_number: number;
  ball_in_over: number;
  legal_ball_number: number;
  batsman: string;
  non_striker: string;
  bowler: string;
  runs_batter: number;
  runs_extras: number;
  extra_type: string | null;
  is_wicket: boolean;
  wicket_kind: string | null;
  dismissed_player: string | null;
  is_four: boolean;
  is_six: boolean;
  is_legal: boolean;
  commentary: string;
  ai_commentary: string;
  total_runs: number;
  total_wickets: number;
  overs_display: string;
  created_at: string;
}

export interface BatsmanStat {
  name: string;
  runs: number;
  balls: number;
  fours: number;
  sixes: number;
  strike_rate: number;
  is_out: boolean;
  dismissal: string | null;
  on_strike: boolean;
}

export interface BowlerStat {
  name: string;
  legal_balls: number;
  overs: string;
  maidens: number;
  runs: number;
  wickets: number;
  economy: number;
}

export interface MatchSnapshot {
  match: Match;
  current_innings: Innings | null;
  partnership: { runs: number; balls: number };
  batsmen: BatsmanStat[];
  bowlers: BowlerStat[];
  recent_balls: BallEvent[];
  latest_seq: number;
  online_fans: number;
  data_source?: DataSource;
  provider_status?: ProviderStatus;
  last_updated_at?: string | null;
  data_availability?: DataAvailability;
}

export interface Prediction {
  id: number;
  match_id: string;
  innings_number: number;
  over_number: number;
  predicted_bucket: "0-5" | "6-10" | "11+";
  status: "pending" | "settled";
  actual_runs?: number | null;
  actual_bucket?: string | null;
  is_correct?: boolean | null;
  points_awarded?: number | null;
  created_at: string;
}

export interface LeaderboardEntry {
  rank: number;
  user_id: number;
  username: string;
  points: number;
  correct_predictions: number;
  total_predictions: number;
  current_streak: number;
  best_streak: number;
}

export interface ChatMessage {
  id: number;
  match_id: string;
  user_id: number;
  username: string;
  avatar_color: string;
  team_tag: string;
  message: string;
  reactions: Record<string, number>;
  is_flagged: boolean;
  created_at: string;
}

export interface AskResponse {
  answer: string;
  grounded_facts: Record<string, unknown>;
  provider: string;
}
