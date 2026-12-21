import { Route, Routes } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { render, text } from '../test/render';
import { OLD_RIDE, RUN_DETAIL } from '../test/training';
import type { Activity } from '../lib/types';
import { ActivityPage } from './ActivityPage';

const page = (activity: Activity, at = `/activities/${activity.id}`) =>
  render(<Routes><Route path="/activities/:id" element={<ActivityPage />} /></Routes>, [[['training', 'activity', activity.id], activity]], { at });

describe('ActivityPage', () => {
  it('shows what Garmin measured and the time in the zones', () => {
    const shown = text(page(RUN_DETAIL));
    expect(shown).toContain('Laufen Donnerstag, 17. Dezember 2026 · 17:42 · von Garmin');
    expect(shown).toContain('Dauer 40:00');
    expect(shown).toContain('Tempo 5:37 /km');
    expect(shown).toContain('Höhenmeter 42 m');
    expect(shown).toContain('Belastung 62');
    expect(shown).toContain('Zone 2 26:00');
    expect(shown).toContain('Zone 5 0:00');
    // Ten seconds of standing are not worth a reading of their own
    expect(shown).not.toContain('In Bewegung');
    expect(shown).not.toContain('keine Werte');
  });

  it('says openly what an old session lacks', () => {
    const html = page(OLD_RIDE);
    expect(text(html)).toContain('Dazu hat Garmin keine Werte: Puls im Schnitt, Belastung, Leistung im Schnitt.');
    expect(text(html)).toContain('keine Pulszonen');
    expect(text(html)).toContain('In Bewegung 1:23:20');
    expect(html).not.toContain('class="zones"');
  });

  it('expects neither distance nor power of a strength session', () => {
    const strength: Activity = { ...OLD_RIDE, type_key: 'strength_training', group: 'strength', meters: null, heart_rate: 98, max_heart_rate: 130, load: 12, sets: 14, reps: 122 };
    const shown = text(page(strength));
    expect(shown).toContain('Sätze 14');
    expect(shown).not.toContain('keine Werte');
    expect(shown).not.toContain('Geschwindigkeit');
  });
});
