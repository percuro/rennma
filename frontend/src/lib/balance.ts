/** The balance of the day in words: what is suggested, why, and what was made of it. */

import type { Messages } from '../i18n';
import { addDays } from './dates';
import type { Format } from './format';
import { modalityName, sessionName } from './plan';
import { hours } from './training';
import type { Advice, Balance, Challenge, EntryWrite, HealthEntry, HealthNow, Modality, Morning, PlannedSession, Recovery, Rule, SessionAdvice, SessionAction } from './types';

export const sportName = (modality: Modality, t: Messages): string => modalityName({ modality }, t);

/** The reasons as sentences; codes without one are details of the rules, which stand under "Why". */
export const noteTexts = (notes: string[], t: Messages): string[] => [...new Set(notes.map((note) => t.balance.notes[note]).filter(Boolean))];

type Suggested = Pick<SessionAdvice, 'action' | 'minutes' | 'modality' | 'notes'> | NonNullable<Recovery['suggestion']>;

/** "Heute besser 0:45 h locker."; null for a race the rules only have something to say about: the decision is the person's */
export function suggestionText({ action, minutes, modality, notes }: Suggested, t: Messages): string | null {
  const s = t.balance.suggest;
  const time = hours((minutes ?? 0) * 60);
  if (action === 'easier') return s.easier(time);
  if (action === 'replace') return s.replace(time, modality ? sportName(modality, t) : '');
  if (action === 'rest') return s.rest;
  return notes.some((note) => note.startsWith('race_')) ? null : s.keep;
}

/** The button that does what is suggested */
export const RECOMMENDED: Record<SessionAdvice['action'], SessionAction> = { keep: 'keep', easier: 'easier', replace: 'replace', rest: 'skip' };

/** "Leichter gemacht. Vorher: Laufen Schwelle, 1:00 h." */
export function adaptationText(session: PlannedSession, t: Messages, f: Format): string | null {
  const { adaptation } = session;
  if (!adaptation) return null;
  const a = t.balance.adapted;
  const { modality, kind, minutes, day } = adaptation;
  const before = `${sessionName({ ...session, modality, kind, reps: 0, rep_minutes: 0, indoor: session.indoor && modality === session.modality }, t)}, ${hours(minutes * 60)} h`;
  switch (adaptation.action) {
    case 'easier': return a.easier(before);
    case 'replaced': return a.replaced(before);
    case 'moved': return a.moved(f.short(day));
    case 'skipped': return a.skipped;
    case 'kept': return a.kept;
  }
}

/** "Rad, 40 bis 60 Minuten, Puls unter 145"; the effort where no heart rate is known. */
export function adviceText(advice: Advice, t: Messages): string {
  const a = t.balance.advice;
  const { minutes_from: least, minutes_to: most, heart_rate_from: low, heart_rate_to: high, effort_from: from, effort_to: to } = advice;
  const pulse = low !== null && high !== null ? a.between(low, high) : high !== null ? a.below(high) : low !== null ? a.above(low) : null;
  const effort = from !== null && to !== null ? a.effort(from, to) : null;
  return [
    advice.modality && sportName(advice.modality, t),
    most !== null && a.minutes(least ?? most, most),
    pulse ?? effort,
  ].filter(Boolean).join(', ');
}

/** "Verletzt seit 4 Tagen: Knie", "Krank seit heute, stark", "Urlaub bis So 3.1."; one that is still to come with its days */
export function entryStatus(entry: HealthEntry, t: Messages, f: Format): string {
  const h = t.health;
  if (entry.kind === 'vacation') return entry.running ? h.vacationUntil(f.short(entry.end!)) : h.vacationOn(f.range(entry.start, entry.end!));
  if (entry.kind === 'illness') return `${h.illFor(entry.days)}, ${h.severities[entry.severity ?? 'mild'].name.toLowerCase()}`;
  return [h.injuredFor(entry.days), entry.body_part && h.parts[entry.body_part]].filter(Boolean).join(': ');
}

