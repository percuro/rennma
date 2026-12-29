import { expect, request as newRequest, test, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import { axeViolations, confirmDialog, GARMIN, inDays, joinByInvite, openSetting, picture, sheet, withPlan } from './helpers';

interface Session { id: number; modality: string; kind: string; state: string }
interface BalanceNow {
  today: string;
  part: 'morning' | 'evening';
  morning: { sessions: { session: Session; options: string[] }[]; later: { session: Session; options: string[] }[] };
  health: { running: { id: number }[] };
  challenge: { chosen: { value: number | null; done: boolean | null } | null };
}

const balance = async (request: APIRequestContext) => (await (await request.get('/api/v1/balance?lang=de')).json()) as BalanceNow;

/** The card is called after the time of day, and the tests run at any time of it. */
const card = (page: Page) => page.getByRole('region', { name: /^(Morgen|Abend)bilanz$/ });

/** The sessions of the day and what the body says about them: a card of its own until the evening closes the day. */
const training = (page: Page) => page.getByRole('region', { name: /^(Dein Training heute|Abendbilanz)$/ });

/** Ill, injured, on vacation: folded away, because on most days there is nothing to say. */
async function openHealth(page: Page) {
  const folded = training(page).locator('details').filter({ hasText: 'Ich bin verletzt' });
  await expect(folded).toBeVisible();
  if (!(await folded.evaluate((element) => (element as HTMLDetailsElement).open))) await folded.locator('summary').click();
  return folded;
}

/** In the evening what was said in the morning is folded away. */
async function openMorning(page: Page) {
  const folded = card(page).getByText('Vom Morgen', { exact: true });
  if (!(await folded.isVisible())) return;
  // A second tap would fold it away again
  const open = await folded.evaluate((element) => element.closest('details')!.open);
  if (!open) await folded.click();
}

/** What is planned shows once the first question is answered, or skipped. */
async function skipFeeling(page: Page) {
  await openMorning(page);
  await card(page).getByRole('button', { name: 'Überspringen' }).click();
  await expect(card(page).getByRole('button', { name: 'Überspringen' })).toHaveCount(0);
}

/** Running on every day of this and the next week, so that there is something planned today. */
async function runsEveryDay(request: APIRequestContext) {
  const send = async (method: 'put' | 'post', path: string, data: object) => {
    const response = await request[method](`/api/v1/plan/${path}`, { data });
    expect(response.ok(), await response.text()).toBe(true);
  };
  await send('put', 'profile', { hours_now: 7, hours_peak: 9, days: [0, 1, 2, 3, 4, 5, 6], long_day: 5, thresholds: {}, means: [{ modality: 'run' }, { modality: 'bike' }] });
  await send('put', 'goal', { sport: 'running', format: '10k', day: inDays(84), name: 'Musterlauf' });
}

/** Only the named ready ones, so that it is known which are offered. */
async function onlyChallenges(request: APIRequestContext, keep: string[]) {
  const { ready } = (await (await request.get('/api/v1/challenges?lang=de')).json()) as { ready: { key: string }[] };
  for (const { key } of ready) expect((await request.put(`/api/v1/challenges/ready/${key}`, { data: { on: keep.includes(key) } })).ok(), key).toBe(true);
}

test('first how one feels, then the challenge; both can be changed', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Ira');
  await runsEveryDay(page.request);
  await onlyChallenges(page.request, ['short_way', 'breathe', 'drink']);
  await page.goto('/');
  await expect(card(page)).toBeVisible();
  await openMorning(page);
  await expect(card(page).getByText('Zuerst dein Eindruck, dann die Nacht', { exact: false })).toBeVisible();
  expect(await axeViolations(page, 'how one feels')).toEqual([]);
  await picture(page, 'balance-feeling');
  await card(page).getByRole('button', { name: '1: schlecht' }).click();
  await expect(card(page).getByText('Du fühlst dich schlecht.').first()).toBeVisible();
  await picture(page, 'balance-bad');

  const challenge = page.getByRole('region', { name: 'Challenge des Tages' });
  if ((await balance(page.request)).part === 'evening') {
    // The day is nearly over: nothing new for it, but what was chosen in the morning is followed to its end
    await expect(challenge).toHaveCount(0);
    expect((await page.request.put('/api/v1/balance/challenge', { data: { key: 'drink' } })).ok()).toBe(true);
    await page.reload();
    await challenge.getByRole('button', { name: 'Eins mehr' }).click();
    await expect(challenge.getByRole('status')).toHaveText('1 von 3');
    await expect(challenge.getByRole('button', { name: 'Andere wählen' })).toHaveCount(0);
    await picture(page, 'balance-challenge-evening');
  } else {
    // After a bad start there is nothing about being more active
    await expect(challenge.getByText('Alltag', { exact: true })).toHaveCount(0);
    await expect(challenge.getByRole('listitem')).toHaveCount(3);
    await challenge.getByRole('button', { name: /^Heute keine/ }).click();
    await expect(challenge.getByText('Heute ohne Challenge')).toBeVisible();
    await challenge.getByRole('button', { name: 'Andere wählen' }).click();
    await challenge.getByRole('button', { name: /Erholung$/ }).click();
    const tick = challenge.getByRole('switch');
    await expect(tick).not.toBeChecked();
    await tick.click();
    await expect(tick).toBeChecked();
    expect(await axeViolations(page, 'challenge done')).toEqual([]);
    await picture(page, 'balance-challenge-done');

    // Another one, done several times a day: a tap for each, and it stands above the card
    await challenge.getByRole('button', { name: 'Andere wählen' }).click();
    await challenge.getByRole('button', { name: /3-mal am Tag$/ }).click();
    await expect(challenge.getByRole('status')).toHaveText('0 von 3');
    const top = async (part: Locator) => (await part.boundingBox())!.y;
    expect(await top(challenge)).toBeLessThan(await top(card(page)));
    const more = challenge.getByRole('button', { name: 'Eins mehr' });
    await more.click();
    await more.click();
    await expect(challenge.getByRole('status')).toHaveText('2 von 3');
    expect(await axeViolations(page, 'challenge counted')).toEqual([]);
    await picture(page, 'balance-challenge-counted');
    await more.click();
    await expect(challenge.getByRole('status')).toHaveText('3 von 3 · Geschafft');
    await expect(more).toBeDisabled();
    await challenge.getByRole('button', { name: 'Eins weniger' }).click();
    await expect(challenge.getByRole('status')).toHaveText('2 von 3');
    // The taps are shown at once; the server has them too
    await expect.poll(async () => (await balance(page.request)).challenge.chosen).toMatchObject({ value: 2, done: false });
    await page.reload();
    await expect(challenge.getByRole('status')).toHaveText('2 von 3');
  }

  // The own impression, said differently
  await openMorning(page);
  await card(page).getByRole('button', { name: 'Ändern' }).click();
  await card(page).getByRole('button', { name: '4: gut' }).click();
  await expect(card(page).getByText('Du fühlst dich gut.')).toBeVisible();
  await context.close();
});

