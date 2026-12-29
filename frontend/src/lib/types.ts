export interface Me {
  id: number;
  username: string;
  display_name: string;
  locale: 'de' | 'en' | null;
  role: 'admin' | 'user';
  /** Confirmed address, and one waiting for confirmation */
  email: string | null;
  email_pending: string | null;

  today: string;
  timezone: string;
  /** false: logs in through the OIDC provider only */
  has_password: boolean;
  oidc?: OidcLink | null;
}

/** The account's link to the OIDC provider, as the provider last described it */
export interface OidcLink {
  email: string | null;
  preferred_username: string | null;
  linked_at: string;
}

export interface Meta {
  version: string;
  registration: 'invite' | 'open';
  setup_needed: boolean;
  links: { imprint_url: string | null; privacy_url: string | null; terms_url: string | null };
  /** E-mail is set up: forgotten password, addresses, links by mail */
  mail: boolean;
  /** Passwords can be used */
  password_login: boolean;
  /** Login through an OIDC provider; null = not set up. label: name on the button */
  oidc: { label: string | null } | null;
  /** The household's overview (VORZIMMA_URL); opened from there, the top bar links back */
  vorzimma_url?: string | null;
}

export interface DeviceSession {
  id: number;
  created_at: string;
  last_seen_at: string | null;
  device: string | null;
  current: boolean;
  /** How the session was started */
  auth_method: 'password' | 'oidc';
}

export interface ApiKey {
  id: number;
  label: string;
  scopes: string[];
  created_at: string;
  last_used_at: string | null;
  expires_at: string | null;
  revoked_at: string | null;
}

export interface ApiKeyCreated extends ApiKey {
  /** Shown once */
  token: string;
}

export interface AdminUser {
  id: number;
  username: string;
  display_name: string;
  email: string | null;
  role: 'admin' | 'user';
  is_active: boolean;
  created_at: string;
  last_seen_at: string | null;
  /** false = logs in through the OIDC provider only */
  has_password: boolean;
  oidc_linked: boolean;
}

export interface InvitationCreated {
  id: number;
  purpose: 'signup' | 'password_reset';
  url: string;
  expires_at: string;
  email_sent: boolean;
}

export interface InvitationRead {
  id: number;
  purpose: 'signup' | 'password_reset';
  role: 'admin' | 'user' | null;
  note: string | null;
  email: string | null;
  target_username: string | null;
  created_by_username: string | null;
  created_at: string;
  expires_at: string;
}

/** Open registration with e-mail: the account follows once the link in the mail is used */
export interface RegistrationPending {
  email: string;
}

export type InvitationKind = 'signup' | 'password_reset' | 'verify_email' | 'registration';

export interface InvitationInfo {
  kind: InvitationKind;
  username: string | null;
  /** verify_email, registration: the address being confirmed */
  email: string | null;
  expires_at: string;
}

export type SecurityDetails = Record<string, string | number | boolean | null>;

export interface SecurityEvent {
  id: number;
  created_at: string;
  event: string;
  actor_user_id: number | null;
  actor_username: string | null;
  target_user_id: number | null;
  target_username: string | null;
  /** Only for failed attempts and blocks, shortened: IPv4 /24, IPv6 /48 */
  ip_prefix: string | null;
  details: SecurityDetails;
}

export interface SecurityEventPage {
  events: SecurityEvent[];
  next_before_id: number | null;
  /** SECURITY_LOG_DAYS: how long entries are kept */
  retention_days: number;
}

/** An entry about the own account; an instance admin who acted stays unnamed */
export interface OwnSecurityEvent {
  id: number;
  created_at: string;
  event: string;
  actor: 'self' | 'admin' | null;
  ip_prefix: string | null;
  details: SecurityDetails;
}

export interface OwnSecurityEventPage {
  events: OwnSecurityEvent[];
  next_before_id: number | null;
}

/** The five groups of sports, each with its own colour in the charts */
export type SportGroup = 'swim' | 'bike' | 'run' | 'strength' | 'other';
export type Span = '4w' | '12w' | 'year';

export interface ActivityRow {
  id: number;
  /** Garmin's kind, e.g. "indoor_cycling" */
  type_key: string;
  group: SportGroup;
  /** On the clock of the place, without a zone */
  started_local: string;
  seconds: number;
  meters: number | null;
  /** How hard it felt, 0 to 10; null = not said */
  exertion: number | null;
}

