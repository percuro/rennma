import { describe, expect, it } from 'vitest';
import { GARMIN_KEY } from '../hooks/useGarmin';
import { render, text } from '../test/render';
import { GARMIN, HISTORY, RUN } from '../test/training';
import type { History } from '../lib/types';
import { HistoryPage } from './HistoryPage';

const list = (next: string | null) => ({ pages: [{ activities: [RUN], next_before: next }], pageParams: [null] });
const page = (history: Partial<History> = {}, { span = '4w', next = null as string | null } = {}) =>
  render(
    <HistoryPage />,
    [[GARMIN_KEY, GARMIN], [['training', 'history', span], { ...HISTORY, ...history }], [['training', 'activities'], list(next)]],
    { at: span === '4w' ? '/history' : `/history?span=${span}` },
  );

describe('HistoryPage', () => {
  it('sums the period up and splits it by sport', () => {
    const shown = text(page());
    expect(shown).toContain('Trainingszeit 8:20 h');
    expect(shown).toContain('Distanz 52,0 km');
    expect(shown).toContain('Laufen 4 Einheiten · 21,0 km 4:05 h');
    expect(shown).toContain('Sonstiges 1 Einheit 1:10 h');
    expect(shown).toContain('Woche 14.–20. Dezember: Rad 1:15 h, Laufen 4:05 h');
    expect(shown).toContain('KW 51');
  });

  it('puts the numbers of twelve columns into a table', () => {
    const buckets = Array.from({ length: 12 }, (_, i) => {
      const month = `2026-${String(i + 1).padStart(2, '0')}`;
      return { start: `${month}-01`, end: `${month}-28`, seconds: 3600 * i, parts: [] };
    });
    const html = page({ span: 'year', unit: 'month', buckets }, { span: 'year' });
    expect(html).toMatch(/aria-pressed="true"[^>]*>Jahr/);
    expect(text(html)).toContain('Stunden je Monat');
    expect(text(html)).toContain('Als Tabelle Monat Trainingszeit Dezember 2026 11:00');
    expect(page()).not.toContain('<table>');
  });

  it('falls back to four weeks when the address names something else', () => {
    const html = render(<HistoryPage />, [[GARMIN_KEY, GARMIN], [['training', 'history', '4w'], HISTORY], [['training', 'activities'], list(null)]], { at: '/history?span=99' });
    expect(html).toMatch(/aria-pressed="true"[^>]*>4 Wochen/);
  });

  it('says when a period is empty', () => {
    expect(text(page({ count: 0, buckets: [], groups: [] }))).toContain('keine Aktivitäten');
  });

  it('offers older activities only when there are any', () => {
    expect(text(page({}, { next: 'abc' }))).toContain('Ältere laden');
    expect(text(page())).not.toContain('Ältere laden');
    expect(page()).toContain('href="/activities/7"');
  });
});
