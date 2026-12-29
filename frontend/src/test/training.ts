import type { Activity, ActivityRow, Balance, Bucket, Challenges, Dna, Garmin, Health, HealthEntry, History, Plan, PlannedSession, PlanSetup, Recovery, Review, Rung, SeasonWeek, SessionAdvice, SessionDetail, Today } from '../lib/types';

/** Invented training of one week in December 2026; the 20th is a Sunday. */

export const GARMIN: Garmin = {
  state: 'ok', hint: 'x7Qz', expires_on: '2027-10-01', days_left: 285, expires_soon: false,
  last_sync_at: '2026-12-20T05:12:00', error: null, busy: false, importing: false, activities: 26, first_day: '2026-11-23',
};

export const NOT_CONNECTED: Garmin = {
  state: 'none', hint: null, expires_on: null, days_left: null, expires_soon: false,
  last_sync_at: null, error: null, busy: false, importing: false, activities: 0, first_day: null,
};

export const RUN: ActivityRow = {
  id: 7, type_key: 'running', group: 'run', started_local: '2026-12-17T17:42:00', seconds: 2400, meters: 7100, exertion: null,
};

export const RUN_DETAIL: Activity = {
  ...RUN, moving_seconds: 2390, climb_meters: 42.4, heart_rate: 142, max_heart_rate: 161, zones: [240, 1560, 480, 120, 0],
  load: 61.7, power: null, normalized_power: null, sets: null, reps: null,
};

export const OLD_RIDE: Activity = {
  id: 9, type_key: 'cycling', group: 'bike', started_local: '2019-06-02T09:05:00', seconds: 5400, meters: 41000, exertion: null,
  moving_seconds: 5000, climb_meters: null, heart_rate: null, max_heart_rate: null, zones: null,
  load: null, power: null, normalized_power: null, sets: null, reps: null,
};

const bucket = (start: string, end: string, parts: Bucket['parts']): Bucket => ({
  start, end, parts, seconds: parts.reduce((sum, part) => sum + part.seconds, 0),
});
const day = (iso: string, ...parts: Bucket['parts']) => bucket(iso, iso, parts);

export const TODAY: Today = {
  date: '2026-12-20',
  days: [
    day('2026-12-14', { group: 'swim', seconds: 2700 }),
    day('2026-12-15', { group: 'run', seconds: 3000 }),
    day('2026-12-16', { group: 'bike', seconds: 4500 }),
    day('2026-12-17', { group: 'run', seconds: 2400 }, { group: 'strength', seconds: 1200 }),
    day('2026-12-18'),
    day('2026-12-19', { group: 'other', seconds: 5400 }),
    day('2026-12-20'),
  ],
  seconds: 19200,
  weeks: [
    { ...bucket('2026-11-09', '2026-11-15', []), load: null },
    { ...bucket('2026-11-16', '2026-11-22', []), load: 310 },
    { ...bucket('2026-11-23', '2026-11-29', []), load: 355 },
    { ...bucket('2026-11-30', '2026-12-06', []), load: 402 },
    { ...bucket('2026-12-07', '2026-12-13', []), load: 280 },
    { ...bucket('2026-12-14', '2026-12-20', []), load: 376 },
  ],
  load: { week: 376, usual: 340, trend: 'usual' },
  last: RUN,
};

export const HISTORY: History = {
  span: '4w', unit: 'week', start: '2026-11-23', end: '2026-12-20', seconds: 30000, meters: 52000, count: 8,
  buckets: [
    bucket('2026-11-23', '2026-11-29', []),
    bucket('2026-11-30', '2026-12-06', [{ group: 'bike', seconds: 6600 }]),
    bucket('2026-12-07', '2026-12-13', [{ group: 'other', seconds: 4200 }]),
    bucket('2026-12-14', '2026-12-20', [{ group: 'bike', seconds: 4500 }, { group: 'run', seconds: 14700 }]),
  ],
  groups: [
    { group: 'bike', count: 3, seconds: 11100, meters: 31000 },
    { group: 'run', count: 4, seconds: 14700, meters: 21000 },
    { group: 'other', count: 1, seconds: 4200, meters: 0 },
  ],
};