/** null = Garmin has no value for it */
export interface Activity extends ActivityRow {
  moving_seconds: number | null;
  climb_meters: number | null;
  heart_rate: number | null;
  max_heart_rate: number | null;
  /** Seconds in the five heart rate zones */
  zones: number[] | null;
  load: number | null;
  power: number | null;
  normalized_power: number | null;
  sets: number | null;
  reps: number | null;
}

/** A workout in a few numbers, for the galaxy */
export interface Workout {
  id: number;
  date: string;
  sport: SportGroup;
  minutes: number;
  km: number | null;
  /** From easy (0) to very hard (4); null without a heart rate */
  intensity: number | null;
  load: number | null;
}

export interface Workouts {
  today: string;
  /** Oldest first */
  workouts: Workout[];
}

export interface ActivityPage {
  activities: ActivityRow[];
  next_before: string | null;
}

/** A day, a week or a month with its time by group; groups without any are left out */
export interface Bucket {
  start: string;
  end: string;
  seconds: number;
  parts: { group: SportGroup; seconds: number }[];
}

export interface Today {
  date: string;
  days: Bucket[];
  seconds: number;
  /** Six weeks, the running one last; load: null = Garmin has none for that week */
  weeks: (Bucket & { load: number | null })[];
  /** The last seven days against the three weeks before them; usual and trend are null while too little is known */
  load: { week: number; usual: number | null; trend: LoadTrend | null } | null;
  last: ActivityRow | null;
}

export type LoadTrend = 'more' | 'usual' | 'less';

export interface History {
  span: Span;
  unit: 'week' | 'month';
  start: string;
  end: string;
  seconds: number;
  meters: number;
  count: number;
  buckets: Bucket[];
  groups: { group: SportGroup; count: number; seconds: number; meters: number }[];
}

export interface Garmin {
  state: 'none' | 'ok' | 'expired' | 'refused';
  hint: string | null;
  expires_on: string | null;
  days_left: number | null;
  expires_soon: boolean;
  /** UTC */
  last_sync_at: string | null;
  /** Code of why the last attempt failed */
  error: string | null;
  /** A sync is asked for or running */
  busy: boolean;
  /** Everything older is still coming in */
  importing: boolean;
  activities: number;
  first_day: string | null;
}

/** What a session is done as; every one of them wears the colour of a group */
export type Modality = 'run' | 'trail' | 'bike' | 'swim' | 'xc_classic' | 'xc_skate' | 'strength';
export type SessionKind = 'easy' | 'long' | 'threshold' | 'intervals' | 'strength' | 'race';
export type Phase = 'general' | 'build' | 'specific' | 'taper';

/** What weeks without a race to aim at work on */
export type Focus = 'base' | 'threshold' | 'vo2max' | 'maintain' | 'return';

export interface Goal {
  sport: string;
  format: string;
  day: string;
  name: string;
  days_left: number;
}

/** In the order of preference; months: null = all year, max_sessions: null = as many as fit */
export interface Means {
  modality: Modality;
  months: number[] | null;
  min_sessions: number;
  max_sessions: number | null;
}

/** What the person knows about themself: beats a minute, seconds a kilometre, seconds per 100 m, watts */
export interface Thresholds {
  heart_rate: number | null;
  run_pace: number | null;
  swim_pace: number | null;
  power: number | null;
}

export interface TrainingProfile {
  hours_now: number;
  hours_peak: number;
  /** 0 = Monday */
  days: number[];
  long_day: number;
  means: Means[];
  thresholds: Thresholds;
  /** Thresholds too old to be used */
  stale: string[];
}

/** Some weeks without a race; `renews`: until further notice, the next one follows by itself */
export interface Block {
  sport: string;
  focus: Focus;
  weeks: number;
  renews: boolean;
  start: string;
  end: string;
  /** Why the app chose this focus; null = the person did */
  reason: string | null;
  numbers: Record<string, number>;
}

/** What the last weeks speak for, with the numbers that rests on */
export interface Suggestion {
  sport: string;
  focus: Focus;
  weeks: number;
  reason: string;
  numbers: Record<string, number>;
  start: string;
}

/** A race on the way; minutes: how long the person thinks it takes, expected: what the plan counts with */
export interface Race {
  id: number;
  sport: string;
  format: string;
  day: string;
  name: string;
  minutes: number | null;
  expected: number;
  days_left: number;
}

export interface Rule {
  rule: string;
  text: string;
  evidence: string;
  sources: { cite: string; doi: string }[];
}

