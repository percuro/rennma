import type { Activity, ActivityRow, Bucket, Garmin, History, Today } from '../lib/types';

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
