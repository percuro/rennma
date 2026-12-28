import { createECDH } from 'node:crypto';
import { expect, test, type Page } from '@playwright/test';
import { axeViolations, closeSheet, confirmDialog, joinByInvite, openSetting, picture, sheet } from './helpers';

/**
 * Real delivery needs a push service (Google, Apple, Mozilla); the backend tests cover sending against a
 * mocked one. Here PushManager is stubbed: it hands out subscriptions on push.invalid, which the instance
 * allows (PUSH_ALLOWED_HOSTS). That domain never resolves, so a test notification fails visibly.
 */
async function stubPushManager(page: Page, answer: NotificationPermission = 'granted') {
  const p256dh = createECDH('prime256v1').generateKeys().toString('base64url');
  await page.addInitScript(({ key, answer }) => {
    if (typeof PushManager === 'undefined') return;
    // Kept over a reload, like in a browser; headless Chromium reports "denied" whatever was granted
    const kept = (name: string) => localStorage.getItem(`e2e.${name}`);
    Object.defineProperty(Notification, 'permission', { get: () => kept('permission') ?? 'default' });
    Notification.requestPermission = async () => {
      localStorage.setItem('e2e.permission', answer);
      return answer;
    };
    const fake = (endpoint: string) =>
      ({
        endpoint,
        options: { applicationServerKey: null, userVisibleOnly: true },
        toJSON: () => ({ endpoint, keys: { p256dh: key, auth: 'MDEyMzQ1Njc4OWFiY2RlZg' } }),
        unsubscribe: async () => {
          localStorage.removeItem('e2e.endpoint');
          return true;
        },
      }) as unknown as PushSubscription;
    PushManager.prototype.getSubscription = async () => {
      const endpoint = kept('endpoint');
      return endpoint ? fake(endpoint) : null;
    };
    PushManager.prototype.subscribe = async () => {
      const endpoint = `https://push.invalid/e2e/${crypto.randomUUID()}`;
      localStorage.setItem('e2e.endpoint', endpoint);
      return fake(endpoint);
    };
  }, { key: p256dh, answer });
}

const devices = async (page: Page) =>
  (await (await page.request.get('/api/v1/push/subscriptions')).json()) as { morning: boolean; evening: boolean }[];

const row = (page: Page) => page.getByRole('main').getByRole('button', { name: /^Mitteilungen/ });

test('morning and evening on their own, and off again', async ({ browser, request }, testInfo) => {
  test.skip(testInfo.project.name !== 'chromium', 'needs the Push API');
  const { context, page } = await joinByInvite(browser, request, 'Nora');
  await stubPushManager(page);
  await page.goto('/profile');
  await expect(row(page)).toContainText('Auf diesem Gerät aus');
  await openSetting(page, /^Mitteilungen/);
  const morning = sheet(page).getByRole('checkbox', { name: /^Morgens/ });
  const evening = sheet(page).getByRole('checkbox', { name: /^Abends/ });
  await expect(morning).not.toBeChecked();
  await expect(evening).toBeEnabled();
  expect(await axeViolations(page, 'notifications')).toEqual([]);

  await evening.click();
  await expect(evening).toBeChecked();
  await expect(morning).not.toBeChecked();
  expect(await devices(page)).toMatchObject([{ morning: false, evening: true }]);
  await morning.click();
  await expect(morning).toBeChecked();
  await picture(page, 'notifications');

  // push.invalid does not exist: it says so
  await sheet(page).getByRole('button', { name: 'Probe schicken' }).click();
  await expect(sheet(page).getByRole('alert')).toContainText('ging nicht hinaus');

  await closeSheet(page);
  await page.reload();
  await expect(row(page)).toContainText('Auf diesem Gerät morgens und abends');
  await openSetting(page, /^Mitteilungen/);
  await morning.click();
  await expect(morning).not.toBeChecked();
  await evening.click();
  await expect(evening).not.toBeChecked();
  expect(await devices(page)).toEqual([]);
  await context.close();
});

