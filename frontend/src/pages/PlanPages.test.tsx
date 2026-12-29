import { Route, Routes } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { PLAN_KEY, SETUP_KEY } from '../hooks/usePlan';
import { render, text } from '../test/render';
import { BLOCK_PLAN, DETAIL, NO_PLAN, PLAN, SETUP, SUGGESTED } from '../test/training';
import type { Plan, PlanSetup, SessionDetail, TrainingProfile } from '../lib/types';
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

  it('shows weeks without a race by their focus, and the race on the way', () => {
    const shown = text(plan(BLOCK_PLAN));
    expect(shown).toContain('Woche 3 von 8 · Schwelle');
    expect(shown).toContain('KW 52 · Schwelle');
    expect(shown).toContain('Silvesterlauf');
    expect(shown).toContain('Laufen, 10 km in 6 Tagen');
    expect(shown).toContain('Alle Wochen');
    expect(shown).not.toContain('Übernehmen');
  });

  it('says what comes after the weeks that end', () => {
    const next = { ...BLOCK_PLAN.block!, focus: 'vo2max' as const, start: '2027-01-25', end: '2027-03-21' };
    expect(text(plan({ ...BLOCK_PLAN, next_block: next }))).toContain('Danach: VO2max 8 Wochen · Ab 25. Januar');
    const shown = text(plan({ ...BLOCK_PLAN, suggestion: { ...SUGGESTED.suggestion!, start: '2026-12-21' } }));
    expect(shown).toContain('Danach: Vorschlag');
    expect(shown).toContain('Zuletzt waren 34 % deiner Zeit hart.');
  });

  it('suggests a focus to who has trained by a plan before', () => {
    const shown = text(plan(SUGGESTED));
    expect(shown).toContain('Grundlage, 12 Wochen');
    expect(shown).toContain('Übernehmen');
    expect(shown).not.toContain('Worauf trainierst du?');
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

  it('calls a race by its name and leaves it on its day', () => {
    const shown = text(page({ kind: 'race', name: 'Silvesterlauf', reps: 0, blocks: [] }));
    expect(shown).toContain('Silvesterlauf Rennen, Laufen');
    expect(shown).toContain('Der Plan zählt es als harte Einheit');
    expect(shown).toContain('Auslassen');
    expect(shown).not.toContain('Verschieben');
  });

  it('leaves nothing to decide once an activity did it', () => {
    expect(text(page())).toContain('Auslassen');
    const done = text(page({ state: 'done', activity: PLAN.week!.sessions[0].activity }));
    expect(done).toContain('Erledigt mit');
    expect(done).not.toContain('Auslassen');
  });

  it('has a way out on the day itself, and only then', () => {
    const today = page({ state: 'planned' });
    expect(text(today)).toContain('Heute nicht gut?');
    expect(today).toContain('href="/?open=ill"');
    for (const other of [{ day: '2026-12-21' }, { state: 'done' as const }, { state: 'skipped' as const }]) expect(text(page(other))).not.toContain('Heute nicht gut?');
  });

  it('says why the long run is not longer, and nothing of it elsewhere', () => {
    const why = [{ ...DETAIL.why[0], rule: 'run_single_session_spike' }];
    expect(text(page({ kind: 'long', why }))).toContain('Bewusst nicht länger');
    expect(text(page({ kind: 'easy', why }))).not.toContain('Bewusst nicht länger');
    expect(text(page({ kind: 'long' }))).not.toContain('Bewusst nicht länger');
  });

  it('marks a file no device has read yet', () => {
    expect(text(page())).toContain('Aufs Gerät ungetestet');
    expect(text(page({ devices: [{ key: 'garmin', label: 'Garmin', tested: true }] }))).not.toMatch(/ungetestet|geprüft/);
  });

  it('can take back what was ticked by hand or left out', () => {
    expect(text(page({ state: 'done' }))).toContain('Doch nicht erledigt');
    expect(text(page({ state: 'skipped' }))).toContain('Wieder aufnehmen');
  });
});

describe('PlanSetupPage', () => {
  const page = (setup: Partial<PlanSetup>, at = '/plan/setup') =>
    render(<Routes><Route path="/plan/setup/:step?" element={<PlanSetupPage />} /></Routes>, [[[...SETUP_KEY, 'de'], { ...SETUP, ...setup }]], { at });
  const profile: TrainingProfile = {
    hours_now: 4, hours_peak: 6.5, days: [1, 3, 6], long_day: 6, stale: ['run_pace'],
    means: [{ modality: 'bike', months: null, min_sessions: 0, max_sessions: 2 }, { modality: 'run', months: [4, 5], min_sessions: 1, max_sessions: null }],
    thresholds: { heart_rate: 168, run_pace: 285, swim_pace: null, power: null },
  };

  it('asks one thing after the other the first time, a race first', () => {
    const shown = text(page({}));
    expect(shown).toContain('Schritt 1 von 4');
    expect(shown).toContain('Weiter');
    expect(shown).toContain('Distanz');
    expect(shown).not.toContain('Speichern und planen');
    expect(shown).not.toContain('Plan im Kalender');
    expect(text(page({}, '/plan/setup/thresholds'))).toContain('Speichern und planen');
  });

  it('takes over how much was trained lately', () => {
    expect(text(page({}, '/plan/setup/time'))).toContain('Zuletzt im Schnitt 3,6 h je Woche');
    expect(text(page({ hours_lately: null }, '/plan/setup/time'))).not.toContain('Zuletzt im Schnitt');
  });

  it('shows what is set in rows, without a field', () => {
    const html = page({ goal: PLAN.goal, profile });
    const shown = text(html);
    expect(shown).toContain('Ziel Musterlauf · Laufen, Halbmarathon · 10.01.2027');
    expect(shown).toContain('Sportarten Rad, Laufen');
    expect(shown).toContain('4 bis 6,5 h je Woche · Di, Do, So');
    expect(shown).toContain('Puls 168 · Laufen 4:45');
    expect(shown).toContain('veraltet');
    expect(shown).toContain('Plan im Kalender');
    expect(html).not.toContain('<input');
  });

  it('opens each part with what was chosen, the preferred sport first, and what is too old', () => {
    const means = text(page({ goal: PLAN.goal, profile }, '/plan/setup/means'));
    expect(means).toContain('das ganze Jahr, ≤ 2');
    expect(means).toContain('nur in bestimmten Monaten, ≥ 1');
    expect(means.indexOf('das ganze Jahr, ≤ 2')).toBeLessThan(means.indexOf('nur in bestimmten Monaten, ≥ 1'));
    const thresholds = page({ goal: PLAN.goal, profile }, '/plan/setup/thresholds');
    expect(thresholds).toContain('value="4:45"');
    expect(text(thresholds)).toContain('Älter als ein halbes Jahr');
    expect(text(page({ goal: PLAN.goal, profile }, '/plan/setup/goal'))).toContain('Ziel entfernen');
  });

  it('offers weeks without a race, with the suggestion and its reason', () => {
    const html = page({ profile }, '/plan/setup/goal');
    const shown = text(html);
    expect(shown).toContain('Zuletzt waren 34 % deiner Zeit hart.');
    expect(shown).toMatch(/Grundlage Viel locker[^.]*\. [^.]*\. Vorschlag/);
    expect(shown).toContain('bis auf weiteres');
    expect(shown).toContain('Was weiß man über Grundlage?');
    expect(shown).not.toContain('Schwerpunkt beenden');
    expect(text(page({ profile, block: BLOCK_PLAN.block }, '/plan/setup/goal'))).toContain('Schwerpunkt beenden');
  });
});