test('an illness: today is off, the plan stays, and one tap says it is over', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Tilo');
  await runsEveryDay(page.request);
  await page.goto('/');
  await (await openHealth(page)).getByRole('button', { name: 'Ich bin krank' }).click();
  await expect(sheet(page).getByText('rennma stellt keine Diagnose', { exact: false })).toBeVisible();
  await sheet(page).getByRole('radio', { name: /^Stark/ }).check();
  await sheet(page).getByLabel('Seit', { exact: true }).fill(inDays(-1));
  expect(await axeViolations(page, 'sheet of an illness')).toEqual([]);
  await picture(page, 'sheet-illness');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page)).toHaveCount(0);
  await expect(training(page).getByText('Krank seit 2 Tagen, stark')).toBeVisible();
  // Nothing is connected, so nobody waits for a night
  await expect(card(page).getByText('Garmin hat die Nacht noch nicht', { exact: false })).toHaveCount(0);
  await expect(training(page).getByText('Ich bin krank')).toHaveCount(0);
  await picture(page, 'balance-ill');

  // What is planned today is left out with one tap, and comes back with another
  const { morning } = await balance(page.request);
  const today = morning.sessions.find((one) => one.options.includes('skip'));
  if (today) {
    await training(page).getByRole('button', { name: 'Streichen' }).first().click();
    await expect(training(page).getByText('Gestrichen. Nachgeholt wird nichts.')).toBeVisible();
    await page.goto(`/plan/sessions/${today.session.id}`);
    await page.getByRole('button', { name: 'Zurücknehmen' }).click();
    await expect(page.getByText('Gestrichen. Nachgeholt wird nichts.')).toHaveCount(0);
    await page.goto('/');
  }
  // The reason stays here: neither the plan nor the short form for other apps knows it
  for (const path of ['plan', 'overview/today']) expect((await (await page.request.get(`/api/v1/${path}`)).text()).toLowerCase(), path).not.toMatch(/illness|krank|severe/);

  await training(page).getByRole('button', { name: 'Wieder gesund' }).click();
  await expect(training(page).getByText(/^Nach der Krankheit locker bis/)).toBeVisible();
  await expect((await openHealth(page)).getByRole('button', { name: 'Ich bin krank' })).toBeVisible();
  await context.close();
});

