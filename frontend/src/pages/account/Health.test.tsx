import { describe, expect, it } from 'vitest';
import { CHALLENGES_KEY } from '../../hooks/useChallenges';
import { HEALTH_KEY } from '../../hooks/useHealth';
import { render, text } from '../../test/render';
import { CHALLENGES, HEALTH, ILLNESS, INJURY, PERIOD, VACATION } from '../../test/training';
import type { Health } from '../../lib/types';
import { ChallengeChoice } from './Challenges';
import { CycleSwitch, HealthEntries } from './HealthEntries';

const cache = (health: Partial<Health>): [readonly unknown[], unknown][] => [[HEALTH_KEY, { ...HEALTH, ...health }], [[...CHALLENGES_KEY, 'de'], CHALLENGES]];

describe('what was entered', () => {
  it('lists illnesses and injuries, but leaves the periods to their own sheet', () => {
    const shown = text(render(<HealthEntries show={() => {}} />, cache({ entries: [ILLNESS, INJURY, VACATION, PERIOD] })));
    expect(shown).toContain('seit 19.12.2026');
    expect(shown).toContain('Verletzung, Knie seit 16.12.2026');
    expect(shown).toContain('Urlaub 18.12.2026 – 31.12.2026');
    expect(shown).toContain('Ich habe Urlaub');
    expect(shown).not.toContain('Periode');
    expect(shown).not.toContain('Ich bin krank');
  });

  it('says so when an entry cannot be read any more', () => {
    expect(text(render(<HealthEntries show={() => {}} />, cache({ unreadable: 1 })))).toContain('weil der Schlüssel des Servers gewechselt hat');
  });

  it('shows periods only while they are switched on', () => {
    expect(text(render(<CycleSwitch show={() => {}} />, cache({ entries: [PERIOD] })))).not.toContain('28.11.2026');
    expect(text(render(<CycleSwitch show={() => {}} />, cache({ cycle: true, entries: [PERIOD] })))).toContain('28.11.2026 – 02.12.2026');
  });
});

describe('the challenges', () => {
  it('are switched off one by one, and the own ones can be deleted', () => {
    const html = render(<ChallengeChoice />, cache({}));
    expect(html.match(/type="checkbox"/g)).toHaveLength(3);
    expect(html.match(/checked=""/g)).toHaveLength(2);
    expect(text(html)).toContain('Treppe statt Lift Alltag Löschen');
    expect(text(html)).toContain('Zu jeder Mahlzeit ein Glas Wasser · 3-mal am Tag');
  });
});
