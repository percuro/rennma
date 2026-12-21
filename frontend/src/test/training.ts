import type { Activity, ActivityRow, Bucket, Garmin, History, Plan, PlannedSession, Recovery, SeasonWeek, SessionDetail, Today } from '../lib/types';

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
  id: 7, type_key: 'running', group: 'run', started_local: '2026-12-17T17:42:00', seconds: 2400, meters: 7100,
};

export const RUN_DETAIL: Activity = {
  ...RUN, moving_seconds: 2390, climb_meters: 42.4, heart_rate: 142, max_heart_rate: 161, zones: [240, 1560, 480, 120, 0],
  load: 61.7, power: null, normalized_power: null, sets: null, reps: null,
};

export const OLD_RIDE: Activity = {
  id: 9, type_key: 'cycling', group: 'bike', started_local: '2019-06-02T09:05:00', seconds: 5400, meters: 41000,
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
  id, day, modality: 'run', group: 'run', kind: 'easy', minutes: 45, reps: 0, rep_minutes: 0,
  indoor: false, tags: [], state: 'planned', moved: false, activity: null, ...values,
});

export const THRESHOLD = session(12, '2026-12-20', { kind: 'threshold', minutes: 50, reps: 2, rep_minutes: 11 });

const seasonWeek = (start: string, values: Partial<SeasonWeek> = {}): SeasonWeek => ({
  start, phase: 'general', recovery: false, minutes: 240, race: false, made: false, ...values,
});

export const PLAN: Plan = {
  today: '2026-12-20',
  goal: { sport: 'running', format: 'half', day: '2027-01-10', name: 'Musterlauf', days_left: 21 },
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
    start: '2026-12-14', end: '2026-12-20', number: 1, phase: 'general', recovery: false, notes: ['scaled_to_history'],
    sessions: [
      session(10, '2026-12-17', { state: 'done', activity: RUN }),
      session(11, '2026-12-18', { state: 'missed', modality: 'bike', group: 'bike', kind: 'long', minutes: 90 }),
      THRESHOLD,
    ],
    minutes_planned: 185, minutes_done: 40, hard_in_a_row: false,
  },
  extra: [],
  can_make: true,
};

export const NO_PLAN: Plan = { ...PLAN, goal: null, has_profile: false, season: null, week: null, can_make: false };

export const DETAIL: SessionDetail = {
  ...THRESHOLD, week_start: '2026-12-14', phase: 'general', recovery: false,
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
  suggestion: { action: 'easier', session: THRESHOLD, minutes: 40, notes: ['feeling_low'] },
  hrv: { week_mean: 57.6, low: 52.2, high: 63.8, nights: 27, needed: 14, learning: false },
  days: TODAY.days.map(({ start }, index) => ({
    day: start, sleep_seconds: 25200 + index * 300, sleep_score: 80, hrv: 55 + index, resting_heart_rate: 50 - (index % 3),
    battery_low: 21, battery_high: 88, battery_last: 64,
  })),
};
