import { expect, test } from '@playwright/test';
import { closeSheet, openSetting, sheet } from './helpers';

test('switch the interface to English and back', async ({ page, request }) => {
  const saved = async () => ((await (await request.get('/api/v1/auth/me')).json()) as { locale: string | null }).locale;
  await page.goto('/profile');
  const language = await openSetting(page, 'Sprache');
  // A choice is saved at once
  await language.getByRole('radio', { name: 'English' }).click();
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  await expect.poll(saved).toBe('en');
  await language.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Profile' })).toBeVisible();

  await page.goto('/');
  await expect(page).toHaveTitle(/^Today · /);

  await page.goto('/profile');
  await (await openSetting(page, 'Language')).getByRole('radio').first().click();
  await closeSheet(page);
  await expect(page.getByRole('heading', { level: 1, name: 'Profil', exact: true })).toBeVisible();
  // Saved on the server, not only shown: the tests after this one read German
  await expect.poll(saved).toBeNull();
});

test('a setting opens and closes with the keyboard, and has an address', async ({ page }) => {
  await page.goto('/profile');
  const row = page.getByRole('button', { name: /^Geräte/ });
  await row.focus();
  await page.keyboard.press('Enter');
  await expect(sheet(page).getByText('dieses Gerät')).toBeVisible();
  await expect(page).toHaveURL(/\?open=devices$/);
  await page.reload();
  await expect(sheet(page).getByText('dieses Gerät')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(sheet(page)).toHaveCount(0);
  await expect(page).toHaveURL(/\/profile$/);
  // An address that leads nowhere opens nothing
  await page.goto('/profile?open=nothing');
  await expect(row).toBeVisible();
  await expect(sheet(page)).toHaveCount(0);
});

test('the name is changed in its sheet', async ({ page, request }) => {
  const { display_name: before } = (await (await request.get('/api/v1/auth/me')).json()) as { display_name: string };
  await page.goto('/profile');
  const name = await openSetting(page, /^Name/);
  await name.getByLabel('Dein Anzeigename').fill('Anna Muster');
  await name.getByRole('button', { name: 'Speichern' }).click();
  await expect(sheet(page)).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Name Anna Muster' })).toBeVisible();
  expect((await request.patch('/api/v1/auth/me', { data: { display_name: before } })).status()).toBe(200);
});
