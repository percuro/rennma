import { expect, test, type Page } from '@playwright/test';
import { anonymousPage, APP_NAME, axeViolations, GARMIN, openSetting, withPlan, withTraining } from './helpers';

/** The pages of the signed-in app; with the stand-in for Garmin a new and an old activity among them. */
async function pagesOf(page: Page) {
  const pages = ['/', '/history', '/history?span=12w', '/history?span=year', '/profile', '/admin'];
  if (!GARMIN) return pages;
  await withTraining(page.request);
  const session = await withPlan(page.request);
  const rows = async (before: string) =>
    ((await (await page.request.get(`/api/v1/activities?limit=100${before}`)).json()) as { activities: { id: number; type_key: string }[]; next_before: string | null });
  const first = await rows('');
  let last = first;
  while (last.next_before) last = await rows(`&before=${encodeURIComponent(last.next_before)}`);
  const ride = first.activities.find((entry) => entry.type_key === 'indoor_cycling')!;
  return [
    ...pages, `/activities/${ride.id}`, `/activities/${last.activities.at(-1)!.id}`,
    '/plan', `/plan/sessions/${session}`, '/plan/setup', '/plan/review', '/recovery', '/recovery/dna', '/recovery/dna?span=12w', '/history/galaxy',
    '/plan/setup/goal', '/plan/setup/means', '/plan/setup/time', '/plan/setup/thresholds',
  ];
}

async function open(page: Page, path: string) {
  await page.goto(path);
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  await page.waitForLoadState('networkidle');
}

for (const scheme of ['light', 'dark'] as const) {
  test(`no accessibility violations in the ${scheme} scheme (WCAG 2.2 AA)`, async ({ page, browser }) => {
    test.setTimeout(120_000);
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    const found: string[] = [];
    for (const path of await pagesOf(page)) {
      await open(page, path);
      // The table with the numbers of twelve columns
      const table = page.getByText('Als Tabelle');
      if (await table.count()) await table.click();
      found.push(...(await axeViolations(page, path)));
    }
    const anonymous = await anonymousPage(browser);
    await anonymous.page.emulateMedia({ colorScheme: scheme });
    await open(anonymous.page, '/');
    found.push(...(await axeViolations(anonymous.page, 'login')));
    await anonymous.context.close();
    expect(found).toEqual([]);
  });
}

test('every page fits a window 320 px wide without scrolling sideways', async ({ page }) => {
  test.setTimeout(60_000);
  await page.setViewportSize({ width: 320, height: 640 });
  for (const path of await pagesOf(page)) {
    await open(page, path);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow, path).toBeLessThanOrEqual(0);
    // The numbers above the columns do not run into each other
    const collisions = await page.evaluate(() =>
      Array.from(document.querySelectorAll('.columns')).flatMap((chart) =>
        ['.value', '.axis'].flatMap((kind) => {
          const boxes = Array.from(chart.querySelectorAll(kind)).filter((label) => label.textContent).map((label) => {
            const range = document.createRange();
            range.selectNodeContents(label);
            return { text: label.textContent, ...range.getBoundingClientRect().toJSON() } as { text: string; left: number; right: number };
          });
          return boxes.filter((box, index) => index > 0 && boxes[index - 1].right > box.left).map((box) => box.text);
        })));
    expect(collisions, path).toEqual([]);
  }
});

test('the window title follows the page, the navigation follows the width', async ({ page }) => {
  await open(page, '/');
  await expect(page).toHaveTitle(`Heute · ${APP_NAME}`);
  await open(page, '/profile');
  await expect(page).toHaveTitle(`Profil · ${APP_NAME}`);
  await open(page, '/history');
  await expect(page).toHaveTitle(`Verlauf · ${APP_NAME}`);

  const places = page.getByRole('navigation', { name: 'Seiten' });
  const position = () => places.evaluate((element) => getComputedStyle(element).position);
  // Phone and tablet: at the bottom, within reach of the thumb; wide window: in the top bar
  await page.setViewportSize({ width: 390, height: 844 });
  await open(page, '/');
  expect(await position()).toBe('fixed');
  // Fixed to the window, not to the top bar around it
  const bar = (await places.boundingBox())!;
  expect(bar.y).toBeGreaterThan(844 / 2);
  expect(bar.y + bar.height).toBeGreaterThan(800);
  await expect(places.getByRole('link')).toHaveText(['Heute', 'Plan', 'Verlauf', 'Erholung']);
  await expect(places.getByRole('link', { name: 'Heute' })).toHaveAttribute('aria-current', 'page');
  // Light or dark by choice, on this device: also after a reload
  const background = () => page.evaluate(() => getComputedStyle(document.documentElement).backgroundColor);
  await page.emulateMedia({ colorScheme: 'light' });
  const light = await background();
  await open(page, '/profile');
  await (await openSetting(page, 'Darstellung Wie das Gerät')).getByRole('radio', { name: 'Dunkel' }).click();
  expect(await background()).not.toBe(light);
  await open(page, '/profile');
  expect(await background()).not.toBe(light);
  await (await openSetting(page, 'Darstellung Dunkel')).getByRole('radio', { name: 'Wie das Gerät' }).click();
  expect(await background()).toBe(light);
  await open(page, '/');
  await page.setViewportSize({ width: 1000, height: 800 });
  expect(await position()).toBe('static');
});

// E2E_SHOTS=<folder>: pictures of every place, light and dark, wide and on a phone, to look at by hand
test('pictures', async ({ page }) => {
  const folder = process.env.E2E_SHOTS;
  test.skip(!folder || !GARMIN, 'E2E_SHOTS is not set');
  test.setTimeout(180_000);
  const pages = await pagesOf(page);
  const name = (path: string) => (path === '/' ? 'today' : path.slice(1).replace(/\W+/g, '-'));
  for (const [view, width, scheme] of [['wide', 1100, 'light'], ['phone', 390, 'light'], ['phone-dark', 390, 'dark']] as const) {
    await page.setViewportSize({ width, height: 900 });
    await page.emulateMedia({ colorScheme: scheme, reducedMotion: 'reduce' });
    for (const path of pages) {
      await open(page, path);
      await page.screenshot({ path: `${folder}/${test.info().project.name}-${name(path)}-${view}.png`, fullPage: true });
    }
  }
});
