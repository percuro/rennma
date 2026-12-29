import { describe, expect, it } from 'vitest';
import { BALANCE_KEY } from '../../hooks/useBalance';
import { render, text } from '../../test/render';
import { ADVICE, BALANCE, EVENING, ILLNESS, INJURY, PLAN, THRESHOLD, VACATION } from '../../test/training';
import type { Advice, Balance, Garmin, Morning, Plan } from '../../lib/types';
import { GARMIN_KEY } from '../../hooks/useGarmin';
import { BalanceOfTheDay } from './Balance';
import { MissedSession, PauseCard } from './Gaps';

const card = (balance: Balance, plan: Plan | null = PLAN) => render(<BalanceOfTheDay plan={plan} show={() => {}} />, [[[...BALANCE_KEY, 'de'], balance]]);
const morning = (values: Partial<Morning>): Balance => ({ ...BALANCE, morning: { ...BALANCE.morning, ...values } });
const health = (values: Partial<Balance['health']>, more: Partial<Balance> = {}): Balance => ({ ...BALANCE, ...more, health: { ...BALANCE.health, ...values } });
const buttons = (html: string) => [...html.matchAll(/<button[^>]*>(.*?)<\/button>/gs)].map((match) => text(match[1]));
const primary = (html: string) => (html.match(/button primary/g) ?? []).length;

const EASY: Advice = {
  level: 'easy', group: null, minutes_from: 40, minutes_to: 60, heart_rate_from: null, heart_rate_to: 145, effort_from: null, effort_to: null,
  modality: null, sports: [], notes: [], why: [],
};
const free = (advice: Partial<Advice>) => morning({ has_plan: false, sessions: [], advice: { ...EASY, ...advice } });

