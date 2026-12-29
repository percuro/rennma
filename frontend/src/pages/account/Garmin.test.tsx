import { describe, expect, it } from 'vitest';
import { FeedbackProvider } from '../../components/Feedback';
import { GARMIN_KEY } from '../../hooks/useGarmin';
import { render, text } from '../../test/render';
import { GARMIN, NOT_CONNECTED } from '../../test/training';
import type { Garmin } from '../../lib/types';
import { GarminDetails } from './Garmin';

const details = (change: Partial<Garmin>) => {
  const garmin = { ...GARMIN, ...change };
  return render(<FeedbackProvider><GarminDetails garmin={garmin} /></FeedbackProvider>, [[GARMIN_KEY, garmin]]);
};

describe('GarminDetails', () => {
  it('asks for the key and its last day, at most a year ahead', () => {
    const html = details(NOT_CONNECTED);
    expect(html).toMatch(/type="password"[^>]*autoComplete="off"/i);
    expect(html).toContain('min="2026-12-20"');
    expect(html).toContain('max="2027-12-21"');
    expect(html).not.toContain('Entfernen');
    // The steps to get there, and the day it ends from how long it is valid
    expect(html.match(/<li>/g)).toHaveLength(3);
    expect(text(html)).toContain('30 Tage 90 Tage 180 Tage 365 Tage');
  });

  it('shows only the end of a stored key and when it ends', () => {
    const html = details({});
    expect(text(html)).toContain('Schlüssel endet auf …x7Qz, gültig bis 01.10.2027.');
    expect(html).toContain('Ablaufdatum ändern');
    expect(html).not.toContain('type="password"');
  });

  it('says what is wrong with a key', () => {
    expect(text(details({ state: 'expired' }))).toContain('ist abgelaufen');
    expect(text(details({ state: 'refused', error: 'garmin_key_unreadable' }))).toContain('nicht mehr lesbar');
    expect(text(details({ expires_soon: true, days_left: 0 }))).toContain('läuft heute ab');
    expect(text(details({ state: 'refused' }))).not.toContain('Jetzt abgleichen');
    // Then the field for the new one is there at once
    expect(details({ state: 'expired' })).toContain('type="password"');
  });
});
