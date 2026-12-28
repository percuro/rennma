import { describe, expect, it } from 'vitest';
import { GARMIN_KEY } from '../hooks/useGarmin';
import { render, text } from '../test/render';
import { GARMIN, NOT_CONNECTED } from '../test/training';
import type { Garmin } from '../lib/types';
import { GarminNotice } from './GarminNotice';

const notice = (garmin: Partial<Garmin> = {}) => render(<GarminNotice />, [[GARMIN_KEY, { ...GARMIN, ...garmin }]]);

describe('GarminNotice', () => {
  it('explains the key on the first visit', () => {
    const html = notice(NOT_CONNECTED);
    expect(text(html)).toContain('Verbinde deine Uhr');
    expect(html).toContain('href="/profile?open=garmin"');
  });

  it('says that what is here stays without a key', () => {
    expect(text(notice({ ...NOT_CONNECTED, activities: 26 }))).toContain('26 Aktivitäten sind noch hier');
  });

  it('warns before the key ends, and says when it has', () => {
    expect(text(notice({ expires_soon: true, days_left: 12 }))).toContain('läuft in 12 Tagen ab');
    expect(text(notice({ expires_soon: true, days_left: 1 }))).toContain('läuft morgen ab');
    expect(text(notice({ state: 'expired' }))).toContain('ist abgelaufen');
    expect(text(notice({ state: 'refused', error: 'garmin_key_refused' }))).toContain('nimmt deinen Schlüssel nicht mehr an');
    expect(text(notice())).not.toContain('Erneuern');
  });
});
