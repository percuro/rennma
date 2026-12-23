import { describe, expect, it } from 'vitest';
import { TRAINING_KEY } from '../hooks/useTraining';
import { render, text } from '../test/render';
import type { Workout } from '../lib/types';
import { GalaxyPage } from './GalaxyPage';

const workout = (id: number, more: Partial<Workout> = {}): Workout => ({ id, date: '2026-12-18', sport: 'run', minutes: 52, km: 9.6, intensity: 2, load: 81, ...more });
const page = (workouts: Workout[]) => render(<GalaxyPage />, [[[...TRAINING_KEY, 'workouts'], { today: '2026-12-20', workouts }]], { at: '/history/galaxy' });

// Nothing draws here: this is what a device without WebGL shows, and what the list button shows on others
describe('GalaxyPage', () => {
  it('lists the workouts, the newest first, each with the way to its page', () => {
    const html = page([workout(7, { date: '2024-06-02', sport: 'strength', km: null, intensity: null }), workout(8)]);
    expect(text(html)).toMatch(/Laufen, mittel 18\.12\.2026 · 0:52 h · 9,6 km.*Kraft, ohne Puls 02\.06\.2024 · 0:52 h/);
    expect(html).toMatch(/href="\/activities\/8".*href="\/activities\/7"/s);
  });

  it('offers only the sports and years there are', () => {
    const both = text(page([workout(7, { date: '2024-06-02', sport: 'bike' }), workout(8)]));
    expect(both).toContain('Alle Sportarten Rad Laufen Alle Jahre 2026 2024');
    expect(text(page([workout(8)]))).not.toContain('Alle Sportarten');
  });

  it('is an ordinary page with one next step while there is none', () => {
    const html = page([]);
    expect(text(html)).toContain('Mit dem ersten geht hier der erste Stern auf.');
    expect(html).toContain('href="/history"');
    expect(html).not.toContain('class="galaxy"');
  });
});
