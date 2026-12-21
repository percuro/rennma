import { describe, expect, it } from 'vitest';
import { de } from '../i18n/de';
import { createFormat } from './format';
import { distance, duration, hours, kindName, speed } from './training';

const f = createFormat('de');

describe('times and distances', () => {
  it('writes sums in hours and minutes', () => {
    expect([0, 59, 3570, 19200, 360000].map(hours)).toEqual(['0:00', '0:01', '1:00', '5:20', '100:00']);
  });

  it('writes a session to the second', () => {
    expect([0, 65, 2400, 5405].map(duration)).toEqual(['0:00', '1:05', '40:00', '1:30:05']);
  });

  it('writes distances the way the sport does', () => {
    expect(distance(7104, 'run', f)).toBe('7,1 km');
    expect(distance(1800, 'swim', f)).toBe('1.800 m');
    expect(distance(400, 'run', f)).toBe('400 m');
    expect(distance(291_400, 'bike', f)).toBe('291 km');
  });
});

describe('speed', () => {
  const session = { type_key: 'running', seconds: 2500, moving_seconds: 2400, meters: 7100 };

  it('is a pace on foot and in the water, km/h otherwise', () => {
    expect(speed({ ...session, group: 'run' }, f)).toEqual({ label: 'pace', value: '5:38 /km' });
    expect(speed({ ...session, group: 'swim', meters: 2000 }, f)).toEqual({ label: 'pace', value: '2:00 /100 m' });
    expect(speed({ ...session, group: 'bike', meters: 20000 }, f)).toEqual({ label: 'speed', value: '30,0 km/h' });
    expect(speed({ ...session, group: 'run', type_key: 'skate_skiing_ws', meters: 10000 }, f)?.label).toBe('speed');
  });

  it('is unknown without a distance', () => {
    expect(speed({ ...session, group: 'strength', meters: null }, f)).toBeNull();
  });

  it('counts the whole time when Garmin does not know the moving one', () => {
    expect(speed({ ...session, group: 'run', moving_seconds: null, seconds: 3000, meters: 10000 }, f)?.value).toBe('5:00 /km');
  });
});

describe('kindName', () => {
  it('names the kind, or its group when there is no word for it', () => {
    expect(kindName({ type_key: 'indoor_cycling', group: 'bike' }, de)).toBe('Rad indoor');
    expect(kindName({ type_key: 'something_new', group: 'run' }, de)).toBe('Laufen');
  });
});