const session = (id: number, day: string, values: Partial<PlannedSession>): PlannedSession => ({
  id, day, modality: 'run', group: 'run', kind: 'easy', name: null, minutes: 45, reps: 0, rep_minutes: 0,
  indoor: false, tags: [], state: 'planned', moved: false, activity: null, adaptation: null, ...values,
});

export const THRESHOLD = session(12, '2026-12-20', { kind: 'threshold', minutes: 50, reps: 2, rep_minutes: 11 });

const seasonWeek = (start: string, values: Partial<SeasonWeek> = {}): SeasonWeek => ({
  start, phase: 'general', recovery: false, minutes: 240, focus: null, race: false, side_race: false, made: false, ...values,
});

export const PLAN: Plan = {
  today: '2026-12-20',
  goal: { sport: 'running', format: 'half', day: '2027-01-10', name: 'Musterlauf', days_left: 21 },
  block: null,
  next_block: null,
  races: [],
  suggestion: null,
  has_profile: true,
  season: {
    current: 1,
    weeks: [
      seasonWeek('2026-12-14', { made: true }), seasonWeek('2026-12-21', { recovery: true, minutes: 150 }),
      seasonWeek('2026-12-28', { phase: 'taper' }), seasonWeek('2027-01-04', { phase: 'taper', race: true }),
    ],
  },
  start: '2026-12-14',
  end: '2026-12-20',
  week: {
    start: '2026-12-14', end: '2026-12-20', number: 1, phase: 'general', focus: null, recovery: false, notes: ['scaled_to_history'],
    sessions: [
      session(10, '2026-12-17', { state: 'done', activity: RUN }),
      session(11, '2026-12-18', { state: 'missed', modality: 'bike', group: 'bike', kind: 'long', minutes: 90 }),
      THRESHOLD,
    ],
    minutes_planned: 185, minutes_done: 40, hard_in_a_row: false,
  },
  extra: [],
  can_make: true,
  pause: null,
  missed: null,
};

export const NO_PLAN: Plan = { ...PLAN, goal: null, has_profile: false, season: null, week: null, can_make: false };

export const DETAIL: SessionDetail = {
  ...THRESHOLD, week_start: '2026-12-14', phase: 'general', focus: null, recovery: false,
  blocks: [
    { repeat: 1, steps: [{ role: 'warmup', seconds: 900, zone: 'low', aims: ['Puls bis 153', 'ruhig'] }] },
    { repeat: 2, steps: [{ role: 'work', seconds: 660, zone: 'mid', aims: ['Puls 160 bis 168'] }, { role: 'recovery', seconds: 120, zone: 'low', aims: ['locker'] }] },
  ],
  hints: [], why: [{ rule: 'distribution', text: 'Meist locker, wenig hart.', evidence: 'gut belegt', sources: [{ cite: 'Muster 2020', doi: '10.1000/1' }] }],
  aims_from: 'garmin', devices: [{ key: 'garmin', label: 'Garmin', tested: false }],
};

export const RECOVERY: Recovery = {
  today: '2026-12-20',
  readiness: { level: 'easy', feeling: 2, based_on: ['feeling', 'hrv'] },
  suggestion: { action: 'easier', session: THRESHOLD, minutes: 40, modality: 'run', notes: ['feeling_low'] },
  hrv: { week_mean: 57.6, low: 52.2, high: 63.8, nights: 27, needed: 14, learning: false },
  days: TODAY.days.map(({ start }, index) => ({
    day: start, sleep_seconds: 25200 + index * 300, sleep_score: 80, hrv: 55 + index, resting_heart_rate: 50 - (index % 3),
    battery_low: 21, battery_high: 88, battery_last: 64,
  })),
};

const READINESS_RULE = { rule: 'readiness', text: 'Der eigene Eindruck geht vor.', evidence: 'gut belegt', sources: [{ cite: 'Muster 2016', doi: '10.1000/2' }] };

/** A hard session on a morning that feels bad */
export const ADVICE: SessionAdvice = {
  session: THRESHOLD, action: 'easier', minutes: 40, modality: 'run', notes: ['feeling_low'],
  options: ['easier', 'move', 'keep'], move_to: '2026-12-19', why: [READINESS_RULE],
};

