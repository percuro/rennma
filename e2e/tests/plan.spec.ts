import { expect, request as newRequest, test, type Page } from '@playwright/test';
import { axeViolations, confirmDialog, GARMIN, inDays, joinByInvite, withPlan } from './helpers';

const sessions = (page: Page) => page.getByRole('region', { name: 'Einheiten der Woche' }).locator('a[href^="/plan/sessions/"]');

test('from the goal to the sessions of the week', async ({ browser, request }) => {
  test.setTimeout(60_000);
  const { context, page } = await joinByInvite(browser, request, 'Mika');
  await page.getByRole('navigation', { name: 'Seiten' }).getByRole('link', { name: 'Plan' }).click();
  await expect(page.getByRole('heading', { name: 'Worauf trainierst du?' })).toBeVisible();
  await page.getByRole('link', { name: 'Plan anlegen' }).click();

  await page.getByLabel('Sportart').selectOption({ label: 'Laufen' });
  await page.getByLabel('Distanz').selectOption({ label: '10 km' });
  await page.getByLabel('Datum').fill(inDays(120));
  await page.getByLabel('Name', { exact: true }).fill('Musterlauf');
  // Without a sport for endurance there is no plan
  await page.getByRole('button', { name: 'Speichern und planen' }).click();
  await expect(page.getByRole('alert')).toHaveText('Wähle mindestens eine Ausdauersportart.');
  await page.getByRole('checkbox', { name: 'Laufen' }).check();
  const days = page.getByRole('group', { name: 'An welchen Tagen geht es?' });
  while (await days.getByRole('button', { pressed: false }).count()) await days.getByRole('button', { pressed: false }).first().click();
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
  await page.getByRole('button', { name: 'Ziel entfernen' }).click();
  await confirmDialog(page, 'Ziel entfernen');
  await expect(page.getByRole('heading', { name: 'Worauf trainierst du?' })).toBeVisible();
  await context.close();
});

test('the feed for a calendar opens nothing else; a session is a file', async ({ page, request, baseURL }) => {
  await withPlan(request);
  await page.goto('/plan/setup');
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
