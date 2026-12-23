/** What the plan is made from, while it is edited: as the fields hold it, and as the server wants it. */

import { mondayOf, weekdayIndex } from '../../lib/dates';
import type { SetupChange, BlockChoice } from '../../hooks/usePlan';
import { MODALITIES, pace, readPace } from '../../lib/plan';
import type { Means, Modality, PlanSetup, Thresholds, TrainingProfile } from '../../lib/types';
import type { Messages } from '../../i18n';

export type Step = 'goal' | 'means' | 'time' | 'thresholds';
export const STEPS: Step[] = ['goal', 'means', 'time', 'thresholds'];

/** A means while it is edited: chosen or not, and its limits */
export interface MeansRow extends Means {
  on: boolean;
}

export interface Draft {
  /** Towards a race, or weeks without one */
  race: boolean;
  goal: { sport: string; format: string; day: string; name: string };
  block: BlockChoice;
  rows: MeansRow[];
  time: { hours_now: string; hours_peak: string; days: number[]; long_day: number };
  limits: { heart_rate: string; run_pace: string; swim_pace: string; power: string };
}

const FRESH: Pick<TrainingProfile, 'hours_now' | 'hours_peak' | 'days' | 'long_day'> = { hours_now: 4, hours_peak: 7, days: [1, 3, 5, 6], long_day: 6 };

const row = (modality: Modality): MeansRow => ({ modality, on: false, months: null, min_sessions: 0, max_sessions: null });

function rowsOf(profile: TrainingProfile | null): MeansRow[] {
  const chosen = profile?.means.map((means) => ({ ...means, on: true })) ?? [];
  return [...chosen, ...MODALITIES.filter((modality) => !chosen.some((means) => means.modality === modality)).map(row)];
}

/** From Friday on a new focus begins with the next week: what is left of this one is no week of training. */
export const usualStart = (today: string): BlockChoice['start'] => (weekdayIndex(today) >= 4 ? 'next_week' : 'this_week');

function blockOf(setup: PlanSetup, today: string): BlockChoice {
  const { block, suggestion } = setup;
  if (!block) return { sport: suggestion.sport, focus: suggestion.focus, weeks: suggestion.weeks, start: usualStart(today) };
  return {
    sport: block.sport,
    focus: block.focus,
    weeks: block.renews ? null : block.weeks,
    start: block.start > mondayOf(today) ? 'next_week' : 'this_week',
  };
}

export function draftOf(setup: PlanSetup, today: string): Draft {
  const { goal, profile } = setup;
  const { hours_now, hours_peak, days, long_day } = profile ?? FRESH;
  const known = profile?.thresholds;
  const sport = goal?.sport ?? setup.suggestion.sport;
  return {
    // Who has trained by a plan and has no goal now wants to go on; who is new most often has a race in mind
    race: goal !== null || (setup.block === null && profile === null),
    goal: { sport, format: goal?.format ?? setup.sports[sport][0], day: goal?.day ?? '', name: goal?.name ?? '' },
    block: blockOf(setup, today),
    rows: rowsOf(profile),
    time: { hours_now: String(hours_now), hours_peak: String(hours_peak), days, long_day },
    limits: {
      heart_rate: known?.heart_rate ? String(known.heart_rate) : '',
      run_pace: pace(known?.run_pace ?? null),
      swim_pace: pace(known?.swim_pace ?? null),
      power: known?.power ? String(known.power) : '',
    },
  };
}

const hoursIn = (value: string) => Number(value.replace(',', '.'));

/** What is wrong with a step, in words; null when nothing is */
export function problemOf(step: Step, draft: Draft, t: Messages): string | null {
  const p = t.plan.setup.problems;
  if (step === 'goal') return draft.race && !draft.goal.day ? p.day : null;
  if (step === 'time') {
    if (draft.time.days.length === 0) return p.days;
    return hoursIn(draft.time.hours_peak) >= hoursIn(draft.time.hours_now) ? null : p.hours;
  }
  if (step === 'thresholds') return [draft.limits.run_pace, draft.limits.swim_pace].some((value) => Number.isNaN(readPace(value))) ? p.pace : null;
  const means = draft.rows.filter((entry) => entry.on);
  if (!means.some((entry) => entry.modality !== 'strength')) return p.means;
  if (means.some((entry) => entry.months?.length === 0)) return p.months;
  return means.some((entry) => entry.max_sessions !== null && entry.max_sessions < entry.min_sessions) ? p.limits : null;
}

export function profileChange({ rows, time, limits }: Draft): SetupChange {
  const thresholds: Thresholds = {
    heart_rate: limits.heart_rate ? Number(limits.heart_rate) : null,
    run_pace: readPace(limits.run_pace),
    swim_pace: readPace(limits.swim_pace),
    power: limits.power ? Number(limits.power) : null,
  };
  const means = rows.filter((entry) => entry.on).map(({ modality, months, min_sessions, max_sessions }) => ({ modality, months, min_sessions, max_sessions }));
  return {
    what: 'profile',
    data: { hours_now: hoursIn(time.hours_now), hours_peak: hoursIn(time.hours_peak), days: time.days, long_day: time.long_day, means, thresholds },
  };
}

export const aimChange = (draft: Draft): SetupChange => (draft.race ? { what: 'goal', data: draft.goal } : { what: 'block', data: draft.block });
