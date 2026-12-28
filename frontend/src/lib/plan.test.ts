import { describe, expect, it } from 'vitest';
import { de } from '../i18n/de';
import { en } from '../i18n/en';
import { pace, readPace, sessionName, weekNotes } from './plan';

const run = { modality: 'run', kind: 'easy', name: null, reps: 0, rep_minutes: 0, indoor: false } as const;

describe('the plan in words', () => {
  it('names a session by sport, place, kind and repetitions', () => {
    expect(sessionName(run, de)).toBe('Laufen locker');
    expect(sessionName({ ...run, modality: 'bike', kind: 'intervals', reps: 5, rep_minutes: 4, indoor: true }, de)).toBe('Rad indoor Intervalle, 5 × 4 min');
    expect(sessionName({ ...run, modality: 'strength', kind: 'strength' }, en)).toBe('Strength');
  });

  it('reads and writes a pace', () => {
    expect(pace(285)).toBe('4:45');
    expect(pace(null)).toBe('');
    expect(readPace('4:45')).toBe(285);
    expect(readPace(' 1.52 ')).toBe(112);
    expect(readPace('')).toBeNull();
    for (const wrong of ['4', '4:75', 'schnell']) expect(readPace(wrong)).toBeNaN();
  });

  it('turns only the notes that help into sentences', () => {
    const notes = weekNotes(['scaled_to_history', 'left_out:run:1', 'substituted', 'specific_unavailable:bike', 'scaled_to_history'], de);
    expect(notes).toHaveLength(2);
    expect(notes[1]).toContain('Rad');
    expect(weekNotes(['vacation'], de)[0]).toContain('hast du Urlaub');
  });
});