test('an injury: sport by sport, in the plan at once, and deleted without a trace', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Jona');
  await runsEveryDay(page.request);
  await page.goto('/');
  await (await openHealth(page)).getByRole('button', { name: 'Ich bin verletzt' }).click();
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page).getByRole('alert')).toContainText('Mindestens eine Sportart');
  await sheet(page).getByLabel('Laufen').selectOption({ label: 'geht nicht' });
  await sheet(page).getByLabel('Wo? (optional)').selectOption({ label: 'Knie' });
  expect(await axeViolations(page, 'sheet of an injury')).toEqual([]);
  await picture(page, 'sheet-injury');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(training(page).getByText('Seit heute verletzt: Knie')).toBeVisible();
  await expect(training(page).getByText('Laufen geht nicht', { exact: true })).toBeVisible();

  const { morning } = await balance(page.request);
  const runs = [...morning.sessions, ...morning.later].filter((one) => one.options.includes('replace'));
  if (runs.length > 0) {
    await skipFeeling(page);
    await picture(page, 'balance-injured');
    await training(page).getByRole('button', { name: 'Ersetzen' }).first().click();
    await expect(training(page).getByText(/^Ersetzt\. Vorher: Laufen/).first()).toBeVisible();
  }
  expect(await axeViolations(page, 'today with an injury')).toEqual([]);

  await training(page).getByRole('button', { name: 'Ändern', exact: true }).last().click();
  await expect(sheet(page).getByLabel('Laufen')).toHaveValue('no');
  await sheet(page).getByRole('button', { name: 'Eintrag löschen' }).click();
  await confirmDialog(page, 'Eintrag löschen');
  await expect(training(page).getByText('Seit heute verletzt', { exact: false })).toHaveCount(0);
  expect((await balance(page.request)).health.running).toEqual([]);
  await context.close();
});