describe('the morning', () => {
  it('asks how one feels before it shows a single number of the night', () => {
    const shown = text(card(morning({ asks_feeling: true, feeling: null, night: null, sessions: [] })));
    expect(shown).toContain('Wie fühlst du dich?');
    expect(shown).toContain('Zuerst dein Eindruck, dann die Nacht');
    expect(shown).toContain('Überspringen');
    expect(shown).not.toMatch(/Schlaf|HRV|Ruhepuls|Challenge/);
  });

  it('names what is planned before that, but not what the night would say about it', () => {
    const html = card(morning({ asks_feeling: true, feeling: null, night: null }));
    const shown = text(html);
    expect(shown).toMatch(/Dein Training heute Laufen Schwelle.*0:50 h Ob es heute passt, sagt rennma nach deinem Eindruck\./);
    expect(shown).not.toContain('Heute besser');
    expect(buttons(html)).not.toContain('Leichter machen');
    // Without a plan there is nothing to name yet
    expect(text(card({ ...free({}), morning: { ...free({}).morning, asks_feeling: true } }, null))).not.toContain('Dein Training heute');
  });

  it('puts the training first and says only there how the session goes', () => {
    const html = card(BALANCE);
    expect(html.indexOf('Dein Training heute')).toBeLessThan(html.indexOf('Morgenbilanz'));
    expect(html.match(/Warum\?/g) ?? []).toHaveLength(1);
  });

  it('mentions the session of yesterday without asking to make up for it', () => {
    const missed = { session: { ...THRESHOLD, id: 40, day: '2026-12-19', state: 'missed' as const }, move_to: '2026-12-20' };
    const said = (values: Plan['missed']) => render(<MissedSession missed={values!} />, []);
    expect(text(said(missed))).toContain('Das musst du nicht nachholen.');
    expect(buttons(said(missed))).toEqual(['Auf So 20.12. legen', 'Auslassen', 'Abhaken']);
    expect(buttons(said({ ...missed, move_to: null }))).toEqual(['Auslassen', 'Abhaken']);
  });

  it('says what it suggests for the session and leaves the decision to three buttons', () => {
    const html = card(BALANCE);
    const shown = text(html);
    expect(shown).toContain('Heute besser locker');
    expect(shown).toContain('Beruht auf deinem Eindruck.');
    expect(shown).toContain('Laufen Schwelle');
    expect(shown).toContain('Heute besser 0:40 h locker.');
    expect(shown).toContain('Dein Eindruck zählt mehr als die Messwerte.');
    expect(buttons(html)).toEqual(expect.arrayContaining(['Leichter machen', 'Auf Sa 19.12. verschieben', 'So lassen']));
    expect(primary(html)).toBe(1);
  });

  it('shows the night with what is usual, and names a missing value', () => {
    const shown = text(card(BALANCE));
    expect(shown).toContain('5:40 h');
    expect(shown).toContain('kurz, sonst 7:30');
    expect(shown).toContain('erhöht, sonst 48');
    const missing = text(card(morning({ night: { ...BALANCE.morning.night!, resting_heart_rate: null, usual_heart_rate: null, heart_rate_high: false } })));
    expect(missing).toContain('Ruhepuls keine Daten');
  });

  it('does not offer to move a session when no easy day is left', () => {
    const html = card(morning({ sessions: [{ ...ADVICE, options: ['easier', 'keep'], move_to: null }] }));
    expect(buttons(html)).toContain('Leichter machen');
    expect(html).not.toContain('verschieben');
  });

  it('says what was made of the session, and offers the way back', () => {
    const adapted = { ...THRESHOLD, kind: 'easy' as const, minutes: 40, reps: 0, rep_minutes: 0, adaptation: { action: 'easier' as const, day: '2026-12-20', modality: 'run' as const, kind: 'threshold' as const, minutes: 50, can_undo: true } };
    const html = card(morning({ sessions: [{ ...ADVICE, session: adapted, options: [] }] }));
    expect(text(html)).toMatch(/Leichter gemacht\. Vorher: Laufen Schwelle.*0:50 h/);
    expect(buttons(html)).toContain('Zurücknehmen');
    expect(text(html)).not.toContain('Heute besser 0:40');
  });

  it('waits for the night without calling it empty', () => {
    expect(text(card(morning({ waiting: true, night: null })))).toContain('Garmin hat die Nacht noch nicht.');
  });

  it('names the rest day and what comes next', () => {
    const plan = { ...PLAN, today: '2026-12-16', week: { ...PLAN.week!, sessions: [THRESHOLD] } };
    const shown = text(card(morning({ sessions: [], readiness: { level: 'good', feeling: 4, based_on: ['feeling'] } }), plan));
    expect(shown).toContain('Ruhetag');
    expect(shown).toContain('Als Nächstes am Sonntag: Laufen Schwelle');
  });

  it('advises level, time and heart rate without a plan', () => {
    const shown = text(card(free({}), null));
    expect(shown).toContain('Heute locker');
    expect(shown).toContain('40 bis 60 Minuten, Puls unter 145');
    expect(shown).not.toContain('unterhalten');
  });

  it('describes the feel where no heart rate is known, and admits to knowing little', () => {
    const shown = text(card(free({ heart_rate_to: null, effort_from: 2, effort_to: 4, notes: ['little_history'] }), null));
    expect(shown).toContain('40 bis 60 Minuten, Anstrengung 2 bis 4 von 10');
    expect(shown).toContain('So locker, dass du dich dabei unterhalten kannst.');
    expect(shown).toContain('kennt noch zu wenige Einheiten');
  });
});

describe('after a break', () => {
  const pause = { days: 14, last: '2026-12-05', over: false, lighter: true, hours: 4 };

  it('asks how it goes on, without a word about what was missed', () => {
    const html = render(<PauseCard plan={PLAN} pause={pause} />, []);
    expect(text(html)).toContain('Hier steht seit 14 Tagen kein Training. Diese Woche ist deshalb schon leichter geplant');
    expect(text(html)).toContain('mit 4:00 h Ausdauer');
    expect(buttons(html)).toEqual(['So weitermachen', 'Neu beginnen']);
    expect(html).toContain('href="/plan/setup/goal"');
    expect(text(html)).toContain('Rennen verschieben');
    // None of the answers is the right one
    expect(primary(html)).toBe(0);
  });

  it('greets whoever is back, and speaks of a return where there is no race', () => {
    const shown = text(render(<PauseCard plan={{ ...PLAN, goal: null }} pause={{ ...pause, over: true, lighter: false }} />, []));
    expect(shown).toContain('Wieder da Davor stand hier 14 Tage lang kein Training. Der Plan geht weiter wie vorgesehen.');
    expect(shown).toContain('Wiedereinstieg ab dieser Woche');
    expect(shown).not.toContain('Rennen');
  });
});

