import { expect, test, type Page } from '@playwright/test';
import { closeSheet, confirmDialog, GARMIN, garminKey, inDays, joinByInvite, openSetting, sheet, tellGarmin, withTraining } from './helpers';

test.skip(!GARMIN, 'needs the stand-in for Garmin (e2e/local.sh)');

async function enterKey(page: Page, key: string, expires: string) {
  const card = sheet(page);
  await card.getByLabel('Schlüssel von Garmin').fill(key);
  await card.getByLabel('Läuft ab am').fill(expires);
  await card.getByRole('button', { name: 'Verbinden', exact: true }).click();
}

test('from the first visit to the first activities', async ({ browser, request }) => {
  // The first sync also reads four weeks of nights, at one request a second
  test.setTimeout(60_000);
  const { context, page } = await joinByInvite(browser, request, 'Robin');
  await expect(page.getByRole('heading', { name: 'Verbinde deine Uhr' })).toBeVisible();
  await page.getByRole('link', { name: 'Garmin verbinden' }).click();
  await expect(sheet(page).getByText('Verbinde deine Uhr')).toBeVisible();

  // A key Garmin does not know is not stored
  await enterKey(page, 'wrong-key-0000', inDays(100));
  await expect(sheet(page).getByRole('alert')).toContainText('nimmt diesen Schlüssel nicht an');
  await expect(sheet(page).getByText('Deine Uhr ist verbunden')).toHaveCount(0);

  const key = garminKey('few');
  await enterKey(page, key, inDays(100));
  await expect(sheet(page).getByText('Deine Uhr ist verbunden')).toBeVisible();
  await expect(sheet(page).getByText(`Schlüssel endet auf …${key.slice(-4)}`)).toBeVisible();
  // With the date while it is not the same day here (UTC) and where the app is
  await expect(sheet(page).getByText(/· abgeglichen (.+ )?\d\d:\d\d/)).toBeVisible({ timeout: 15_000 });

  // Today and the list fill without a reload
  await closeSheet(page);
  await expect(page.getByRole('button', { name: /^Garmin Verbunden, Schlüssel gilt bis/ })).toBeVisible();
  await page.getByRole('link', { name: 'Heute' }).click();
  await expect(page.getByText('seit Montag', { exact: true })).toBeVisible();
  await expect(page.getByText('Laufen 0:40 h').first()).toBeAttached();
  await page.getByRole('link', { name: 'Verlauf', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Nach Sportart' })).toBeVisible();
  await page.locator('a[href^="/activities/"]').first().click();
  await expect(page.getByRole('heading', { level: 1, name: 'Laufen' })).toBeVisible();
  await expect(page.getByText('Zeit in Pulszonen')).toBeVisible();
  // Back to where the row was tapped
  await page.getByRole('main').getByRole('link', { name: 'Verlauf' }).click();
  await expect(page).toHaveURL(/\/history$/);
  await context.close();
});

test('new activities come with "Jetzt abgleichen"; a failure is said and what is here stays', async ({ browser, request }) => {
  test.setTimeout(90_000);
  const { context, page } = await joinByInvite(browser, request, 'Noa');
  const key = garminKey('few');
  await page.goto('/profile');
  await openSetting(page, 'Garmin Nicht verbunden');
  await enterKey(page, key, inDays(100));
  await expect(sheet(page).getByText('Deine Uhr ist verbunden')).toBeVisible();
  await page.goto('/history');
  await expect(page.locator('a[href^="/activities/"]').first()).toBeVisible({ timeout: 15_000 });
  const button = page.getByRole('button', { name: 'Jetzt abgleichen' });

  // Right after a sync another one is not asked for: Garmin is left alone for ten seconds
  const syncUntil = (text: string) =>
    expect(async () => {
      if (await button.isEnabled()) await button.click();
      await expect(page.getByText(text)).toBeVisible({ timeout: 4_000 });
    }).toPass({ timeout: 40_000 });

  await tellGarmin(request, key, { add: true });
  await syncUntil('Yoga');
  await tellGarmin(request, key, { down: true });
  await syncUntil('Garmin antwortet gerade nicht');
  await expect(page.getByText('Yoga')).toBeVisible();
  await context.close();
});

test('a key that ends soon is announced; removing it keeps the activities', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Kai');
  await page.goto('/profile?open=garmin');
  await enterKey(page, garminKey('few'), inDays(5));
  await expect(sheet(page).getByText('läuft in 5 Tagen ab')).toBeVisible();
  await page.goto('/');
  await expect(page.getByText('läuft in 5 Tagen ab')).toBeVisible();
  await page.getByRole('link', { name: 'Erneuern' }).click();

  await sheet(page).getByRole('button', { name: 'Ablaufdatum ändern' }).click();
  await sheet(page).getByLabel('Läuft ab am').fill(inDays(300));
  await sheet(page).getByRole('button', { name: 'Speichern' }).click();
  await expect(page.getByText('läuft in 5 Tagen ab')).toHaveCount(0);

  await expect.poll(async () => ((await (await page.request.get('/api/v1/garmin')).json()) as { activities: number }).activities).toBeGreaterThan(0);
  await sheet(page).getByRole('button', { name: 'Schlüssel entfernen' }).click();
  await confirmDialog(page, 'Schlüssel entfernen');
  await expect(sheet(page).getByLabel('Schlüssel von Garmin')).toBeVisible();
  await page.goto('/');
  await expect(page.getByText('Garmin ist nicht verbunden.')).toBeVisible();
  await expect(page.getByText('seit Montag', { exact: true })).toBeVisible();
  await context.close();
});

test('over a year of training: the spans, older pages and an old session; nobody else sees it', async ({ browser, page, request }) => {
  test.setTimeout(60_000);
  await withTraining(request);
  await page.goto('/history');
  await expect(page.getByText('Stunden je Woche')).toBeVisible();
  await expect(page.locator('.columns > li')).toHaveCount(4);
  await page.getByRole('button', { name: '12 Wochen' }).click();
  await expect(page.locator('.columns > li')).toHaveCount(12);
  await page.getByRole('button', { name: 'Jahr' }).click();
  await expect(page.getByText('Stunden je Monat')).toBeVisible();
  await page.getByText('Als Tabelle').click();
  await expect(page.locator('tbody tr')).toHaveCount(12);
  // The span survives a reload
  await page.reload();
  await expect(page.getByRole('button', { name: 'Jahr' })).toHaveAttribute('aria-pressed', 'true');

  const rows = page.locator('a[href^="/activities/"]');
  await expect(rows).toHaveCount(30);
  const newest = await rows.first().getAttribute('href');
  await page.getByRole('button', { name: 'Ältere laden' }).click();
  await expect(rows).toHaveCount(60);

  // An activity from before Garmin had zones
  let before: string | null = '';
  let oldest = 0;
  while (before !== null) {
    const answer: { activities: { id: number }[]; next_before: string | null } = await (await request.get(`/api/v1/activities?limit=100${before && `&before=${encodeURIComponent(before)}`}`)).json();
    oldest = answer.activities.at(-1)!.id;
    before = answer.next_before;
  }
  await page.goto(`/activities/${oldest}`);
  await expect(page.getByText('Garmin hat zu dieser Einheit keine Pulszonen.')).toBeVisible();
  await expect(page.getByText('Dazu hat Garmin keine Werte')).toBeVisible();

  const other = await joinByInvite(browser, request, 'Luca');
  await other.page.goto(newest!);
  await expect(other.page.getByText('Diese Aktivität gibt es nicht (mehr).')).toBeVisible();
  await other.context.close();
});