test('a vacation: beside ill and injured, what is possible there, and back early', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Lale');
  await runsEveryDay(page.request);
  await page.goto('/');
  await (await openHealth(page)).getByRole('button', { name: 'Ich habe Urlaub' }).click();
  // Nothing about the body: no doctor, no diagnosis
  await expect(sheet(page).getByText(/ärztlich|Diagnose/)).toHaveCount(0);
  await sheet(page).getByLabel('Erster Tag').fill(inDays(-1));
  await sheet(page).getByLabel('Letzter Tag').fill(inDays(12));
  await sheet(page).getByRole('checkbox', { name: 'Rad' }).check();
  expect(await axeViolations(page, 'sheet of a vacation')).toEqual([]);
  await picture(page, 'sheet-vacation');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page)).toHaveCount(0);
  await expect(training(page).getByText(/^Urlaub bis/)).toBeVisible();
  await expect(training(page).getByText('Dort geht: Rad.', { exact: false })).toBeVisible();
  await expect(training(page).getByText('Ich habe Urlaub')).toHaveCount(0);

  // Two sessions of this week or more: one tap for all of them. Later on it says nothing any more
  const { morning } = await balance(page.request);
  const concerned = [...morning.sessions, ...morning.later].filter((one) => one.options.includes('replace') || one.options.includes('skip'));
  await skipFeeling(page);
  await picture(page, 'balance-vacation');
  const all = training(page).getByRole('button', { name: 'Alle so übernehmen' });
  await expect(all).toHaveCount(concerned.length > 1 ? 1 : 0);
  if (concerned.length > 1) {
    expect(await axeViolations(page, 'today in a vacation')).toEqual([]);
    await all.click();
    await expect(all).toHaveCount(0);
  }
  // Other apps are never told why
  expect((await (await page.request.get('/api/v1/overview/today')).text()).toLowerCase()).not.toMatch(/vacation|urlaub/);

  await training(page).getByRole('button', { name: 'Wieder da' }).click();
  await expect(training(page).getByText(/^Urlaub bis/)).toHaveCount(0);
  await expect((await openHealth(page)).getByRole('button', { name: 'Ich habe Urlaub' })).toBeVisible();

  // One of next month is entered in the profile and stays out of today
  await page.goto('/profile?open=vacation');
  await sheet(page).getByLabel('Erster Tag').fill(inDays(40));
  await sheet(page).getByLabel('Letzter Tag').fill(inDays(47));
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page).getByLabel('Erster Tag')).toHaveCount(0);
  await expect.poll(async () => ((await (await page.request.get('/api/v1/health-entries')).json()) as { entries: unknown[] }).entries.length).toBe(2);
  await page.goto('/');
  await expect(card(page)).toBeVisible();
  await expect(training(page).getByText(/^Urlaub/)).toHaveCount(0);
  await context.close();
});

test('the period: nowhere to be seen until it is switched on', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Nika');
  await runsEveryDay(page.request);
  await page.goto('/');
  await expect(card(page)).toBeVisible();
  await expect(page.getByText(/Periode|Zyklus/)).toHaveCount(0);
  await page.goto('/profile');
  await openSetting(page, /^Zyklus/);
  // The server answers first, so a click and then the look at it
  await sheet(page).getByRole('radio', { name: /^Ja/ }).click();
  await expect(sheet(page).getByRole('radio', { name: /^Ja/ })).toBeChecked();
  await sheet(page).getByRole('button', { name: 'Periode hat begonnen' }).click();
  await sheet(page).getByLabel('Begonnen am').fill(inDays(-2));
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page)).toHaveCount(0);
  await page.goto('/profile?open=cycle');
  await expect(sheet(page).getByRole('button', { name: /^Periode/ })).toHaveCount(2);
  await picture(page, 'sheet-cycle');
  await sheet(page).getByRole('radio', { name: /^Nein/ }).click();
  await expect(sheet(page).getByRole('button', { name: /^Periode/ })).toHaveCount(0);
  await page.goto('/');
  await expect(card(page)).toBeVisible();
  await expect(page.getByText(/Periode|Zyklus/)).toHaveCount(0);
  await context.close();
});

