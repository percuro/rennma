import { expect, request as newRequest, test, type Page } from '@playwright/test';
import { axeViolations, confirmDialog, GARMIN, inDays, joinByInvite, withPlan } from './helpers';

const sessions = (page: Page) => page.getByRole('region', { name: 'Einheiten der Woche' }).locator('a[href^="/plan/sessions/"]');

test('from the goal to the sessions of the week', async ({ browser, request }) => {
  test.setTimeout(60_000);
  const { context, page } = await joinByInvite(browser, request, 'Mika');
  await page.getByRole('navigation', { name: 'Seiten' }).getByRole('link', { name: 'Plan' }).click();
  await expect(page.getByRole('heading', { name: 'Worauf trainierst du?' })).toBeVisible();
  await page.getByRole('link', { name: 'Plan anlegen' }).click();

  // Step by step: what for, with what, how much and when, how hard
  const next = page.getByRole('button', { name: 'Weiter' });
  await expect(page.getByRole('heading', { name: 'Worauf?' })).toBeVisible();
  await page.getByRole('radio', { name: /^Auf ein Rennen/ }).check();
  await page.getByLabel('Sportart').selectOption({ label: 'Laufen' });
  await page.getByLabel('Distanz').selectOption({ label: '10 km' });
  await page.getByLabel('Datum', { exact: true }).fill(inDays(120));
  await page.getByLabel('Name', { exact: true }).fill('Musterlauf');
  await next.click();
  // Without a sport for endurance there is no plan
  await expect(page.getByRole('heading', { name: 'Womit?' })).toBeVisible();
  await next.click();
  await expect(page.getByRole('alert')).toHaveText('Wähle mindestens eine Ausdauersportart.');
  expect(await axeViolations(page, 'a step with a problem')).toEqual([]);
  await page.getByRole('checkbox', { name: 'Laufen' }).check();
  await next.click();
  const days = page.getByRole('group', { name: 'An welchen Tagen geht es?' });
  await expect(days).toBeVisible();
  while (await days.getByRole('button', { pressed: false }).count()) await days.getByRole('button', { pressed: false }).first().click();
  // Back and forth: nothing that was typed in is lost
  await page.getByRole('main').getByRole('link', { name: 'Zurück' }).click();
  await expect(page.getByRole('checkbox', { name: 'Laufen' })).toBeChecked();
  await next.click();
  await expect(days.getByRole('button', { pressed: false })).toHaveCount(0);
  await next.click();
  await page.getByLabel('Schwellentempo Laufen (min/km)').fill('4:45');
  await page.getByRole('button', { name: 'Speichern und planen' }).click();

  await expect(page).toHaveURL(/\/plan$/);
  await page.getByRole('link', { name: 'Woche danach' }).click();
  await page.getByRole('button', { name: 'Woche planen' }).click();
  await expect(sessions(page).first()).toBeVisible();
  const planned = await sessions(page).count();
  expect(planned).toBeGreaterThan(1);

  // Another day, by buttons
  await sessions(page).first().click();
  await page.getByRole('button', { name: 'Verschieben' }).click();
  expect(await axeViolations(page, 'session while moving')).toEqual([]);
  const target = page.getByRole('group', { name: 'Auf welchen Tag?' }).getByRole('button', { pressed: false }).last();
  const day = (await target.locator('.sr-only').textContent())!.replace(/^, /, '');
  await target.click();
  await expect(page.getByText(`${day} (verschoben)`)).toBeVisible();
  await expect(page.getByText('Warum diese Einheit?')).toBeVisible();

  // Left out and taken up again; ticked and not
  await page.getByRole('button', { name: 'Auslassen' }).click();
  await expect(page.locator('.state')).toHaveText('ausgelassen');
  await page.getByRole('button', { name: 'Wieder aufnehmen' }).click();
  await expect(page.locator('.state')).toHaveCount(0);
  await page.getByRole('button', { name: 'Abhaken' }).click();
  await expect(page.locator('.state')).toHaveText('erledigt');

  // Making the week anew leaves alone what the person decided
  await page.getByRole('main').getByRole('link', { name: 'Plan', exact: true }).click();
  await expect(sessions(page)).toHaveCount(planned);
  await page.getByRole('button', { name: 'Neu planen' }).click();
  await confirmDialog(page, 'Neu planen');
  await expect(sessions(page).filter({ hasText: 'erledigt' })).toHaveCount(1);

  // The goal is the first thing on the first page
  await page.getByRole('navigation', { name: 'Seiten' }).getByRole('link', { name: 'Heute' }).click();
  await page.getByRole('link', { name: 'Musterlauf: zum Plan' }).click();
  await page.getByRole('link', { name: 'Ziel und Training' }).click();
  await page.getByRole('link', { name: /^Ziel.*Musterlauf/ }).click();
  await page.getByRole('button', { name: 'Ziel entfernen' }).click();
  await confirmDialog(page, 'Ziel entfernen');
  // The training is known, so the app has something to suggest instead
  await expect(page.getByRole('region', { name: 'Vorschlag' })).toBeVisible();
  await context.close();
});

