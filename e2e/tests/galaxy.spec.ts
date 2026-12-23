import { expect, test, type Page } from '@playwright/test';
import { axeViolations, GARMIN, joinByInvite, withTraining } from './helpers';

/** The training galaxy: every activity as a star and as a row, each opens its page and leads back. */
test.skip(!GARMIN, 'the stand-in for Garmin is not running');

/** The sum of the colours of a picture's middle: a sky without anything in it is nearly black. */
const lightOf = (page: Page, selector: string) =>
  page.locator(selector).evaluate(async (canvas: HTMLCanvasElement) => {
    // What WebGL drew is only there within the frame it was drawn in: a copy of the page would be black
    await new Promise(requestAnimationFrame);
    const copy = document.createElement('canvas');
    [copy.width, copy.height] = [40, 40];
    const context = copy.getContext('2d')!;
    context.drawImage(canvas, 0, 0, 40, 40);
    return context.getImageData(0, 0, 40, 40).data.reduce((sum, value, index) => (index % 4 === 3 ? sum : sum + value), 0);
  });

const drawable = (page: Page) => page.evaluate(() => document.createElement('canvas').getContext('webgl') !== null);

async function openGalaxy(page: Page) {
  await withTraining(page.request);
  await page.goto('/history/galaxy');
  await expect(page.locator('.galaxy').getByRole('heading', { level: 1, name: 'Trainings-Galaxie' })).toBeVisible();
}

test('from the history into the galaxy and back', async ({ page }) => {
  // The first drawing of a fresh WebKit without a graphics card takes up to half a minute
  test.slow();
  await withTraining(page.request);
  await page.goto('/history');
  const entry = page.getByRole('link', { name: /Trainings-Galaxie/ });
  await entry.scrollIntoViewIfNeeded();
  if (await drawable(page)) {
    await expect(page.locator('.sky-link .mini-sky[data-drawn]')).toBeVisible();
    expect(await lightOf(page, '.sky-link .mini-sky')).toBeGreaterThan(5_000);
  }
  await entry.click();
  await expect(page).toHaveURL('/history/galaxy');
  await expect(page.getByRole('heading', { level: 1, name: 'Trainings-Galaxie' })).toBeVisible();
  // The frame of the page is behind the sky and out of reach
  await expect(page.locator('.topbar')).toHaveAttribute('inert', '');
  await page.getByRole('link', { name: 'Zurück' }).click();
  await expect(page).toHaveURL('/history');
  await expect(page.locator('.topbar')).not.toHaveAttribute('inert');
});

test('filters, the time, a star, its training and back to the same star', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await openGalaxy(page);
  test.skip(!(await drawable(page)), 'this browser draws no WebGL');
  const count = page.locator('.gx-sum strong');
  const number = async () => Number((await count.innerText()).replace(/\D/g, ''));
  const all = await number();
  expect(all).toBeGreaterThan(300);

  await page.getByRole('button', { name: 'Laufen' }).click();
  expect(await number()).toBeLessThan(all);
  await page.getByRole('button', { name: 'Alle Sportarten' }).click();
  // Halfway through the time there were fewer
  const time = page.getByRole('slider', { name: 'Zeitpunkt' });
  await time.fill('500');
  expect(await number()).toBeLessThan(all * 0.7);
  await time.fill('1000');
  expect(await number()).toBe(all);

  // Enter picks the newest one
  await page.locator('.galaxy canvas').press('Enter');
  const card = page.locator('.gx-card');
  const training = card.getByRole('link', { name: 'Training öffnen' });
  const newest = await training.getAttribute('href');
  expect(newest).toMatch(/^\/activities\/\d+$/);
  await expect(card.getByRole('button', { name: 'Danach' })).toBeDisabled();
  await card.getByRole('button', { name: 'Davor' }).click();
  await expect(training).not.toHaveAttribute('href', newest!);
  const chosen = (await training.getAttribute('href'))!;
  const address = `/history/galaxy?star=${chosen.split('/').at(-1)}`;
  await expect(page).toHaveURL(address);
  expect(await axeViolations(page, 'galaxy with a star')).toEqual([]);

  // Its page says where it leads back to: the same star, by its own link and by the browser's
  await training.click();
  await expect(page).toHaveURL(chosen);
  await page.getByRole('main').getByRole('link', { name: 'Trainings-Galaxie' }).click();
  await expect(page).toHaveURL(address);
  await expect(training).toHaveAttribute('href', chosen);
  await page.goBack();
  await expect(page).toHaveURL(chosen);
  await page.goBack();
  await expect(page).toHaveURL(address);
  await expect(training).toHaveAttribute('href', chosen);

  // It stands in the middle: a tap there finds it again. The focus is on the page, not in the sky
  await expect(page.locator('.gx-tags circle')).toHaveAttribute('cx', /\d/);
  await page.keyboard.press('Escape');
  await expect(card).toBeHidden();
  await expect(page).toHaveURL('/history/galaxy');
  const ring = await page.locator('.gx-tags circle').evaluate((circle) => [circle.getAttribute('cx'), circle.getAttribute('cy')].map(Number));
  await page.mouse.click(ring[0], ring[1]);
  await expect(training).toHaveAttribute('href', chosen);
  await page.keyboard.press('Escape');
  await page.keyboard.press('Escape');
  await expect(page).toHaveURL('/history');
});

