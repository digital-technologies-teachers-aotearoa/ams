import { test, expect } from '../fixtures.js';
import { admin, logIn } from '../helpers.js';

test('an injected inline script does not run', async ({
  page,
  cspViolations,
}) => {
  await page.goto('/en/');

  await page.evaluate(() => {
    const script = document.createElement('script');
    script.textContent = 'window.injected = true';
    document.head.append(script);
  });

  expect(await page.evaluate(() => window.injected)).toBeUndefined();
  await expect.poll(() => cspViolations.length).toBe(1);
  // Expected here, so don't let the fixture fail the test
  cspViolations.length = 0;
});

test('the CMS theme settings open', async ({ page }) => {
  await logIn(page, admin);
  await page.goto('/cms/settings/cms/themesettings/');
  // Added by a script
  await expect(
    page.getByRole('button', { name: 'Export Settings' })
  ).toBeVisible();
});
