/** The training plan in words: what a session is called, how a pace is typed. */

import type { Messages } from '../i18n';
import type { Modality, PlannedSession } from './types';

export const MODALITIES: Modality[] = ['run', 'trail', 'bike', 'swim', 'xc_skate', 'xc_classic', 'strength'];

type Named = Pick<PlannedSession, 'modality' | 'kind' | 'reps' | 'rep_minutes' | 'indoor'>;

/** "Laufen", "Rad indoor" */
export function sessionSport(session: Named, t: Messages): string {
  return `${t.plan.modalities[session.modality] ?? session.modality}${session.indoor ? ` ${t.plan.indoor}` : ''}`;
}

/** "locker", "Schwelle, 3 × 10 min"; null for strength, which has no kinds */
export function sessionKind(session: Named, t: Messages): string | null {
  if (session.kind === 'strength') return null;
  const kind = t.plan.kinds[session.kind];
  return session.reps ? `${kind}, ${session.reps} × ${session.rep_minutes} min` : kind;
}

/** "Laufen locker" */
export function sessionName(session: Named, t: Messages): string {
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
      default: return null;
    }
  });
  return [...new Set(found.filter((note): note is string => note !== null))];
}