describe('illness, injury and period', () => {
  it('offers to enter an illness and an injury, and says nothing of a period unless it is switched on', () => {
    expect(buttons(card(BALANCE))).toEqual(expect.arrayContaining(['Ich bin krank', 'Ich bin verletzt']));
    expect(card(BALANCE)).not.toMatch(/Periode|Zyklus/);
    expect(buttons(card(health({ cycle: true })))).toContain('Periode hat begonnen');
  });

  it('names an illness and asks once whether it is over', () => {
    const ill = { ill: 'severe' as const, ill_days: 2, running: [ILLNESS] };
    const quiet = card(health(ill));
    expect(text(quiet)).toContain('Krank seit 2 Tagen, stark');
    expect(buttons(quiet)).not.toContain('Ich bin krank');
    expect(buttons(quiet).filter((name) => name === 'Wieder gesund')).toHaveLength(1);
    const asked = card(health(ill, { ask: { kind: 'still_ill', entry_id: 3, modality: null, activity: null } }));
    expect(text(asked)).toContain('Noch krank?');
    expect(buttons(asked).filter((name) => name === 'Wieder gesund')).toHaveLength(1);
  });

  it('says what an injury leaves, and when it is time for a doctor', () => {
    const shown = text(card(health({ running: [INJURY], see_doctor: true })));
    expect(shown).toContain('Verletzt seit 5 Tagen: Knie');
    expect(shown).toContain('Laufen geht nicht, Rad nur locker');
    expect(shown).toContain('Lass es ärztlich anschauen.');
  });

  it('shows the later sessions of the week an injury concerns', () => {
    const later = { ...ADVICE, session: { ...THRESHOLD, id: 14, day: '2026-12-22' }, action: 'replace' as const, minutes: 45, modality: 'bike' as const, notes: ['sport_blocked'], options: ['replace', 'skip', 'keep'] as ('replace' | 'skip' | 'keep')[] };
    const html = card(morning({ sessions: [], later: [later] }));
    expect(text(html)).toContain('Weiter in dieser Woche');
    expect(text(html)).toContain('Stattdessen 0:45 h Rad, locker.');
    expect(buttons(html)).toEqual(expect.arrayContaining(['Ersetzen', 'Streichen', 'So lassen']));
    expect(primary(html)).toBe(1);
  });

  it('offers a vacation beside them, and says how long it lasts and what is possible there', () => {
    expect(buttons(card(BALANCE))).toContain('Ich habe Urlaub');
    const html = card(health({ running: [VACATION] }));
    expect(text(html)).toContain('Urlaub bis Do 31.12. Dort geht: Laufen.');
    expect(buttons(html)).toEqual(expect.arrayContaining(['Wieder da', 'Ich bin krank']));
    expect(buttons(html)).not.toContain('Ich habe Urlaub');
    expect(text(card(health({ running: [{ ...VACATION, possible: [] }] })))).toContain('Das Training macht so lange Pause.');
    expect(buttons(card(health({ running: [{ ...VACATION, start: '2026-12-20' }] })))).not.toContain('Wieder da');
  });

  it('names a vacation that begins soon, but not one of next summer', () => {
    const ahead = { ...VACATION, running: false, start: '2026-12-27', end: '2027-01-03' };
    expect(text(card(health({ next_vacation: ahead })))).toContain('Urlaub 27. Dezember');
    expect(text(card(health({ next_vacation: { ...ahead, start: '2027-07-01', end: '2027-07-14' } })))).not.toContain('Urlaub 1');
  });

  it('takes one tap for all sessions a vacation concerns, and only from two on', () => {
    const one = (id: number, day: string) => ({ ...ADVICE, session: { ...THRESHOLD, id, day }, action: 'rest' as const, minutes: null, modality: null, notes: ['away'], options: ['skip', 'keep'] as ('skip' | 'keep')[] });
    const two = card(morning({ sessions: [one(12, '2026-12-20')], later: [one(14, '2026-12-22')] }));
    expect(text(two)).toContain('2 Einheiten dieser Woche gehen in deinem Urlaub nicht.');
    expect(text(two)).toContain('Geht in deinem Urlaub nicht.');
    expect(buttons(two)).toContain('Alle so übernehmen');
    expect(primary(two)).toBe(1);
    // In the evening the card is another one
    const evening = card({ ...EVENING, morning: { ...EVENING.morning, sessions: [], later: [one(14, '2026-12-22'), one(15, '2026-12-23')] } });
    expect(buttons(evening).filter((label) => label === 'Alle so übernehmen')).toHaveLength(1);
    expect(primary(evening)).toBe(1);
    const single = card(morning({ sessions: [one(12, '2026-12-20')] }));
    expect(buttons(single)).not.toContain('Alle so übernehmen');
    expect(primary(single)).toBe(1);
  });

  it('keeps a race and only advises', () => {
    const shown = text(card(morning({ sessions: [{ ...ADVICE, action: 'keep', minutes: null, options: [], notes: ['race_ill_severe'] }] })));
    expect(shown).toContain('Geh so krank nicht an den Start.');
    expect(shown).not.toContain('Trainiere wie geplant.');
  });
});