test('a finger turns it, wheel and keys zoom, the years play', async ({ page, isMobile }) => {
  await openGalaxy(page);
  test.skip(!(await drawable(page)), 'this browser draws no WebGL');
  expect(await lightOf(page, '.galaxy canvas')).toBeGreaterThan(5_000);
  const month = page.locator('.gx-tags span').first();
  const before = await month.getAttribute('style');
  const { width, height } = page.viewportSize()!;
  await page.mouse.move(width / 2, height / 2);
  await page.mouse.down();
  await page.mouse.move(width / 2 + 90, height / 2 + 60, { steps: 6 });
  await page.mouse.up();
  await expect(month).not.toHaveAttribute('style', before!);
  // Near enough the months give way to the years
  await page.getByRole('button', { name: 'Ansicht von oben zeigen' }).click();
  await expect(month).toHaveCSS('opacity', /0\.[7-9]|1/);
  await page.mouse.move(width / 2, height / 2);
  // A phone has no wheel
  if (isMobile) for (let times = 0; times < 4; times += 1) await page.locator('.galaxy canvas').press('+');
  else await page.mouse.wheel(0, -900);
  await expect(month).toHaveCSS('opacity', '0');

  await page.getByRole('button', { name: 'Zeitraffer abspielen' }).click();
  await expect.poll(async () => Number(await page.getByRole('slider', { name: 'Zeitpunkt' }).inputValue())).toBeLessThan(900);
  await page.getByRole('button', { name: 'Zeitraffer anhalten' }).click();
  await expect(page.getByRole('button', { name: 'Zeitraffer abspielen' })).toBeVisible();
});

test('the list has the same workouts and leads back to itself', async ({ page }) => {
  await openGalaxy(page);
  const withPicture = await drawable(page);
  if (withPicture) await page.getByRole('button', { name: 'Als Liste zeigen' }).click();
  const rows = page.locator('.gx-list li');
  await expect(rows).toHaveCount(60);
  await page.getByRole('button', { name: /Weitere zeigen/ }).click();
  await expect(rows).toHaveCount(120);
  await page.getByRole('button', { name: 'Schwimmen' }).click();
  await expect(rows.first()).toContainText('Schwimmen');
  expect(await axeViolations(page, 'galaxy as a list')).toEqual([]);

  const row = rows.first().getByRole('link');
  const training = (await row.getAttribute('href'))!;
  await row.click();
  await expect(page).toHaveURL(training);
  await page.getByRole('main').getByRole('link', { name: 'Trainings-Galaxie' }).click();
  await expect(rows.first()).toBeVisible();
  if (withPicture) await expect(page).toHaveURL('/history/galaxy?list');
});

test('without any training the page says so', async ({ page, browser }) => {
  const sam = await joinByInvite(browser, page.request, 'Sam');
  await sam.page.goto('/history/galaxy');
  await expect(sam.page.getByText('Noch kein Training aufgezeichnet.')).toBeVisible();
  await expect(sam.page.locator('canvas')).toHaveCount(0);
  await sam.context.close();
});
