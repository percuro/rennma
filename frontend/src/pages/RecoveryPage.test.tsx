import { describe, expect, it } from 'vitest';
import { GARMIN_KEY } from '../hooks/useGarmin';
import { RECOVERY_KEY } from '../hooks/useRecovery';
import { render, text } from '../test/render';
import { GARMIN, NOT_CONNECTED, RECOVERY } from '../test/training';
import type { DayValues, Garmin, Recovery } from '../lib/types';
import { RecoveryPage } from './RecoveryPage';

const page = (values: Partial<Recovery> = {}, garmin: Garmin = GARMIN) =>
  render(<RecoveryPage />, [[GARMIN_KEY, garmin], [RECOVERY_KEY, { ...RECOVERY, ...values }]]);
const without = (...names: (keyof DayValues)[]) => RECOVERY.days.map((day) => ({ ...day, ...Object.fromEntries(names.map((name) => [name, null])) }));

describe('RecoveryPage', () => {
  it('says how ready one is, what that rests on and what does not count', () => {
    const shown = text(page());
    expect(shown).toContain('Heute besser locker');
    expect(shown).toContain('Beruht auf deinem Eindruck und deiner HRV der letzten sieben Nächte.');
    expect(shown).toContain('Statt der harten Einheit: 0:40 h locker. Geplant ist Laufen Schwelle');
    expect(shown).toContain('Der Plan ändert sich nie von selbst');
    expect(shown).toContain('stehen zur Orientierung da und gehen nicht ein');
  });

  it('asks as long as nothing is known', () => {
    const shown = text(page({ readiness: { level: null, feeling: null, based_on: [] }, suggestion: null }));
    expect(shown).toContain('Noch offen');
    expect(shown).not.toContain('Geplant ist');
  });

  it('shows the four values with their numbers as text', () => {
    const shown = text(page());
    expect(shown).toContain('7:30 Stunden letzte Nacht · Schlafwert 80');
    expect(shown).toContain('Donnerstag, 17. Dezember: 7:15 h');
    expect(shown).toContain('58 ms im Schnitt der Woche Üblich sind 52 bis 64.');
    expect(shown).toContain('50 Schläge pro Minute heute');
    expect(shown).toContain('64 von 100 beim letzten Abgleich · zwischen 21 und 88');
  });

  it('has a sentence for every value that is missing, never a zero', () => {
    const none = { week_mean: null, low: null, high: null, nights: 0, needed: 14, learning: false };
    const shown = text(page({ hrv: none, days: without('sleep_seconds', 'hrv', 'resting_heart_rate', 'battery_last') }));
    expect(shown.match(/keine Daten/g)).toHaveLength(4);
    expect(shown).toContain('Garmin liefert diesen Wert nicht.');
  });

  it('tells learning from missing', () => {
    const few = { week_mean: 52, low: null, high: null, nights: 5, needed: 14, learning: true };
    expect(text(page({ hrv: few }))).toContain('Garmin lernt noch 5 von 14 Nächten für deinen üblichen Bereich. Zuletzt 61 ms.');
    expect(text(page({ hrv: { ...few, learning: false } }))).toContain('Noch zu wenige Nächte');
  });

  it('names the night when the last one is not there yet', () => {
    const days = RECOVERY.days.map((day, index) => (index === 6 ? { ...day, sleep_seconds: null } : day));
    expect(text(page({ days }))).toContain('Nacht auf Sa 19.12.');
  });

  it('works without a watch: the impression alone', () => {
    const html = page({ days: without('sleep_seconds', 'hrv', 'resting_heart_rate', 'battery_last') }, NOT_CONNECTED);
    expect(html).not.toContain('class="tiles"');
    expect(text(html)).toContain('Wie fühlst du dich?');
  });
});