test('weeks without a race to aim at, and a race on the way', async ({ browser, request }) => {
  test.setTimeout(60_000);
  const { context, page } = await joinByInvite(browser, request, 'Lou');
  const profile = await page.request.put('/api/v1/plan/profile', {
    data: { hours_now: 5, hours_peak: 7, days: [0, 1, 2, 3, 4, 5, 6], long_day: 5, thresholds: {}, means: [{ modality: 'run' }, { modality: 'bike' }, { modality: 'swim' }] },
  });
  expect(profile.ok(), await profile.text()).toBe(true);

  // The app suggests something and says why; it can be chosen otherwise
  await page.goto('/plan');
  const card = page.getByRole('region', { name: 'Vorschlag' });
  await expect(card.getByRole('heading', { name: /Grundlage, 12 Wochen/ })).toBeVisible();
  await expect(card.getByText('Über deine letzten Wochen ist noch nichts bekannt', { exact: false })).toBeVisible();
  await card.getByRole('link', { name: 'Anders wählen' }).click();
  await expect(page.getByRole('radio', { name: /^Ohne Rennen/ })).toBeChecked();
  await page.getByLabel('Sportart').selectOption({ label: 'Triathlon' });
  await page.getByRole('radio', { name: /^Schwelle/ }).check();
  await expect(page.getByRole('button', { name: '8 Wochen' })).toHaveAttribute('aria-pressed', 'true');
  await page.getByText('Was weiß man über Schwelle?').click();
  expect(await axeViolations(page, 'choice of a focus')).toEqual([]);
  await page.getByRole('button', { name: 'bis auf weiteres' }).click();
  await page.getByRole('button', { name: 'Speichern und planen' }).click();
  await expect(page).toHaveURL(/\/plan\/setup$/);
  await expect(page.getByRole('link', { name: /Schwelle · Triathlon · bis auf weiteres/ })).toBeVisible();
  await page.getByRole('main').getByRole('link', { name: 'Plan', exact: true }).click();
  await expect(sessions(page).first()).toBeVisible();

  // A race beside it: the plan goes on, the day is the race's
  await page.getByRole('button', { name: 'Rennen eintragen' }).click();
  const sheet = page.getByRole('dialog', { name: 'Rennen eintragen' });
  await expect(sheet.getByLabel('Sportart')).toHaveValue('running');
  await sheet.getByLabel('Distanz').selectOption({ label: '10 km' });
  // A week from now is always in the week after this one
  await sheet.getByLabel('Datum').fill(inDays(7));
  await sheet.getByLabel('Name', { exact: true }).fill('Dorflauf');
  await sheet.getByLabel('Zeit, die du erwartest (h:mm)').fill('0:55');
  expect(await axeViolations(page, 'sheet of a race')).toEqual([]);
  await sheet.getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet).toBeHidden();
  await expect(page.getByRole('button', { name: /Dorflauf.*in 7 Tagen/ })).toBeVisible();
  await page.goto(`/plan?week=${inDays(7)}`);
  // On a Sunday evening the week may be there already
  const make = page.getByRole('button', { name: 'Woche planen' });
  const race = sessions(page).filter({ hasText: 'Rennen' });
  await expect(make.or(race)).toBeVisible();
  if (await make.isVisible()) await make.click();
  await race.click();
  await expect(page.getByRole('heading', { name: 'Dorflauf' })).toBeVisible();
  // It happens on its day
  await expect(page.getByRole('button', { name: 'Verschieben' })).toHaveCount(0);

  await page.getByRole('main').getByRole('link', { name: 'Plan', exact: true }).click();
  await page.getByRole('button', { name: /Dorflauf/ }).click();
  await page.getByRole('dialog', { name: 'Rennen ändern' }).getByRole('button', { name: 'Rennen löschen' }).click();
  // The question lies on top of the sheet
  await page.locator('dialog.dialog').getByRole('button', { name: 'Rennen löschen' }).click();
  await expect(page.getByRole('button', { name: /Dorflauf/ })).toHaveCount(0);
  await expect(sessions(page).filter({ hasText: 'Rennen' })).toHaveCount(0);

  // Looking back: this week goes on, there was no plan before it
  await page.goto('/plan');
  await page.getByRole('link', { name: /^Rückblick/ }).click();
  await expect(page.getByRole('region', { name: 'Die Woche in einem Satz' })).toContainText('Die Woche läuft');
  expect(await axeViolations(page, 'review')).toEqual([]);
  await page.getByRole('main').getByRole('link', { name: 'Plan', exact: true }).click();

  // And the end of it
  await page.getByRole('link', { name: 'Ziel und Training' }).click();
  await page.getByRole('link', { name: /^Schwerpunkt/ }).click();
  await page.getByRole('button', { name: 'Schwerpunkt beenden' }).click();
  await confirmDialog(page, 'Schwerpunkt beenden');
  await expect(page.getByRole('region', { name: 'Vorschlag' })).toBeVisible();
  await context.close();
});