test('the times of the day', async ({ browser, request }) => {
  const { context, page } = await joinByInvite(browser, request, 'Ole');
  await page.goto('/profile?open=notifications');
  await expect(sheet(page).getByLabel('Morgens spätestens')).toHaveValue('09:00');
  await sheet(page).getByLabel('Morgens spätestens').selectOption('07:30');
  await expect(sheet(page).getByLabel('Morgens spätestens')).toBeEnabled();
  await sheet(page).getByLabel('Abends um').selectOption('21:00');
  await expect(sheet(page).getByLabel('Abends um')).toBeEnabled();
  await page.reload();
  await expect(sheet(page).getByLabel('Morgens spätestens')).toHaveValue('07:30');
  await expect(sheet(page).getByLabel('Abends um')).toHaveValue('21:00');
  await context.close();
});

test('logging out ends them on this device', async ({ browser, request }, testInfo) => {
  test.skip(testInfo.project.name !== 'chromium', 'needs the Push API');
  const { context, page } = await joinByInvite(browser, request, 'Pia');
  await stubPushManager(page);
  await page.goto('/profile?open=notifications');
  await sheet(page).getByRole('checkbox', { name: /^Morgens/ }).click();
  await expect(sheet(page).getByRole('checkbox', { name: /^Morgens/ })).toBeChecked();
  expect(await page.evaluate(() => localStorage.getItem('e2e.endpoint'))).toContain('push.invalid');
  await closeSheet(page);
  await page.getByRole('main').getByRole('button', { name: 'Abmelden' }).click();
  await confirmDialog(page, 'Abmelden');
  await expect(page.getByLabel('Benutzername')).toBeVisible();
  await expect.poll(() => page.evaluate(() => localStorage.getItem('e2e.endpoint'))).toBeNull();
  await context.close();
});

test('without permission nothing is turned on', async ({ browser, request }, testInfo) => {
  test.skip(testInfo.project.name !== 'chromium', 'needs the Push API');
  const { context, page } = await joinByInvite(browser, request, 'Quin');
  await stubPushManager(page, 'denied');
  await page.goto('/profile?open=notifications');
  await sheet(page).getByRole('checkbox', { name: /^Morgens/ }).click();
  await expect(sheet(page)).toContainText('auf diesem Gerät gesperrt');
  await expect(sheet(page).getByRole('checkbox')).toHaveCount(0);
  expect(await devices(page)).toEqual([]);
  await context.close();
});

test('an iPhone in Safari is told to use the home screen', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === 'chromium', 'iPhone only');
  await page.goto('/profile?open=notifications');
  await expect(sheet(page)).toContainText('Zum Home-Bildschirm');
  await expect(sheet(page).getByRole('checkbox')).toHaveCount(0);
  // The times can be set from here all the same
  await expect(sheet(page).getByLabel('Abends um')).toBeEnabled();
  await picture(page, 'notifications-iphone');
});

test('what arrives is shown', async ({ browser, request }, testInfo) => {
  test.skip(testInfo.project.name !== 'chromium', 'delivered through the Chrome DevTools protocol');
  const { context, page } = await joinByInvite(browser, request, 'Rea');
  await page.goto('/profile');
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => undefined));
  const worker = context.serviceWorkers()[0] ?? (await context.waitForEvent('serviceworker'));
  // Headless Chromium shows no notifications: what the worker wants to show is noted instead
  await worker.evaluate(() => {
    const scope = globalThis as unknown as { registration: ServiceWorkerRegistration; shown: unknown[] };
    scope.shown = [];
    scope.registration.showNotification = async (title, options) => {
      scope.shown.push({ title, body: options?.body, tag: options?.tag, data: options?.data });
    };
  });
  const cdp = await context.newCDPSession(page);
  const registration = new Promise<string>((resolve) => {
    cdp.on('ServiceWorker.workerRegistrationUpdated', ({ registrations }) => {
      if (registrations.length > 0) resolve(registrations[0].registrationId);
    });
  });
  await cdp.send('ServiceWorker.enable');
  const push = { title: 'Deine Morgenbilanz', body: 'Sieh nach, was heute passt.', tag: 'balance', url: '/' };
  await cdp.send('ServiceWorker.deliverPushMessage', {
    origin: new URL(page.url()).origin,
    registrationId: await registration,
    data: JSON.stringify(push),
  });
  const { title, body, tag } = push;
  await expect
    .poll(() => worker.evaluate(() => (globalThis as unknown as { shown: unknown[] }).shown))
    .toEqual([{ title, body, tag, data: push }]);
  await context.close();
});