test('challenges: ready ones switched off, an own one added and deleted', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Enno');
  await page.goto('/profile?open=challenges');
  const ready = sheet(page).getByRole('checkbox');
  await expect(ready.first()).toBeChecked();
  expect(await ready.count()).toBeGreaterThan(10);
  await ready.first().click();
  await expect(ready.first()).not.toBeChecked();
  await sheet(page).getByRole('button', { name: 'Eigene hinzufügen' }).click();
  await sheet(page).getByLabel('Was nimmst du dir vor?').fill('Zwei Liter trinken');
  await sheet(page).getByLabel('Wie oft am Tag?').selectOption('4');
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page).getByText('Zwei Liter trinken')).toBeVisible();
  await expect(sheet(page).getByText(/4-mal am Tag/)).toBeVisible();
  await picture(page, 'sheet-challenges');
  await page.reload();
  await expect(ready.first()).not.toBeChecked();
  await sheet(page).getByRole('button', { name: 'Löschen' }).click();
  await confirmDialog(page, 'Löschen');
  await expect(sheet(page).getByText('Zwei Liter trinken')).toHaveCount(0);
  await context.close();
});

test('with Garmin: the night after the impression, and how hard a session was', async ({ page, request }) => {
  test.skip(!GARMIN, 'needs the stand-in for Garmin (e2e/local.sh)');
  test.setTimeout(60_000);
  await withPlan(request);
  // Said before, by another test of this account or not: once more is the same
  expect((await request.put('/api/v1/balance/feeling', { data: { feeling: 4 } })).ok()).toBe(true);
  await page.goto('/');
  await openMorning(page);
  const night = card(page).locator('.stat').filter({ hasText: 'Schlaf' });
  await expect(night).toContainText(/\d:\d\d/);
  await expect(card(page).locator('.stat').filter({ hasText: 'Ruhepuls' })).toContainText('sonst');
  await picture(page, 'balance-garmin');

  // Counted by the watch: how far it is, as of when, and the way to ask again
  await onlyChallenges(request, ['steps']);
  const chosen = await request.put('/api/v1/balance/challenge', { data: { key: 'steps' } });
  expect(chosen.ok(), await chosen.text()).toBe(true);
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.reload();
  const challenge = page.getByRole('region', { name: 'Challenge des Tages' });
  await expect(challenge.getByText(/ von .*Schritte/)).toBeVisible();
  await expect(challenge.getByText(/Stand /)).toBeVisible();
  await expect(challenge.getByRole('button', { name: 'Jetzt abgleichen' })).toBeVisible();
  expect(await axeViolations(page, 'challenge of the watch')).toEqual([]);
  await picture(page, 'balance-challenge-watch');
  await request.delete('/api/v1/balance/challenge');
  await page.emulateMedia({ colorScheme: 'light' });

  const { activities } = (await (await request.get('/api/v1/activities?limit=1')).json()) as { activities: { id: number }[] };
  await page.goto(`/activities/${activities[0].id}`);
  await page.getByRole('button', { name: /^Anstrengung/ }).click();
  await page.getByRole('button', { name: '7 von 10' }).click();
  await expect(page.locator('.stat').filter({ hasText: 'Anstrengung' })).toContainText('7 von 10');
});

test('nobody else reads or changes any of it', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Pia');
  const created = await page.request.post('/api/v1/health-entries', { data: { kind: 'illness', start: inDays(0), well_on: null, severity: 'mild' } });
  expect(created.status(), await created.text()).toBe(201);
  const { entries } = (await created.json()) as { entries: { id: number }[] };
  // The administration is no way in either: `request` is the first account
  expect(((await (await request.get('/api/v1/health-entries')).json()) as { entries: { id: number }[] }).entries.map((entry) => entry.id)).not.toContain(entries[0].id);
  expect((await request.delete(`/api/v1/health-entries/${entries[0].id}`)).status()).toBe(404);
  const outside = await newRequest.newContext({ baseURL: process.env.E2E_BASE_URL, storageState: { cookies: [], origins: [] } });
  for (const path of ['balance', 'health-entries', 'challenges']) expect((await outside.get(`/api/v1/${path}`)).status(), path).toBe(401);
  await outside.dispose();
  await context.close();
});