export interface PlanSetup {
  goal: Goal | null;
  block: Block | null;
  races: Race[];
  profile: TrainingProfile | null;
  /** What a goal can be: { triathlon: ['sprint', …] } */
  sports: Record<string, string[]>;
  /** The usual minutes of each of them */
  race_minutes: Record<string, Record<string, number>>;
  focuses: { focus: Focus; weeks: number; why: Rule }[];
  block_weeks: number[];
  renew_weeks: number;
  suggestion: Suggestion;
  /** Endurance hours a week lately; null = nothing known */
  hours_lately: number | null;
}

export interface PlannedSession {
  id: number;
  day: string;
  modality: Modality;
  group: SportGroup;
  kind: SessionKind;
  /** Of a race */
  name: string | null;
  minutes: number;
  reps: number;
  rep_minutes: number;
  indoor: boolean;
  tags: string[];
  /** missed: the day is over and nothing was done */
  state: 'planned' | 'done' | 'skipped' | 'missed';
  moved: boolean;
  activity: ActivityRow | null;
  /** What the person made of it after the balance of the day */
  adaptation: Adaptation | null;
}

/** What a session was before; can_undo: it can still be taken back */
export interface Adaptation {
  action: 'easier' | 'moved' | 'replaced' | 'skipped' | 'kept';
  modality: Modality;
  kind: SessionKind;
  minutes: number;
  day: string;
  can_undo: boolean;
}

export interface SeasonWeek {
  start: string;
  phase: Phase;
  recovery: boolean;
  minutes: number;
  focus: Focus | null;
  /** The week of the goal */
  race: boolean;
  /** A race on the way lies in it */
  side_race: boolean;
  made: boolean;
}

/** current: the running week, counted from 1; null before the first */
export interface Season {
  current: number | null;
  weeks: SeasonWeek[];
}

export interface PlanWeek {
  start: string;
  end: string;
  number: number | null;
  phase: Phase;
  focus: Focus | null;
  recovery: boolean;
  notes: string[];
  sessions: PlannedSession[];
  minutes_planned: number;
  minutes_done: number;
  hard_in_a_row: boolean;
}

export interface Plan {
  today: string;
  goal: Goal | null;
  block: Block | null;
  /** What begins after the running block */
  next_block: Block | null;
  /** From today on */
  races: Race[];
  /** When nothing is planned after this week */
  suggestion: Suggestion | null;
  has_profile: boolean;
  season: Season | null;
  start: string;
  end: string;
  week: PlanWeek | null;
  /** Trained without being planned */
  extra: ActivityRow[];
  can_make: boolean;
  /** Some time without any training that nobody said anything about yet; only with the running week */
  pause: Pause | null;
  /** Yesterday's session, if it stayed undone; move_to: a day of the same week it fits on */
  missed: { session: PlannedSession; move_to: string | null } | null;
}

export interface Pause {
  days: number;
  /** The last day of training before it */
  last: string;
  /** There was training again since */
  over: boolean;
  /** The running week was made smaller because of it */
  lighter: boolean;
  /** Endurance hours a week a new start begins with */
  hours: number;
}

export interface SessionDetail extends PlannedSession {
  week_start: string;
  phase: Phase;
  focus: Focus | null;
  recovery: boolean;
  blocks: { repeat: number; steps: { role: 'warmup' | 'steady' | 'work' | 'recovery' | 'cooldown'; seconds: number; zone: 'low' | 'mid' | 'high'; aims: string[] }[] }[];
  hints: string[];
  why: Rule[];
  aims_from: 'own' | 'garmin' | 'both' | null;
  devices: { key: string; label: string; tested: boolean }[];
}

export type Level = 'good' | 'easy' | 'rest';
/** What the readiness of a day rests on */
export type Basis = 'illness' | 'feeling' | 'hrv' | 'night';

/** What the watch measured on a day; null = Garmin has no value for it */
export interface DayValues {
  day: string;
  sleep_seconds: number | null;
  sleep_score: number | null;
  hrv: number | null;
  resting_heart_rate: number | null;
  battery_low: number | null;
  battery_high: number | null;
  battery_last: number | null;
}

export interface Recovery {
  today: string;
  /** level: null = nothing to go by yet */
  readiness: { level: Level | null; feeling: number | null; based_on: Basis[] };
  suggestion: { action: 'keep' | 'easier' | 'replace' | 'rest'; session: PlannedSession; minutes: number | null; modality: Modality | null; notes: string[] } | null;
  /** low, high: the person's own normal range, null while there are fewer than `needed` nights */
  hrv: { week_mean: number | null; low: number | null; high: number | null; nights: number; needed: number; learning: boolean };
  /** Seven days, today last */
  days: DayValues[];
}

