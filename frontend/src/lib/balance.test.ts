import { describe, expect, it } from 'vitest';
import { BALANCE, VACATION } from '../test/training';
import type { Balance, Challenge } from './types';
import { endedOn, tracked } from './balance';

const [, breathe, drink] = BALANCE.challenge.offers;
const chosen = (challenge: Challenge | null): Balance => ({ ...BALANCE, challenge: { ...BALANCE.challenge, offers: [], chosen: challenge } });

describe('a tap on the challenge, before the server has answered', () => {
  it('counts up and down; done is only what reached its target', () => {
    expect(tracked(chosen({ ...drink, value: 1 }), { count: 2 }).challenge.chosen).toMatchObject({ value: 2, done: false });
    expect(tracked(chosen({ ...drink, value: 2 }), { count: 3 }).challenge.chosen).toMatchObject({ value: 3, done: true });
    expect(tracked(chosen({ ...drink, value: 3, done: true }), { count: 2 }).challenge.chosen).toMatchObject({ value: 2, done: false });
  });

  it('ticks, and leaves everything else as it is', () => {
    const after = tracked(chosen(breathe), { done: true });
    expect(after.challenge.chosen).toEqual({ ...breathe, done: true });
    expect(after.morning).toBe(BALANCE.morning);
    expect(tracked(chosen(null), { done: true }).challenge.chosen).toBeNull();
  });
});

describe('over with one tap', () => {
  it('ends a vacation the day before: today is no longer part of it', () => {
    expect(endedOn(VACATION, '2026-12-20')).toEqual({ kind: 'vacation', start: '2026-12-18', end: '2026-12-19', possible: ['run'] });
  });
});
