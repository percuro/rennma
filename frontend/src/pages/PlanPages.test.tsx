import { Route, Routes } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { PLAN_KEY, SETUP_KEY } from '../hooks/usePlan';
import { render, text } from '../test/render';
import { DETAIL, NO_PLAN, PLAN } from '../test/training';
import type { Plan, PlanSetup, SessionDetail } from '../lib/types';
import { PlannedSessionPage } from './PlannedSessionPage';
import { PlanPage } from './PlanPage';
import { PlanSetupPage } from './PlanSetupPage';

const plan = (values: Partial<Plan> = {}) => render(<PlanPage />, [[[...PLAN_KEY, 'week', 'now'], { ...PLAN, ...values }]]);

describe('PlanPage', () => {
  it('shows every day with what was planned and what became of it, in words', () => {
    const shown = text(plan());
    expect(shown).toContain('Woche 1 von 4');
    expect(shown).toContain('Laufen locker · 0:40 erledigt');
    expect(shown).toContain('Rad lang · 1:30 nicht gemacht');
    expect(shown).toContain('Laufen Schwelle, 2 × 11 min · 0:50 geplant');
    expect(shown).toContain('Trainiert und geplant: 0:40 von 3:05 h');
    expect(shown).toContain('Kürzer als im Rahmen der Saison');
  });

  it('shows the weeks ahead without sessions', () => {
    const shown = text(plan());
    expect(shown).toContain('KW 52 · Grundlage');
    expect(shown).toContain('Entlastung 2:30 h');
  });

  it('asks for a goal first, or for the profile when only that is missing', () => {
    expect(text(plan(NO_PLAN))).toContain('Worauf trainierst du?');
    expect(text(plan({ ...NO_PLAN, goal: PLAN.goal }))).toContain('Jetzt fehlt noch, womit und wie viel du trainierst.');
  });

  it('offers to make a week that is not there', () => {
    const html = plan({ week: null });
    expect(text(html)).toContain('Diese Woche ist noch nicht geplant');
    expect(html).toContain('class="button primary"');
  });
});

describe('PlannedSessionPage', () => {
  const page = (values: Partial<SessionDetail> = {}) =>
    render(
      <Routes><Route path="/plan/sessions/:id" element={<PlannedSessionPage />} /></Routes>,
      [[[...PLAN_KEY, 'session', 12, 'de'], { ...DETAIL, ...values }]], { at: '/plan/sessions/12' },
    );

  it('shows the steps with their targets, where these come from, and why', () => {
    const shown = text(page());
    expect(shown).toContain('Laufen, Schwelle');
    expect(shown).toContain('2 × Belastung Schwelle 11:00 Puls 160 bis 168');
    expect(shown).toContain('Die Pulswerte kommen aus deinen Zonen bei Garmin.');
    expect(shown).toContain('Beleg: gut belegt');
    expect(shown).toContain('Noch auf keinem Gerät geprüft');
  });

  it('leaves nothing to decide once an activity did it', () => {
    expect(text(page())).toContain('Auslassen');
    const done = text(page({ state: 'done', activity: PLAN.week!.sessions[0].activity }));
    expect(done).toContain('Erledigt mit');
    expect(done).not.toContain('Auslassen');
  });

  it('can take back what was ticked by hand or left out', () => {
    expect(text(page({ state: 'done' }))).toContain('Doch nicht erledigt');
    expect(text(page({ state: 'skipped' }))).toContain('Wieder aufnehmen');
  });
});

describe('PlanSetupPage', () => {
  const sports = { triathlon: ['sprint', 'olympic'], running: ['5k', 'half'] };
  const page = (setup: Partial<PlanSetup>) => render(<PlanSetupPage />, [[SETUP_KEY, { goal: null, profile: null, sports, ...setup }]]);

  it('starts empty, without a feed of nothing', () => {
    const shown = text(page({}));
    expect(shown).toContain('Speichern und planen');
    expect(shown).not.toContain('Ziel entfernen');
    expect(shown).not.toContain('Plan im Kalender');
  });

  it('shows what was chosen, the preferred sport first, and what is too old', () => {
    const html = page({
      goal: PLAN.goal,
      profile: {
        hours_now: 4, hours_peak: 6.5, days: [1, 3, 6], long_day: 6, stale: ['run_pace'],
        means: [{ modality: 'bike', months: null, min_sessions: 0, max_sessions: 2 }, { modality: 'run', months: [4, 5], min_sessions: 1, max_sessions: null }],
        thresholds: { heart_rate: 168, run_pace: 285, swim_pace: null, power: null },
      },
    });
    const shown = text(html);
    expect(html).toContain('value="4:45"');
    expect(shown).toContain('Älter als ein halbes Jahr');
    expect(shown).toContain('das ganze Jahr, ≤ 2');
    expect(shown).toContain('nur in bestimmten Monaten, ≥ 1');
    expect(shown.indexOf('das ganze Jahr, ≤ 2')).toBeLessThan(shown.indexOf('nur in bestimmten Monaten, ≥ 1'));
    expect(shown).toContain('Plan im Kalender');
  });
});
