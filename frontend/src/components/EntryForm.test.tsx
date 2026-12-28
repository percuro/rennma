import { describe, expect, it } from 'vitest';
import { HEALTH_KEY } from '../hooks/useHealth';
import { render, text } from '../test/render';
import { HEALTH, ILLNESS, INJURY, PERIOD, VACATION } from '../test/training';
import type { Health, HealthEntry } from '../lib/types';
import { EntryForm, EntrySheet } from './EntryForm';

const sheet = (name: string, health: Partial<Health> = {}) => render(<EntrySheet name={name} onClose={() => {}} />, [[HEALTH_KEY, { ...HEALTH, ...health }]]);

const form = (kind: HealthEntry['kind'], entry?: HealthEntry) => render(<EntryForm kind={kind} entry={entry} sports={HEALTH.sports} onDone={() => {}} />, []);

describe('what is asked', () => {
  it('asks for an illness how bad it is and since when, and for no diagnosis', () => {
    const html = form('illness');
    expect(text(html)).toContain('Wie stark?');
    expect(html).toContain('type="date" min="2025-11-15" max="2026-12-20" required="" value="2026-12-20"');
    expect(html).not.toContain('<textarea');
    expect(html).not.toContain('type="text"');
    expect(text(html)).toContain('Das siehst nur du.');
    expect(text(html)).not.toContain('Eintrag löschen');
  });

  it('asks for an injury what still works, sport by sport', () => {
    const html = form('injury');
    expect(html.match(/class="limit"/g)).toHaveLength(3);
    expect(text(html)).toContain('Kraft geht normal nur locker geht nicht');
  });

  it('opens an entry again, with the way to end and to delete it', () => {
    const html = form('injury', INJURY);
    expect(html).toMatch(/<option value="no" selected="">/);
    expect(html).toMatch(/<option value="knee" selected="">/);
    expect(text(html)).toContain('Wieder fit seit');
    expect(text(html)).toContain('Eintrag löschen');
  });

  it('asks for a vacation both days, also ahead, and what is possible there', () => {
    const html = form('vacation');
    expect(text(html)).toContain('Erster Tag Letzter Tag Was geht dort? Laufen Rad Kraft Ohne Haken macht das Training Pause.');
    expect(html).toContain('type="date" min="2025-11-15" max="2028-01-24" required="" value="2026-12-20"');
    expect(html).toContain('type="date" min="2026-12-20" max="2028-01-24" required="" value=""');
    expect(html).not.toContain('checked=""');
    expect(text(html)).not.toContain('ärztlich');
  });

  it('opens a vacation again with its days and its sports', () => {
    const html = form('vacation', VACATION);
    expect(html).toContain('value="2026-12-31"');
    expect(html.match(/checked=""/g)).toHaveLength(1);
  });

  it('asks of a period only its first day, and its last one if one likes', () => {
    expect(text(form('period'))).toContain('Begonnen am Letzter Tag (optional)');
    expect(form('period', PERIOD)).toContain('value="2026-12-02"');
  });
});

describe('EntrySheet', () => {
  it('knows no period unless it is switched on, and no entry that is gone', () => {
    expect(sheet('period')).toBe('');
    expect(sheet('entry-99', { entries: [ILLNESS] })).toBe('');
    expect(sheet('entry-2', { entries: [PERIOD] })).toBe('');
    expect(sheet('something')).toBe('');
  });
});
