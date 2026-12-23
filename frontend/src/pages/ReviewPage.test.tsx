import { describe, expect, it } from 'vitest';
import { PLAN_KEY } from '../hooks/usePlan';
import { ALEX, render, text } from '../test/render';
import { REVIEW } from '../test/training';
import type { Review } from '../lib/types';
import { ReviewPage } from './ReviewPage';

const review = (values: Partial<Review> = {}, week = '2026-12-07') =>
  render(<ReviewPage />, [[[...PLAN_KEY, 'review', week], { ...REVIEW, ...values }]], { me: { ...ALEX, today: '2026-12-19' }, at: `/plan/review?week=${week}` });

describe('ReviewPage', () => {
  it('says in a sentence how the week went, with the hours', () => {
    const shown = text(review());
    expect(shown).toContain('Mehr als geplant 1:00 h mehr als vorgesehen. getan: 6:00 von 5:00 h');
    expect(shown).toContain('Einheiten 4 von 5 dazu 1 ohne Plan');
    expect(shown).toContain('Harte 1 von 2');
  });

  it('compares each sport and how hard it was, in words and numbers', () => {
    const shown = text(review());
    expect(shown).toContain('Rad 2:00 von 1:30 h');
    expect(shown).toContain('Kraft 0:00 von 0:40 h');
    expect(shown).toContain('Sonstiges 0:30 h ungeplant');
    expect(shown).toContain('Schwelle 0:30 1:20');
    expect(shown).toContain('Nachholen musst du nichts');
  });

  it('gives the numbers of the weeks before in words', () => {
    const shown = text(review());
    expect(shown).toContain('6:00 von 5:00 h');
    expect(shown).toContain('4:10');
  });

  it('shows what was done when there was no plan', () => {
    const shown = text(review({ planned: null, verdict: 'no_plan', notes: [], done: { ...REVIEW.done, sessions: null, hard: null, skipped: null, extra: null } }));
    expect(shown).toContain('Ohne Plan');
    expect(shown).toContain('Einheiten 5');
    expect(shown).not.toContain('Harte');
    expect(shown).not.toContain('geplant getan');
  });

  it('says so when there is nothing to look back on', () => {
    const nothing = { activities: 0, minutes: 0, load: null, sessions: null, hard: null, skipped: null, extra: null, zones: null, zones_minutes: 0 };
    const html = review({ planned: null, verdict: 'no_plan', notes: [], groups: [], done: nothing, weeks: REVIEW.weeks.map((week) => ({ ...week, planned: null, done: 0 })) });
    expect(text(html)).toContain('weder einen Plan noch ein Training');
    expect(html).not.toContain('class="columns"');
  });
});
