import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import AxeBuilder from '@axe-core/playwright';
import { expect, test, type APIRequestContext, type Browser, type Page } from '@playwright/test';

/** The product name, from the same file the app is built with. */
export const APP_NAME = (JSON.parse(readFileSync(join(import.meta.dirname, '../../brand.json'), 'utf8')) as { name: string }).name;

let counter = 0;

/** Unique name per test run, so tests never see each other's data. */
export function uniqueName(prefix: string): string {
  counter += 1;
  return `${prefix} ${Date.now().toString(36)}${counter}`;
}

async function created<T>(response: Awaited<ReturnType<APIRequestContext['post']>>): Promise<T> {
  expect(response.status(), await response.text()).toBe(201);
  return (await response.json()) as T;
}

export const OTHER_PASSWORD = 'e2e-password-456';

/** A one-time link to create an account on the instance (PUBLIC_URL/invite#<token>). */
export async function invitation(request: APIRequestContext, note = uniqueName('für')) {
  return created<{ url: string; expires_at: string }>(await request.post('/api/v1/admin/invitations', { data: { note } }));
}

/** A fresh browser without the e2e account's session. */
export async function anonymousPage(browser: Browser) {
  const context = await browser.newContext({ storageState: { cookies: [], origins: [] }, locale: 'de-AT' });
  return { context, page: await context.newPage() };
}

/** Fills the account form of the invitation and registration pages. */
export async function fillAccount(page: Page, name: string, username: string) {
  await page.getByLabel('Dein Name').fill(name);
  await page.getByLabel('Benutzername').fill(username);
  await page.getByLabel('Passwort (mind. 12 Zeichen)').fill(OTHER_PASSWORD);
  await page.getByLabel('Passwort wiederholen').fill(OTHER_PASSWORD);
}

export function uniqueUsername(): string {
  return uniqueName('user').replace(' ', '-').toLowerCase();
}

/** Registers a second person through an invitation link in a separate browser context. */
export async function joinByInvite(browser: Browser, request: APIRequestContext, name: string) {
  const invite = await invitation(request);
  const { context, page } = await anonymousPage(browser);
  const username = uniqueUsername();
  await page.goto(invite.url);
  await fillAccount(page, name, username);
  await page.getByRole('button', { name: 'Zugang anlegen' }).click();
  await expect(page.getByRole('link', { name: 'Profil', exact: true })).toBeVisible();
  // WebKit reports the change of address a moment later; a goto() right now would run into it
  await page.waitForURL((url) => url.pathname === '/');
  return { context, page, username };
}

/** Confirms the app's own confirmation dialog (it replaces window.confirm). */
export async function confirmDialog(page: Page, button: string | RegExp) {
  // A sheet below it is a dialog too
  const dialog = page.locator('dialog.dialog');
  await expect(dialog).toBeVisible();
  await dialog.getByRole('button', { name: button }).click();
  await expect(dialog).toBeHidden();
}

/** The sheet that is open over the page: a setting, a person, the details behind a tile. */
export const sheet = (page: Page) => page.locator('dialog.sheet');

/** Taps a row of the profile or the administration, found by its name; the sheet it opens. */
export async function openSetting(page: Page, name: string | RegExp) {
  await page.getByRole('main').getByRole('listitem').getByRole('button', { name }).first().click();
  await expect(sheet(page)).toBeVisible();
  return sheet(page);
}

export async function closeSheet(page: Page) {
  await sheet(page).getByRole('button', { name: 'Schließen' }).click();
  await expect(sheet(page)).toHaveCount(0);
}

/**
 * Mails of the instance, written as files when it runs with MAIL_DIR (see docs/development.md).
 * E2E_MAIL_DIR is that directory as seen from the tests; without it, mail tests are skipped.
 */
export const MAIL_DIR = process.env.E2E_MAIL_DIR;

export interface Mail {
  to: string;
  subject: string;
  body: string;
  link: string | null;
}

