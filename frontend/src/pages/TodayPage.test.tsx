import { describe, expect, it } from 'vitest';
import { BALANCE_KEY } from '../hooks/useBalance';
import { GARMIN_KEY } from '../hooks/useGarmin';
import { PLAN_KEY } from '../hooks/usePlan';
import { render, text } from '../test/render';
import { BALANCE, GARMIN, NO_PLAN, NOT_CONNECTED, PLAN, TODAY } from '../test/training';
import type { Garmin, Plan, Today } from '../lib/types';
import { TodayPage } from './TodayPage';

const page = (garmin: Partial<Garmin> = {}, today: Partial<Today> = {}, plan: Plan = NO_PLAN) =>
  render(<TodayPage />, [
    [GARMIN_KEY, { ...GARMIN, ...garmin }], [['training', 'today'], { ...TODAY, ...today }],
    [[...PLAN_KEY, 'week', 'now'], plan], [[...BALANCE_KEY, 'de'], BALANCE],
  ]);

describe('TodayPage', () => {
  it('shows the running week, the load and the last session', () => {
    const shown = text(page());
    expect(shown).toContain('Woche 51 Sonntag, 20. Dezember');
    expect(shown).toContain('5:20 Stunden seit Montag');
    expect(shown).toContain('Donnerstag, 17. Dezember: Laufen 0:40 h, Kraft 0:20 h');
    expect(shown).toContain('Freitag, 18. Dezember: nichts');
    expect(shown).toContain('So viel wie sonst Letzte sieben Tage 376, sonst etwa 340 je Woche.');
    expect(shown).toContain('7,1 km');
  });

  it('says when Garmin has no load for a week instead of calling it zero', () => {
    expect(text(page())).toContain('9.–15. November: keine Belastung bekannt');
    expect(text(page({}, { load: null, weeks: TODAY.weeks.map((week) => ({ ...week, load: null })) }))).toContain('hat Garmin keine Belastung');
  });

  it('does not judge the load while there is nothing to compare it with', () => {
    const shown = text(page({}, { load: { week: 120, usual: null, trend: null } }));
    expect(shown).toContain('120 in den letzten sieben Tagen Noch zu wenig');
    expect(shown).not.toContain('wie sonst');
  });

  it('starts with the training of the day, then its balance, the goal, the volume and the load', () => {
    const shown = text(page({}, {}, PLAN));
    const order = ['Dein Training heute', 'Morgenbilanz', 'Challenge des Tages', 'Musterlauf', 'von 3:05 geplanten', 'So viel wie sonst'].map((words) => shown.indexOf(words));
    expect(order).toEqual([...order].sort((a, b) => a - b));
    expect(order[0]).toBeGreaterThan(0);
    expect(page({}, {}, PLAN).match(/class="tile[ "]/g)).toHaveLength(2);
  });

  it('names in the legend only what was done', () => {
    const legend = (html: string) => text(html.split('class="legend"')[1].split('</ul>')[0]);
    expect(legend(page())).toContain('Schwimmen Rad Laufen Kraft Sonstiges');
    expect(legend(page({}, { days: TODAY.days.slice(0, 1) }))).not.toContain('Rad');
  });

  it('leaves the empty panes out on the first visit, and keeps showing what is here without a key', () => {
    const html = page(NOT_CONNECTED, { last: null });
    expect(html).not.toContain('class="tiles"');
    expect(html).not.toContain('Morgenbilanz');
    expect(page({ ...NOT_CONNECTED, activities: 26 })).toContain('class="tiles"');
  });

  it('says how current the numbers are', () => {
    expect(text(page())).toContain('Garmin · abgeglichen 06:12');
    expect(text(page({ busy: true }))).toContain('wird abgeglichen');
    expect(text(page({ busy: true, importing: true }))).toContain('Import läuft: 26 Aktivitäten bis zurück zum 23.11.2026');
    expect(text(page({ error: 'garmin_unavailable' }))).toContain('Garmin antwortet gerade nicht');
  });
});