/** The morning with a plan: said how it feels, the night is there, one session to decide about */
export const BALANCE: Balance = {
  today: '2026-12-20', part: 'morning', ask: null,
  health: { ill: null, ill_days: 0, easy_until: null, sports: [], body_parts: [], running: [], next_vacation: null, see_doctor: false, cycle: false },
  morning: {
    asks_feeling: false, feeling: 2, waiting: false,
    night: {
      sleep_seconds: 20400, sleep_score: 61, usual_sleep: 27000, sleep_short: true, hrv: 48, hrv_week: 57.6, hrv_low: 52.2, hrv_high: 63.8,
      resting_heart_rate: 53, usual_heart_rate: 48.4, heart_rate_high: true, battery: 58, cycle: null,
    },
    readiness: { level: 'easy', feeling: 2, based_on: ['feeling'] },
    has_plan: true, sessions: [ADVICE], later: [], advice: null, why: [READINESS_RULE],
  },
  evening: null,
  challenge: {
    offers: [
      { key: 'steps', text: '8.500 Schritte', topic: 'everyday', measure: 'steps', target: 8500, value: 2100, done: null },
      { key: 'breathe', text: 'Zehn Minuten ruhig atmen', topic: 'recovery', measure: null, target: null, value: null, done: false },
      { key: 'drink', text: 'Zu jeder Mahlzeit ein Glas Wasser', topic: 'habit', measure: null, target: 3, value: null, done: false },
    ],
    chosen: null, declined: false, yesterday: null,
  },
};

/** The same day in the evening, with the session done */
export const EVENING: Balance = {
  ...BALANCE, part: 'evening',
  morning: { ...BALANCE.morning, sessions: [] },
  challenge: { ...BALANCE.challenge, offers: [] },
  evening: {
    activities: [{ ...RUN, started_local: '2026-12-20T17:42:00' }], minutes_done: 40, minutes_planned: 50,
    steps: { value: 9120, usual: 7800.4 }, floors: { value: 6, usual: null }, stress: { value: null, usual: 31 },
    battery_last: 24, battery_charged: 41, battery_drained: 62, tomorrow_planned: true,
    tomorrow: [session(13, '2026-12-21', { modality: 'bike', group: 'bike', minutes: 60 })],
    bedtime: { at: '22:30', wake: '06:15', sleep_minutes: 465 }, late: false, why: [],
  },
};

export const INJURY: HealthEntry = {
  id: 4, kind: 'injury', start: '2026-12-16', well_on: null, end: null, running: true, days: 5, severity: null, body_part: 'knee',
  sports: [{ modality: 'run', level: 'no' }, { modality: 'bike', level: 'easy' }], possible: [],
};
export const ILLNESS: HealthEntry = {
  id: 3, kind: 'illness', start: '2026-12-19', well_on: null, end: null, running: true, days: 2, severity: 'severe', body_part: null, sports: [], possible: [],
};
export const PERIOD: HealthEntry = {
  id: 2, kind: 'period', start: '2026-11-28', well_on: null, end: '2026-12-02', running: false, days: 5, severity: null, body_part: null, sports: [], possible: [],
};

/** Two weeks at the sea, with the running shoes in the bag */
export const VACATION: HealthEntry = {
  id: 5, kind: 'vacation', start: '2026-12-18', well_on: null, end: '2026-12-31', running: true, days: 14, severity: null, body_part: null, sports: [], possible: ['run'],
};

export const HEALTH: Health = { cycle: false, entries: [], sports: ['run', 'bike', 'strength'], unreadable: 0 };

export const CHALLENGES: Challenges = {
  ready: [
    { key: 'steps', text: 'Etwas mehr Schritte als sonst', topic: 'everyday', measured: true, on: true, times: 1 },
    { key: 'breathe', text: 'Zehn Minuten ruhig atmen', topic: 'recovery', measured: false, on: true, times: 1 },
    { key: 'drink', text: 'Zu jeder Mahlzeit ein Glas Wasser', topic: 'habit', measured: false, on: false, times: 3 },
  ],
  own: [{ id: 1, text: 'Treppe statt Lift', topic: 'everyday', times: 1 }],
};