/** A rung of the training DNA; null = Garmin has nothing for that day, load 0 = nothing trained */
export interface Rung {
  day: string;
  load: number | null;
  minutes: number;
  group: SportGroup | null;
  hrv: number | null;
  /** Within the person's own range: 0 its middle, 1 and -1 its ends */
  hrv_place: number | null;
  sleep_seconds: number | null;
  sleep_score: number | null;
}

export type DnaSpan = '4w' | '12w';

export interface Dna {
  today: string;
  span: DnaSpan;
  days: Rung[];
}

/** Easy, middling and hard minutes */
export interface ZoneMinutes {
  low: number;
  mid: number;
  high: number;
}

export interface Review {
  today: string;
  start: string;
  end: string;
  planned: { sessions: number; hard: number; minutes: number; minutes_so_far: number; zones: ZoneMinutes } | null;
  /** null: not known, or no plan to compare with */
  done: {
    activities: number;
    minutes: number;
    load: number | null;
    sessions: number | null;
    hard: number | null;
    skipped: number | null;
    extra: number | null;
    zones: ZoneMinutes | null;
    zones_minutes: number;
  };
  groups: { group: SportGroup; planned: number; done: number }[];
  verdict: 'no_plan' | 'running' | 'as_planned' | 'more' | 'less';
  notes: string[];
  /** Eight weeks up to this one, the oldest first */
  weeks: { start: string; planned: number | null; done: number }[];
  earlier: boolean;
}

/** A star of the galaxy */
export interface Workout {
  id: number;
  date: string;
  sport: SportGroup;
  minutes: number;
  km: number | null;
  /** 0 to 4; null without a heart rate */
  intensity: number | null;
  load: number | null;
}

export type SessionAction = 'easier' | 'move' | 'replace' | 'skip' | 'keep';

/** A planned session, what the rules suggest for it, and what can be tapped */
export interface SessionAdvice {
  session: PlannedSession;
  action: 'keep' | 'easier' | 'replace' | 'rest';
  /** easier, replace: how long the easy one is, and in which sport */
  minutes: number | null;
  modality: Modality | null;
  notes: string[];
  /** Empty: nothing to decide */
  options: SessionAction[];
  /** move: the day it would change places with */
  move_to: string | null;
  why: Rule[];
}

/** null = Garmin has no value, or there are too few nights to say what is usual */
export interface Night {
  sleep_seconds: number | null;
  sleep_score: number | null;
  usual_sleep: number | null;
  sleep_short: boolean;
  hrv: number | null;
  hrv_week: number | null;
  hrv_low: number | null;
  hrv_high: number | null;
  resting_heart_rate: number | null;
  usual_heart_rate: number | null;
  heart_rate_high: boolean;
  battery: number | null;
  /** by_half: compared with nights of the same half of the cycle. doubtful: it may come from the cycle */
  cycle: 'by_half' | 'doubtful' | null;
}

/** How intense today may be, for a day without a plan */
export interface Advice {
  level: 'rest' | 'easy' | 'steady' | 'hard';
  minutes_from: number | null;
  minutes_to: number | null;
  modality: Modality | null;
  group: SportGroup | null;
  heart_rate_from: number | null;
  heart_rate_to: number | null;
  effort_from: number | null;
  effort_to: number | null;
  /** Filled only if an injury leaves some of them out */
  sports: Modality[];
  notes: string[];
  why: Rule[];
}

export interface Morning {
  /** The own impression comes first: until it is given or skipped, the night stays closed */
  asks_feeling: boolean;
  feeling: number | null;
  /** Garmin does not have the night yet */
  waiting: boolean;
  night: Night | null;
  readiness: Recovery['readiness'];
  has_plan: boolean;
  sessions: SessionAdvice[];
  /** Later sessions of this week that an injury concerns */
  later: SessionAdvice[];
  /** Only without a plan for this week */
  advice: Advice | null;
  why: Rule[];
}

/** Against the person's own mean of the last four weeks */
export interface Amount {
  value: number | null;
  usual: number | null;
}

