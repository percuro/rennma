/** The training plan in words: what a session is called, how a pace is typed. */

import type { Messages } from '../i18n';
import type { Block, Modality, PlannedSession, Suggestion } from './types';

export const MODALITIES: Modality[] = ['run', 'trail', 'bike', 'swim', 'xc_skate', 'xc_classic', 'strength'];

type Named = Pick<PlannedSession, 'modality' | 'kind' | 'name' | 'reps' | 'rep_minutes' | 'indoor'>;

export const modalityName = ({ modality }: Pick<Named, 'modality'>, t: Messages): string => t.plan.modalities[modality] ?? modality;

/** "Laufen", "Rad indoor"; a race by its name */
export function sessionSport(session: Named, t: Messages): string {
  if (session.kind === 'race' && session.name) return session.name;
  return `${modalityName(session, t)}${session.indoor ? ` ${t.plan.indoor}` : ''}`;
}

/** "locker", "Schwelle, 3 × 10 min"; null for strength, which has no kinds */
export function sessionKind(session: Named, t: Messages): string | null {
  if (session.kind === 'strength') return null;
  const kind = t.plan.kinds[session.kind];
  return session.reps ? `${kind}, ${session.reps} × ${session.rep_minutes} min` : kind;
}

/** "Laufen locker" */
export function sessionName(session: Named, t: Messages): string {
  if (session.kind === 'race') return sessionSport(session, t);
  return [sessionSport(session, t), sessionKind(session, t)].filter(Boolean).join(' ');
}

/** 285 → "4:45" */
export function pace(seconds: number | null): string {
  return seconds === null ? '' : `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

/** "4:45" → 285; null when it is empty, NaN when it is no time */
export function readPace(value: string): number | null {
  if (!value.trim()) return null;
  const match = /^(\d{1,2})[:.](\d{2})$/.exec(value.trim());
  return match && Number(match[2]) < 60 ? Number(match[1]) * 60 + Number(match[2]) : NaN;
}

/** Why the app chose or suggests a focus, in a sentence; null when the person chose it */
export function focusReason({ reason, numbers }: Pick<Block | Suggestion, 'reason' | 'numbers'>, t: Messages): string | null {
  return (reason && t.plan.reasons[reason]?.(numbers)) || null;
}

/** "Halbmarathon" */
export const formatName = (sport: string, format: string, t: Messages): string => t.plan.setup.formats[`${sport}.${format}`] ?? format;

/** "Laufen, Halbmarathon"; only the sport when the name of the race says the rest already */
export function raceKind({ sport, format, name }: { sport: string; format: string; name: string }, t: Messages): string {
  const kind = formatName(sport, format, t);
  return [t.plan.setup.sports[sport] ?? sport, kind !== name && kind].filter(Boolean).join(', ');
}

/** What the planner noted about a week, as far as it helps to know; the rest are details of its work. */
export function weekNotes(notes: string[], t: Messages): string[] {
  const n = t.plan.notes;
  const found = notes.map((note) => {
    const [code, what] = note.split(':');
    const sport = t.plan.modalities[what as Modality] ?? t.plan.disciplines[what] ?? what;
    switch (code) {
      case 'scaled_to_history': return n.scaled;
      case 'run_history_unknown': return n.runUnknown;
      case 'specific_unavailable': return n.unavailable(sport);
      case 'dropped': return n.dropped(sport);
      case 'min_not_met': return n.minNotMet(sport);
      case 'sport_blocked': return n.blocked(sport);
      case 'vacation': return n.vacation;
      case 'side_race_before': return n.raceBefore;
      case 'side_race_after': return n.raceAfter;
      default: return null;
    }
  });
  return [...new Set(found.filter((note): note is string => note !== null))];
}