test('the feed for a calendar opens nothing else; a session is a file', async ({ page, request, baseURL }) => {
  await withPlan(request);
  await page.goto('/plan/setup');
  await page.getByRole('button', { name: /^Plan im Kalender/ }).click();
  await page.getByRole('button', { name: 'Kalender-Adresse erstellen' }).click();
  const address = await page.getByLabel('Adresse des Kalenders').inputValue();
  expect(await axeViolations(page, 'setup with a feed')).toEqual([]);

  // As a calendar app: no cookie, no header
  const calendar = await newRequest.newContext({ baseURL, storageState: { cookies: [], origins: [] }, extraHTTPHeaders: {} });
  const feed = await calendar.get(address);
  expect(feed.status()).toBe(200);
  expect(feed.headers()['content-type']).toContain('text/calendar');
  expect(await feed.text()).toContain('BEGIN:VEVENT');
  const key = new URL(address).searchParams.get('key')!;
  for (const path of ['overview/today', 'plan', 'activities']) {
    const answer = await calendar.get(`/api/v1/${path}`, { headers: { Authorization: `Bearer ${key}` } });
    expect(answer.status(), path).toBeGreaterThanOrEqual(401);
  }
  await calendar.dispose();

  await page.goto(`/plan/sessions/${await withPlan(request)}`);
  const download = page.waitForEvent('download');
  await page.getByText('Aufs Gerät').click();
  await page.getByRole('link', { name: /^Datei für/ }).first().click();
  expect((await download).suggestedFilename()).toMatch(/\.\w{3,4}$/);
});

test('how one feels decides the readiness, not the plan', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Jona');
  await page.getByRole('navigation', { name: 'Seiten' }).getByRole('link', { name: 'Erholung' }).click();
  await expect(page.getByText('Noch offen')).toBeVisible();
  const feel = page.getByRole('group', { name: 'Wie fühlst du dich?' });
  await feel.getByRole('button', { name: '2: eher schlecht' }).click();
  await expect(page.getByText('Heute besser locker')).toBeVisible();
  await expect(page.getByText('Beruht auf deinem Eindruck.')).toBeVisible();
  await feel.getByRole('button', { name: '4: gut' }).click();
  await expect(page.getByText('Bereit für das, was geplant ist')).toBeVisible();
  await page.reload();
  await expect(feel.getByRole('button', { name: '4: gut' })).toHaveAttribute('aria-pressed', 'true');
  await feel.getByRole('button', { name: '4: gut' }).click();
  await expect(page.getByText('Noch offen')).toBeVisible();
  await context.close();
});

test('the nights from Garmin, and a watch it is still learning', async ({ browser, page, request }) => {
  test.skip(!GARMIN, 'needs the stand-in for Garmin (e2e/local.sh)');
  test.setTimeout(60_000);
  await withPlan(request);
  await page.goto('/recovery');
  await expect(page.getByRole('region', { name: 'Schlaf' }).getByText('letzte Nacht')).toBeVisible();
  await expect(page.getByRole('region', { name: 'HRV' }).getByText(/Üblich sind \d+ bis \d+\./)).toBeVisible();
  await expect(page.getByRole('region', { name: 'Ruhepuls' }).getByText('Schläge pro Minute')).toBeVisible();
  await expect(page.getByRole('region', { name: 'Body Battery' }).getByText('von 100')).toBeVisible();

  // The two strands: a day is chosen with the keys, with the buttons or by a tap
  await page.getByRole('link', { name: /^Trainings-DNA/ }).click();
  await expect(page.getByRole('heading', { name: 'Trainings-DNA' })).toBeVisible();
  const strands = page.getByRole('slider', { name: 'Tag wählen' });
  const chosen = page.getByRole('region', { name: 'Der gewählte Tag' });
  await expect(strands).toHaveAttribute('aria-valuenow', '27');
  await strands.press('ArrowDown');
  await expect(strands).toHaveAttribute('aria-valuenow', '26');
  await chosen.getByRole('button', { name: 'Tag danach' }).click();
  await expect(chosen.getByRole('button', { name: 'Tag danach' })).toBeDisabled();
  const today = await chosen.getByRole('heading').textContent();
  await strands.click({ position: { x: 30, y: 60 } });
  await expect(chosen.getByRole('heading')).not.toHaveText(today!);
  await page.getByRole('button', { name: '12 Wochen' }).click();
  await expect(strands).toHaveAttribute('aria-valuemax', '83');

  const { context, page: other } = await joinByInvite(browser, request, 'Toni');
  const key = `e2e-few-${Date.now()}`;
  const response = await other.request.put('/api/v1/garmin/key', { data: { key, expires_on: inDays(100) } });
  expect(response.status(), await response.text()).toBe(200);
  await other.goto('/recovery');
  await expect(async () => {
    await other.reload();
    await expect(other.getByRole('region', { name: 'HRV' }).getByText('Garmin lernt noch')).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 30_000 });
  await expect(other.getByRole('region', { name: 'Body Battery' }).getByText('keine Daten', { exact: true })).toBeVisible();
  expect(await axeViolations(other, 'recovery with little data')).toEqual([]);
  await context.close();
});
