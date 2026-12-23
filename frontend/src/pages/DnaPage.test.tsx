import { describe, expect, it } from 'vitest';
import { RECOVERY_KEY } from '../hooks/useRecovery';
import { ALEX, render, text } from '../test/render';
import { DNA } from '../test/training';
import type { Dna } from '../lib/types';
import { DnaPage } from './DnaPage';

const page = (values: Partial<Dna> = {}) => render(<DnaPage />, [[[...RECOVERY_KEY, 'dna', '4w'], { ...DNA, ...values }]], { me: { ...ALEX, today: '2026-12-19' }, at: '/recovery/dna' });

describe('DnaPage', () => {
  it('says first in a sentence what the strands show', () => {
    expect(text(page())).toContain('Mehr Belastung als sonst. Deine HRV liegt unter dem Üblichen. Letzte sieben Tage: 720 nach Garmin, davor 357 je Woche.');
  });

  it('draws a bead for every day that is known, and nothing for the others', () => {
    const html = page();
    expect(html.match(/<circle class="load"/g)).toHaveLength(23);
    expect(html.match(/<circle class="rest"/g)).toHaveLength(4);
    expect(html.match(/<circle class="recovery low"/g)).toHaveLength(10);
  });

  it('names the values of the chosen day, at first today', () => {
    expect(text(page())).toMatch(/Samstag, 19\. Dezember Belastung 120 Laufen 1:00 h HRV 52 ms Woche unter üblich Schlaf 7:30 h Schlafwert 81/);
  });

  it('has the numbers as a table, with a dash where one is missing', () => {
    const shown = text(page());
    expect(shown).toContain('Als Tabelle');
    expect(shown).toContain('Mi 2.12. – – –');
  });

  it('says so when a strand or both are missing', () => {
    expect(text(page({ days: DNA.days.map((rung) => ({ ...rung, hrv: null, hrv_place: null })) }))).toContain('Für die Erholung fehlen noch Nächte mit HRV.');
    const nothing = page({ days: DNA.days.map((rung) => ({ ...rung, load: null, hrv_place: null })) });
    expect(text(nothing)).toContain('Noch gibt es weder Belastung noch HRV.');
    expect(nothing).not.toContain('role="slider"');
  });
});