export interface Evening {
  activities: ActivityRow[];
  minutes_done: number;
  /** null without a plan */
  minutes_planned: number | null;
  steps: Amount;
  floors: Amount;
  stress: Amount;
  battery_last: number | null;
  battery_charged: number | null;
  battery_drained: number | null;
  /** There is a plan for tomorrow; without sessions it is a day off */
  tomorrow_planned: boolean;
  tomorrow: PlannedSession[];
  /** Clock times, "22:30" */
  bedtime: { at: string; wake: string; sleep_minutes: number } | null;
  /** Training ended less than four hours before the usual time to fall asleep */
  late: boolean;
  why: Rule[];
}

/** The one question that is put now */
export interface Ask {
  kind: 'still_ill' | 'injury_changed' | 'pain' | 'block_sport' | 'replan' | 'exertion';
  entry_id: number | null;
  modality: Modality | null;
  activity: ActivityRow | null;
}

export type Severity = 'mild' | 'severe';
export type BodyPart =
  | 'foot' | 'ankle' | 'achilles' | 'lower_leg' | 'knee' | 'thigh' | 'hip' | 'back' | 'neck' | 'shoulder' | 'arm' | 'hand' | 'other';
/** What an injury allows in a sport */
export type SportLimit = 'no' | 'easy' | 'free';

/** An illness, an injury, a vacation or a period, as the person entered it */
export interface HealthEntry {
  id: number;
  kind: 'illness' | 'injury' | 'vacation' | 'period';
  start: string;
  /** The first day without it; null = it still runs */
  well_on: string | null;
  /** Of a vacation its last day; of a period too, if it was entered */
  end: string | null;
  running: boolean;
  days: number;
  severity: Severity | null;
  body_part: BodyPart | null;
  sports: { modality: Modality; level: SportLimit }[];
  /** Of a vacation: what can be done there; empty = training pauses */
  possible: Modality[];
}

export type EntryWrite =
  | { kind: 'illness'; start: string; well_on: string | null; severity: Severity }
  | { kind: 'injury'; start: string; well_on: string | null; body_part: BodyPart | null; sports: { modality: Modality; level: SportLimit }[] }
  | { kind: 'vacation'; start: string; end: string; possible: Modality[] }
  | { kind: 'period'; start: string; end: string | null };

export interface Health {
  /** Periods are entered and used */
  cycle: boolean;
  /** What runs first, then the latest */
  entries: HealthEntry[];
  /** What an injury or a vacation can be entered for */
  sports: Modality[];
  /** Entries this server cannot read any more */
  unreadable: number;
}

/** What holds today; empty for somebody who is well */
export interface HealthNow {
  ill: Severity | null;
  ill_days: number;
  /** After an illness: the last easy day */
  easy_until: string | null;
  sports: { modality: Modality; level: 'no' | 'easy'; returning: boolean; short: boolean; until: string | null }[];
  body_parts: BodyPart[];
  running: HealthEntry[];
  /** The one that begins next, however far away */
  next_vacation: HealthEntry | null;
  /** It has gone on for long: time for a doctor */
  see_doctor: boolean;
  cycle: boolean;
}

export type Topic = 'everyday' | 'recovery' | 'habit';

export interface Challenge {
  key: string;
  text: string;
  topic: Topic;
  /** What Garmin checks; null = by hand: ticked, or counted if there is a target */
  measure: 'steps' | 'floors' | 'sleep' | null;
  target: number | null;
  value: number | null;
  /** null = not to be said yet */
  done: boolean | null;
}

export interface Balance {
  today: string;
  part: 'morning' | 'evening';
  ask: Ask | null;
  health: HealthNow;
  morning: Morning;
  /** From the evening on */
  evening: Evening | null;
  challenge: {
    /** Until something is chosen: up to three */
    offers: Challenge[];
    chosen: Challenge | null;
    /** "None today" was the answer */
    declined: boolean;
    /** Of yesterday, if last night decided about it */
    yesterday: Challenge | null;
  };
}

export interface Challenges {
  /** `times`: how often a day; 1 = to be ticked */
  ready: { key: string; text: string; topic: Topic; measured: boolean; on: boolean; times: number }[];
  own: { id: number; text: string; topic: Topic; times: number }[];
}

/** A device that is told when the balance is there. */
export interface PushDevice {
  id: number;
  device: string | null;
  morning: boolean;
  evening: boolean;
  created_at: string;
  last_success_at: string | null;
  last_error: string | null;
  current: boolean;
}

/** On the clock of the instance, "09:00:00". */
export interface PushTimes {
  morning_latest: string;
  evening_at: string;
}
