import { describe, expect, it } from 'vitest';
import type { Rung } from './types';
import { addDays } from './dates';
import { loadSize, recoverySize, standing, summary, turn, weeksOf } from './dna';

const rung = (day: string, values: Partial<Rung> = {}): Rung => ({ day, load: null, minutes: 0, group: null, hrv: null, hrv_place: null, sleep_seconds: null, sleep_score: null, ...values });
const days = (from: string, loads: (number | null)[], values: Partial<Rung> = {}) => loads.map((load, index) => rung(addDays(from, index), { load, ...values }));

describe('the strands', () => {
  it('cross where a Monday begins and are widest in the middle of the week', () => {
    // From a Wednesday on: the next Monday is five days later
    const some = days('2026-12-16', Array(7).fill(1));
    expect(turn(5, some).across).toBeCloseTo(0);
    expect(Math.abs(turn(1.5, some).across)).toBeCloseTo(1);
    expect(turn(1.5, some).depth).toBeCloseTo(0);
  });

  it('show the load and the recovery as an area', () => {
    expect(loadSize(100, 100)).toBe(1);
    expect(loadSize(25, 100)).toBe(0.5);
    expect(loadSize(0, 0)).toBe(0);
    expect(recoverySize(0) ** 2).toBeCloseTo(0.5);
    expect(recoverySize(3)).toBe(1);
    expect(recoverySize(-3)).toBe(0);
  });

  it('take the ends of the usual range as usual', () => {
    expect([-1.01, -1, 0, 1, 1.01].map(standing)).toEqual(['below', 'within', 'within', 'within', 'above']);
  });
});

describe('weeksOf', () => {
  it('sums up from Monday to Sunday and leaves out what is not known', () => {
    const weeks = weeksOf([...days('2026-12-12', [10, 20]), ...days('2026-12-14', [null, 5, 0], { hrv_place: 1.2 }), rung('2026-12-17')]);
    expect(weeks.map(({ start, from, load, place }) => [start, from, load, place])).toEqual([['2026-12-07', 0, 30, null], ['2026-12-14', 2, 5, 1.2]]);
    expect(weeks[1].days).toHaveLength(4);
  });

  it('has no sum where nothing is known', () => {
    expect(weeksOf([rung('2026-12-14'), rung('2026-12-15')])[0].load).toBeNull();
  });
});

describe('summary', () => {
  it('compares the last seven days with the weeks before', () => {
    const of = (load: number) => summary(days('2026-11-23', [...Array(21).fill(50), ...Array(7).fill(load)]));
    expect(of(50)).toMatchObject({ load: 'usual', week: 350, usual: 350 });
    expect(of(60).load).toBe('more');
    expect(of(40).load).toBe('less');
  });

  it('does not take the morning for a light day', () => {
    const usual = Array(26).fill(0).map((_, index) => (index % 2 ? 50 : 0));
    expect(summary(days('2026-11-23', [...usual, 50, 0]))).toMatchObject({ week: 200, load: 'usual' });
  });

  it('says nothing about what is usual after less than two weeks', () => {
    expect(summary(days('2026-12-01', Array(20).fill(50)))).toMatchObject({ load: null, week: 350, usual: null });
  });

  it('does not take unknown days for easy ones', () => {
    expect(summary(days('2026-11-23', [...Array(7).fill(null), ...Array(21).fill(50)])).load).toBe('usual');
    expect(summary(days('2026-11-23', Array(28).fill(null)))).toEqual({ load: null, week: null, usual: null, recovery: null });
  });

  it('compares with nothing where there was no training before', () => {
    expect(summary(days('2026-11-23', [...Array(21).fill(0), ...Array(7).fill(50)])).load).toBeNull();
  });
});