/** Weeks without a race: the third of eight, with a race on the way */
export const BLOCK_PLAN: Plan = {
  ...PLAN,
  goal: null,
  block: { sport: 'triathlon', focus: 'threshold', weeks: 8, renews: false, start: '2026-11-30', end: '2027-01-24', reason: null, numbers: {} },
  races: [{ id: 4, sport: 'running', format: '10k', day: '2026-12-26', name: 'Silvesterlauf', minutes: 52, expected: 52, days_left: 6 }],
  season: {
    current: 3,
    weeks: ['2026-11-30', '2026-12-07', '2026-12-14', '2026-12-21', '2026-12-28', '2027-01-04', '2027-01-11', '2027-01-18'].map((start) =>
      seasonWeek(start, { phase: 'build', focus: 'threshold', made: start <= '2026-12-14', side_race: start === '2026-12-21', recovery: start === '2027-01-18' })),
  },
  week: { ...PLAN.week!, number: 3, phase: 'build', focus: 'threshold' },
};

/** Trained by a plan before, and nothing ahead */
export const SUGGESTED: Plan = {
  ...NO_PLAN,
  has_profile: true,
  suggestion: { sport: 'running', focus: 'base', weeks: 12, reason: 'much_hard', numbers: { percent: 34 }, start: '2026-12-14' },
};

const RULE = { rule: 'base', text: 'Viel lockere Zeit trägt alles andere.', evidence: 'gut belegt', sources: [{ cite: 'Muster 2020', doi: '10.1000/1' }] };

export const SETUP: PlanSetup = {
  goal: null,
  block: null,
  races: [],
  profile: null,
  sports: { triathlon: ['sprint', 'olympic'], running: ['5k', '10k', 'half'] },
  race_minutes: { triathlon: { sprint: 80, olympic: 160 }, running: { '5k': 27, '10k': 55, half: 120 } },
  focuses: (['base', 'threshold', 'vo2max', 'maintain', 'return'] as const).map((focus, index) => ({ focus, weeks: [12, 8, 8, 8, 4][index], why: { ...RULE, rule: focus } })),
  block_weeks: [4, 8, 12, 16],
  renew_weeks: 12,
  suggestion: { sport: 'running', focus: 'base', weeks: 12, reason: 'much_hard', numbers: { percent: 34 }, start: '2026-12-14' },
  hours_lately: 3.6,
};

export const REVIEW: Review = {
  today: '2026-12-19', start: '2026-12-07', end: '2026-12-13',
  planned: { sessions: 5, hard: 2, minutes: 300, minutes_so_far: 300, zones: { low: 220, mid: 30, high: 10 } },
  done: { activities: 5, minutes: 360, load: 412, sessions: 4, hard: 1, skipped: 1, extra: 1, zones: { low: 200, mid: 80, high: 40 }, zones_minutes: 320 },
  groups: [{ group: 'bike', planned: 90, done: 120 }, { group: 'run', planned: 170, done: 210 }, { group: 'strength', planned: 40, done: 0 }, { group: 'other', planned: 0, done: 30 }],
  verdict: 'more', notes: ['hard_missed', 'harder_than_planned'],
  weeks: [{ start: '2026-11-30', planned: null, done: 250 }, { start: '2026-12-07', planned: 300, done: 360 }], earlier: true,
};

/** Four weeks up to Saturday, 19 December: easy ones, then a heavy one; HRV only for the last ten nights, one day unknown. */
export const DNA: Dna = {
  today: '2026-12-19', span: '4w',
  days: Array.from({ length: 28 }, (_, index): Rung => {
    const day = new Date(Date.UTC(2026, 10, 22 + index)).toISOString().slice(0, 10);
    const rest = index % 7 === 1;
    const night = index >= 18;
    return {
      day, load: index === 10 ? null : rest ? 0 : index >= 21 ? 120 : 60, minutes: rest || index === 10 ? 0 : 60, group: rest || index === 10 ? null : index % 2 ? 'run' : 'bike',
      hrv: night ? 52 : null, hrv_place: night ? -1.4 : null, sleep_seconds: night ? 27_000 : null, sleep_score: night ? 81 : null,
    };
  }),
};