function decodeQuotedPrintable(text: string): string {
  const bytes = text.replace(/=\r?\n/g, '').replace(/=([0-9A-F]{2})/g, (_, hex: string) => String.fromCharCode(parseInt(hex, 16)));
  return Buffer.from(bytes, 'latin1').toString('utf8');
}

/** Header values like "=?utf-8?q?f=C3=BCr?=" (RFC 2047). */
function decodeHeader(value: string): string {
  return value
    .replace(/\?=\s+=\?/g, '?==?')
    .replace(/=\?utf-8\?([qb])\?(.*?)\?=/gi, (_, kind: string, text: string) =>
      kind.toLowerCase() === 'b'
        ? Buffer.from(text, 'base64').toString('utf8')
        : decodeQuotedPrintable(text.replace(/_/g, ' ')),
    );
}

export function mailsTo(address: string): Mail[] {
  if (!MAIL_DIR) return [];
  return readdirSync(MAIL_DIR)
    .filter((name) => name.endsWith('.eml'))
    .sort()
    .map((name) => {
      const raw = readFileSync(join(MAIL_DIR, name), 'utf8');
      const [folded, ...rest] = raw.split(/\r?\n\r?\n/);
      const head = folded.replace(/\r?\n[ \t]+/g, ' ');
      const header = (key: string) => decodeHeader(head.match(new RegExp(`^${key}: (.*)$`, 'mi'))?.[1].trim() ?? '');
      const body = decodeQuotedPrintable(rest.join('\n\n'));
      return { to: header('To'), subject: header('Subject'), body, link: body.match(/https?:\/\/\S+\/invite#[A-Za-z0-9_-]+/)?.[0] ?? null };
    })
    .filter((mail) => mail.to === address);
}

/** Waits for the next mail to an address (after `seen` earlier ones). */
export async function nextMail(address: string, seen = 0): Promise<Mail> {
  await expect.poll(() => mailsTo(address).length, { timeout: 10_000 }).toBeGreaterThan(seen);
  return mailsTo(address)[seen];
}

export function uniqueEmail(): string {
  return `${uniqueUsername()}@example.org`;
}

export const WCAG_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];

/** WCAG 2.2 AA violations of what the page shows now, as "label: rule (count) first element". */
export async function axeViolations(page: Page, label: string): Promise<string[]> {
  // From the top: content scrolled under the sticky top bar would count as covered by its buttons
  await page.evaluate(() => window.scrollTo(0, 0));
  const result = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  return result.violations.map((v) => `${label}: ${v.id} (${v.nodes.length}) ${v.nodes[0].target.join(' ')}`);
}

// --- Garmin: the stand-in from e2e/stubs/garmin.py ---------------------------------------------

/** Where the stand-in runs; the instance reads from it (GARMIN_URL). Without it these tests are skipped. */
export const GARMIN = process.env.E2E_GARMIN;

/** full: over a year of training; few: only the last days. Each key is a person of its own. */
export function garminKey(kind: 'full' | 'few'): string {
  return `e2e-${kind}-${uniqueUsername()}`;
}

/** Lets Garmin fail for this key (or answer again), or adds a yoga session of today. */
export async function tellGarmin(request: APIRequestContext, key: string, wish: { down?: boolean; add?: boolean }) {
  const response = await request.put(`${GARMIN}/_e2e`, { data: { key, ...wish }, headers: { Origin: '' } });
  expect(response.status()).toBe(200);
}

/** An ISO day from now, in the instance's zone (Europe/Vienna). */
export function inDays(days: number): string {
  return new Date(Date.now() + days * 86_400_000).toLocaleDateString('sv-SE', { timeZone: process.env.E2E_TIMEZONE ?? 'Europe/Vienna' });
}

/** E2E_SHOTS=<folder>: a picture of this moment on a phone, to look at by hand; otherwise nothing. */
export async function picture(page: Page, name: string) {
  const folder = process.env.E2E_SHOTS;
  if (!folder) return;
  const before = page.viewportSize();
  await page.setViewportSize({ width: 390, height: 900 });
  await page.screenshot({ path: `${folder}/${test.info().project.name}-${name}.png`, fullPage: true, animations: 'disabled' });
  if (before) await page.setViewportSize(before);
}

export interface GarminState {
  state: string;
  busy: boolean;
  importing: boolean;
  activities: number;
}

const garminState = async (request: APIRequestContext) => (await (await request.get('/api/v1/garmin')).json()) as GarminState;

/** The e2e account with over a year of training, imported to the end. Only the first test waits for it. */
export async function withTraining(request: APIRequestContext): Promise<void> {
  const before = await garminState(request);
  if (before.state !== 'ok' || before.activities < 300) {
    const response = await request.put('/api/v1/garmin/key', { data: { key: garminKey('full'), expires_on: inDays(200) } });
    expect(response.status(), await response.text()).toBe(200);
  }
  await expect.poll(async () => {
    const { busy, importing } = await garminState(request);
    return busy || importing;
  }, { timeout: 30_000 }).toBe(false);
}

/** The e2e account with training, a goal and a plan for this and the next week; the id of a session to come. */
export async function withPlan(request: APIRequestContext): Promise<number> {
  if (GARMIN) await withTraining(request);
  const send = async (method: 'put' | 'post', path: string, data: object) => {
    const response = await request[method](`/api/v1/plan/${path}`, { data });
    expect(response.ok(), await response.text()).toBe(true);
    return (await response.json()) as { week: { sessions: { id: number }[] } | null };
  };
  const { goal } = (await (await request.get('/api/v1/plan/setup')).json()) as { goal: object | null };
  if (!goal) {
    await send('put', 'profile', {
      hours_now: 5, hours_peak: 8, days: [0, 1, 2, 3, 4, 5, 6], long_day: 5, thresholds: {},
      means: [{ modality: 'run' }, { modality: 'bike', max_sessions: 2 }, { modality: 'strength', max_sessions: 1 }],
    });
    await send('put', 'goal', { sport: 'running', format: 'half', day: inDays(112), name: 'Musterlauf' });
  }
  const { today } = (await (await request.get('/api/v1/plan')).json()) as { today: string };
  const next = new Date(`${today}T12:00:00Z`);
  next.setUTCDate(next.getUTCDate() + 7 - ((next.getUTCDay() + 6) % 7));
  const { week } = await send('post', 'weeks', { start: next.toISOString().slice(0, 10) });
  return week!.sessions[0].id;
}

/** Set by CI (and local runs) when Dex runs next to the instance; see e2e/oidc/dex.yaml. */
export const OIDC = process.env.E2E_OIDC === '1';

/** Log in on Dex's own page; the browser then returns to the app. */
export async function dexLogin(page: Page, email: string) {
  await page.locator('#login').fill(email);
  await page.locator('#password').fill('password');
  await page.locator('#submit-login').click();
}

/**
 * Both projects (chromium, webkit) run the same tests against the same Dex users:
 * remove accounts that earlier runs linked, and the e2e account's own link.
 */
export async function forgetProviderAccounts(admin: APIRequestContext) {
  const me = (await (await admin.get('/api/v1/auth/me')).json()) as { id: number };
  const users = (await (await admin.get('/api/v1/admin/users')).json()) as { id: number; oidc_linked?: boolean }[];
  for (const user of users.filter((u) => u.oidc_linked)) {
    const response = user.id === me.id
      ? await admin.delete('/api/v1/account/oidc', { data: { password: process.env.E2E_PASSWORD ?? 'e2e-password-123' } })
      : await admin.delete(`/api/v1/admin/users/${user.id}`);
    expect(response.status(), await response.text()).toBe(204);
  }
}