describe('the evening', () => {
  it('sets the training against the plan and the day against what is usual', () => {
    const shown = text(card(EVENING));
    expect(shown).toContain('Abendbilanz');
    expect(shown).toContain('0:40 Stunden trainiert, geplant 0:50');
    expect(shown).toContain('9.120');
    expect(shown).toContain('sonst 7.800');
    expect(shown).toContain('41 geladen, 62 verbraucht');
    expect(shown).toContain('Stress keine Daten');
  });

  it('looks ahead to tomorrow without promising it', () => {
    const shown = text(card(EVENING));
    expect(shown).toMatch(/Morgen Rad.*1:00 h/);
    expect(shown).toContain('Ob die Einheit bleibt, entscheidet erst der Morgen.');
    expect(shown).toContain('Um 22:30 im Bett: Das gibt 7:45 h Schlaf, wenn du wie sonst gegen 06:15 aufwachst.');
  });

  it('asks after the training how hard it was, from 0 to 10', () => {
    const html = card({ ...EVENING, ask: { kind: 'exertion', entry_id: null, modality: null, activity: EVENING.evening!.activities[0] } });
    expect(text(html)).toContain('Wie anstrengend war es?');
    expect(html.match(/ von 10"/g)).toHaveLength(11);
  });

  it('does not call a day without training a zero', () => {
    const shown = text(card({ ...EVENING, evening: { ...EVENING.evening!, activities: [], minutes_done: 0 } }));
    expect(shown).toContain('Heute kein Training Geplant waren 0:50 h.');
    expect(shown).not.toContain('0:00');
  });
});

describe('the challenge', () => {
  const part = (values: Partial<Balance['challenge']>) => card({ ...BALANCE, challenge: { ...BALANCE.challenge, offers: [], ...values } });
  const [steps, breathe, drink] = BALANCE.challenge.offers;
  const place = (html: string) => [html.indexOf('Challenge des Tages'), html.indexOf('Morgenbilanz')];

  it('offers three, or none', () => {
    const html = card(BALANCE);
    expect(buttons(html).slice(-4).map((name) => name.split(' ')[0])).toEqual(['8.500', 'Zehn', 'Zu', 'Heute']);
  });

  it('says of an offer how often a day it is to be done', () => {
    expect(text(card(BALANCE))).toContain('Zu jeder Mahlzeit ein Glas Wasser Gewohnheit · 3-mal am Tag');
  });

  it('stands above the balance once it is chosen, below it before, and never above the training', () => {
    const [offered, below] = place(card(BALANCE));
    expect(offered).toBeGreaterThan(below);
    const [chosen, above] = place(part({ chosen: drink }));
    expect(chosen).toBeLessThan(above);
    const html = part({ chosen: drink });
    expect(html.indexOf('Dein Training heute')).toBeLessThan(chosen);
  });

  it('is counted with one tap each, back and forth, up to its target', () => {
    const some = part({ chosen: { ...drink, value: 1 } });
    expect(text(some)).toContain('1 von 3');
    expect(some).toContain('--value:33.3');
    expect(some).toMatch(/aria-label="Eins mehr"><svg/);
    const none = part({ chosen: { ...drink, value: 0 } });
    expect(none).toMatch(/aria-label="Eins weniger" disabled=""/);
    const all = part({ chosen: { ...drink, value: 3, done: true } });
    expect(text(all)).toContain('3 von 3 · Geschafft');
    expect(all).toMatch(/aria-label="Eins mehr" disabled=""/);
    expect(all).not.toContain('role="switch"');
  });

  it('says how much is missing on the watch, as of when, and asks again on a tap', () => {
    const garmin = { state: 'ok', busy: false, last_sync_at: '2026-12-18T10:00:00', activities: 3 } as Garmin;
    const html = (challenge: Balance['challenge']['chosen']) =>
      render(<BalanceOfTheDay plan={PLAN} show={() => {}} />, [[[...BALANCE_KEY, 'de'], { ...BALANCE, challenge: { ...BALANCE.challenge, offers: [], chosen: challenge } }], [GARMIN_KEY, garmin]]);
    expect(text(html(steps))).toMatch(/noch 6\.400 · Stand /);
    expect(html(steps)).toContain('aria-label="Jetzt abgleichen"');
    expect(html({ ...steps, value: 9000, done: true })).not.toContain('Jetzt abgleichen');
  });

  it('is ticked by hand, or follows the watch', () => {
    expect(part({ chosen: breathe })).toContain('role="switch" aria-checked="false"');
    const measured = part({ chosen: steps });
    expect(measured).not.toContain('role="switch"');
    expect(text(measured)).toContain('2.100 von 8.500 Schritten');
    expect(text(part({ chosen: { ...steps, value: null } }))).toContain('Garmin hat noch keinen Wert.');
  });

  it('is chosen in the morning; the evening only shows what became of it', () => {
    const later = (values: Partial<Balance['challenge']>) => card({ ...EVENING, challenge: { ...EVENING.challenge, offers: [], ...values } });
    expect(text(later({ declined: true }))).not.toContain('Challenge');
    const chosen = later({ chosen: { ...breathe, done: true } });
    expect(chosen).toContain('aria-checked="true"');
    expect(buttons(chosen)).not.toContain('Andere wählen');
    expect(buttons(part({ chosen: breathe }))).toContain('Andere wählen');
  });

  it('tells about the sleep only the next morning', () => {
    const sleep = { key: 'sleep', text: 'Mindestens 7 Stunden schlafen', topic: 'recovery' as const, measure: 'sleep' as const, target: 25200, value: null, done: null };
    expect(text(part({ chosen: sleep }))).toContain('zeigt dir der nächste Morgen');
    const yesterday = text(part({ yesterday: { ...sleep, value: 20400, done: false }, declined: true }));
    expect(yesterday).toContain('Von gestern: Mindestens 7 Stunden schlafen 5:40 von 7:00 h Schlaf Nicht ganz');
    expect(yesterday).toContain('Heute ohne Challenge');
    // Not before the first question: the night would answer it
    const asked = card({ ...morning({ asks_feeling: true, feeling: null, night: null, sessions: [] }), challenge: { ...BALANCE.challenge, offers: [], chosen: breathe, yesterday: { ...sleep, value: 20400, done: false } } });
    expect(text(asked)).toContain('Zehn Minuten ruhig atmen');
    expect(text(asked)).not.toContain('Von gestern');
  });
});
