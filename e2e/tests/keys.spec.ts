import { expect, request as newRequest, test } from '@playwright/test';
import { axeViolations, confirmDialog, inDays, openSetting, uniqueName } from './helpers';

test('a key for another app reads the training days, and nothing after it is revoked', async ({ page, baseURL }) => {
  const label = uniqueName('Startseite');
  await page.goto('/profile');
  const section = await openSetting(page, 'Schlüssel für andere Apps');
  await section.getByRole('button', { name: 'Neuen Schlüssel erstellen' }).click();
  await section.getByLabel('Wofür?').fill(label);
  await section.getByRole('button', { name: 'Schlüssel erstellen' }).click();
  const field = section.getByLabel('Der neue Schlüssel');
  await expect(field).toHaveValue(/^ak_/);
  expect(await axeViolations(page, 'profile with a new key')).toEqual([]);
  const key = await field.inputValue();

  // Another app: no cookie, no CSRF header
  const otherApp = await newRequest.newContext({ baseURL, storageState: { cookies: [], origins: [] }, extraHTTPHeaders: {} });
  const read = (path: string) => otherApp.get(`/api/v1/${path}`, { headers: { Authorization: `Bearer ${key}` } });
  const day = await read('overview/today');
  expect(day.status()).toBe(200);
  const today = (await day.json()) as { date: string; last_days: unknown[] };
  expect(Math.abs(Date.parse(today.date) - Date.parse(inDays(0)))).toBeLessThanOrEqual(86_400_000);
  expect(today.last_days).toHaveLength(28);
  expect(((await (await read('overview/days')).json()) as { days: unknown[] }).days).toHaveLength(7);
  expect(((await (await read('overview/workouts')).json()) as { workouts: unknown[] }).workouts).toBeInstanceOf(Array);
  expect((await read('activities')).status()).toBe(403);

  await section.getByRole('button', { name: 'Fertig' }).click();
  // The list learns of the use when it is loaded again; the sheet stays open
  await page.reload();
  const row = section.getByRole('listitem').filter({ hasText: label });
  await expect(row).toContainText('zuletzt benutzt am');
  await row.getByRole('button', { name: 'Widerrufen' }).click();
  await confirmDialog(page, 'Widerrufen');
  await expect(row).toHaveCount(0);
  expect((await read('overview/today')).status()).toBe(401);
  await otherApp.dispose();
});
