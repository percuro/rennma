import { describe, expect, it } from 'vitest';
import { FeedbackProvider } from '../components/Feedback';
import { GARMIN_KEY } from '../hooks/useGarmin';
import { render, text } from '../test/render';
import { GARMIN, NOT_CONNECTED } from '../test/training';
import type { Garmin } from '../lib/types';
import { GarminSection } from './GarminSection';

const section = (garmin: Partial<Garmin>) => render(<FeedbackProvider><GarminSection /></FeedbackProvider>, [[GARMIN_KEY, { ...GARMIN, ...garmin }]]);

describe('GarminSection', () => {
  it('asks for the key and its last day, at most a year ahead', () => {
    const html = section(NOT_CONNECTED);
    expect(html).toMatch(/type="password"[^>]*autoComplete="off"/i);
    expect(html).toContain('min="2026-12-20"');
    expect(html).toContain('max="2027-12-21"');
    expect(html).not.toContain('Entfernen');
  });

  it('shows only the end of a stored key and when it ends', () => {
    const html = section({});
    expect(text(html)).toContain('Schlüssel endet auf …x7Qz, gültig bis 01.10.2027.');
    expect(text(html)).toContain('verbunden');
    expect(html).not.toContain('type="password"');
  });

  it('says what is wrong with a key', () => {
    expect(text(section({ state: 'expired' }))).toContain('ist abgelaufen');
    expect(text(section({ state: 'refused', error: 'garmin_key_unreadable' }))).toContain('nicht mehr lesbar');
    expect(text(section({ expires_soon: true, days_left: 0 }))).toContain('läuft heute ab');
    expect(text(section({ state: 'refused' }))).not.toContain('Jetzt abgleichen');
  });
});
