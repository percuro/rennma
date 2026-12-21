import { afterEach, describe, expect, it, vi } from 'vitest';
import { createFormat } from './format';

describe('createFormat', () => {
  afterEach(() => vi.unstubAllEnvs());

  it('formats calendar days per language, without the device time zone', () => {
    expect(createFormat('de').date('2026-12-01')).toBe('01.12.2026');
    expect(createFormat('en').date('2026-12-01T23:30:00')).toBe('01/12/2026');
    expect(createFormat('de').date(null)).toBe('–');
  });

  it('shows a moment from the server (UTC) in the device time zone', () => {
    vi.stubEnv('TZ', 'Europe/Vienna');
    expect(createFormat('de').moment('2026-12-01T07:00:00')).toBe('01.12.2026, 08:00');
    expect(createFormat('de').moment('2026-12-01T07:00:00Z')).toBe('01.12.2026, 08:00');
  });

  it('keeps the wall-clock time an app sent, whatever the device time zone', () => {
    vi.stubEnv('TZ', 'America/New_York');
    expect(createFormat('de').clock('2026-12-01T14:05:00')).toBe('14:05');
    expect(createFormat('de').clock('2026-12-01T07:30:00.000000')).toBe('07:30');
  });

  it('writes the time of today and the day of anything older', () => {
    vi.stubEnv('TZ', 'Europe/Vienna');
    const f = createFormat('de');
    expect(f.recent('2026-12-20T05:12:00', '2026-12-20')).toBe('06:12');
    // Still the 19th in UTC, already the 20th here
    expect(f.recent('2026-12-19T23:30:00', '2026-12-20')).toBe('00:30');
    expect(f.recent('2026-12-18T05:12:00', '2026-12-20')).toBe('18.12.2026, 06:12');
  });

  it('writes numbers and days of a list', () => {
    const f = createFormat('de');
    expect(f.number(48210)).toBe('48.210');
    expect(f.decimal(7.104, 1)).toBe('7,1');
    expect(f.day('2019-12-17T17:42:00')).toContain('2019');
    expect(f.day(`${new Date().getFullYear()}-12-17T17:42:00`)).not.toContain(String(new Date().getFullYear()));
  });
});