/** "Dort geht: Laufen, Kraft." */
export const vacationText = ({ possible }: HealthEntry, t: Messages): string =>
  possible.length > 0 ? t.health.vacationSports(possible.map((modality) => sportName(modality, t)).join(', ')) : t.health.vacationPause;

/** "Laufen geht nicht, Rad nur locker" */
export const limitsText = (sports: { modality: Modality; level: 'no' | 'easy' | 'free' }[], t: Messages): string =>
  sports.map(({ modality, level }) => `${sportName(modality, t)} ${t.health.levels[level]}`).join(', ');

/** What still holds after an illness or an injury: easy days, sports that come back in stages */
export function afterwards(health: HealthNow, t: Messages, f: Format): string[] {
  const h = t.health;
  return [
    ...(health.easy_until && !health.ill ? [h.easyUntil(f.short(health.easy_until))] : []),
    ...health.sports.filter((sport) => sport.returning && sport.until).map((sport) => (sport.short ? h.returningShort : h.returning)(sportName(sport.modality, t), f.short(sport.until!))),
  ];
}

export const ENTRY_NAME = { illness: 'illness', injury: 'injury', vacation: 'vacation', period: 'periodName' } as const;

/** In a list: "Krankheit, stark"; "Verletzung, Knie" */
export function entryName(entry: HealthEntry, t: Messages): string {
  const h = t.health;
  const more = entry.kind === 'illness' ? h.severities[entry.severity ?? 'mild'].name.toLowerCase() : entry.body_part && h.parts[entry.body_part];
  return [h[ENTRY_NAME[entry.kind]], more].filter(Boolean).join(', ');
}

/** The same entry, over since that day; for the one tap "well again" or "back again" */
export function endedOn(entry: HealthEntry, day: string): EntryWrite {
  if (entry.kind === 'vacation') return { kind: 'vacation', start: entry.start, end: addDays(day, -1), possible: entry.possible };
  return entry.kind === 'injury'
    ? { kind: 'injury', start: entry.start, well_on: day, body_part: entry.body_part, sports: entry.sports }
    : { kind: 'illness', start: entry.start, well_on: day, severity: entry.severity ?? 'mild' };
}

/** "6.200 von 9.000 Schritten"; null while Garmin has no value, or when there is nothing to measure */
export function progressText({ measure, value, target }: Challenge, t: Messages, f: Format): string | null {
  if (measure === null || value === null || target === null) return null;
  const say = measure === 'sleep' ? hours : f.number;
  return t.balance.challenge.progress[measure](say(value), say(target));
}

/** How far one is with a challenge done by hand: ticked, or counted */
export type Track = { done: boolean } | { count: number };

/** The balance as it will be once the server knows: a tap is to be seen at once */
export function tracked(balance: Balance, change: Track): Balance {
  const { chosen } = balance.challenge;
  if (!chosen) return balance;
  const progress = 'count' in change ? { value: change.count, done: change.count >= (chosen.target ?? 1) } : { done: change.done };
  return { ...balance, challenge: { ...balance.challenge, chosen: { ...chosen, ...progress } } };
}

/** What is still to be decided: how many sessions a vacation concerns, and the one that comes first. */
export function toDecide(sessions: SessionAdvice[]): { away: number; first: SessionAdvice | undefined } {
  const open = sessions.filter((one) => one.options.length > 0 && one.action !== 'keep');
  const away = open.filter((one) => one.notes.includes('away')).length;
  // From two on there is one tap for all of them, and that comes first
  return { away, first: away > 1 ? undefined : open[0] };
}

/** Whether the morning has something to say about training: without a plan only once the impression was given or skipped. */
export const hasTraining = ({ asks_feeling: asks, has_plan: planned, advice }: Morning): boolean => planned || (!asks && advice !== null);

/** What stands behind the suggestions for today, and behind how the day is read. */
export const morningRules = (morning: Morning): Rule[] =>
  [...morning.sessions.flatMap((one) => one.why), ...(morning.advice?.why ?? []), ...morning.why];
