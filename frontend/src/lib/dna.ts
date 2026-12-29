/** The training DNA in numbers: where its strands run, how big a day is on them, and the weeks beside them. */
import type { Rung } from './types';
import { mondayOf, weekdayIndex } from './dates';

/**
 * Where a strand is at a moment `at` (in days from the first one shown): `across` from -1 to 1, `depth`
 * from -1 (behind) to 1 (in front). Half a turn a week, crossing where a Monday begins. The other
 * strand is always opposite. The twist is form only: no value goes into it.
 */
export function turn(at: number, days: Rung[]): { across: number; depth: number } {
  const angle = (Math.PI * (at + (days.length ? weekdayIndex(days[0].day) : 0))) / 7;
  return { across: Math.sin(angle), depth: Math.cos(angle) };
}

/** Radius from 0 to 1, so that the area stands for the load: the hardest day shown is 1. */
export const loadSize = (load: number, most: number) => (most > 0 ? Math.sqrt(load / most) : 0);

/** The same for the recovery: the middle of one's range is half the area, two ranges above it all of it. */
export const recoverySize = (place: number) => Math.sqrt((Math.max(-2, Math.min(2, place)) + 2) / 4);

export type Standing = 'below' | 'within' | 'above';
export const standing = (place: number): Standing => (place < -1 ? 'below' : place > 1 ? 'above' : 'within');

export interface DnaWeek {
  /** Its Monday, also where the days shown begin later */
  start: string;
  /** Where its first day is among the days shown */
  from: number;
  days: Rung[];
  /** null: nothing is known for any of its days */
  load: number | null;
  /** The last mean of a week that there is: it already covers seven nights */
  place: number | null;
}

const sum = (days: Rung[]): number | null => {
  const known = days.flatMap((rung) => (rung.load === null ? [] : [rung.load]));
  return known.length ? known.reduce((total, load) => total + load, 0) : null;
};
const lastPlace = (days: Rung[]) => days.reduce<number | null>((last, rung) => rung.hrv_place ?? last, null);

export function weeksOf(days: Rung[]): DnaWeek[] {
  const weeks: DnaWeek[] = [];
  days.forEach((rung, index) => {
    const start = mondayOf(rung.day);
    if (weeks.at(-1)?.start !== start) weeks.push({ start, from: index, days: [], load: null, place: null });
    weeks.at(-1)!.days.push(rung);
  });
  return weeks.map((week) => ({ ...week, load: sum(week.days), place: lastPlace(week.days) }));
}

export type LoadTrend = 'more' | 'usual' | 'less';

/**
 * The last seven days against the ones before them (as a week), and where the HRV stands. Only what is known.
 * As long as nothing was trained today, the load is that of the seven days up to yesterday: Today says the
 * same (backend: history_service.py, `_load`).
 */
export function summary(days: Rung[]): { load: LoadTrend | null; week: number | null; usual: number | null; recovery: Standing | null } {
  const over = days.at(-1)?.load === 0 ? days.slice(0, -1) : days;
  const recent = over.slice(-7);
  const before = over.slice(0, -7).filter((rung) => rung.load !== null);
  const week = sum(recent);
  // Less than two weeks say nothing about what is usual
  const usual = before.length >= 14 ? ((sum(before) ?? 0) / before.length) * 7 : null;
  const place = lastPlace(days.slice(-7));
  return {
    week,
    usual: usual === null ? null : Math.round(usual),
    load: week === null || !usual ? null : week > usual * 1.15 ? 'more' : week < usual * 0.85 ? 'less' : 'usual',
    recovery: place === null ? null : standing(place),
  };
}
