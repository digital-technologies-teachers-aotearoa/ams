import { test, expect } from '../fixtures.js';
import { admin, logIn, publishContentPage } from '../helpers.js';

test.beforeEach(async ({ page }) => {
  await logIn(page, admin);
});

test('an editor can publish a page', async ({ page }) => {
  // Unique, so the test can run more than once on the same database
  const id = Date.now();
  const title = `Test page ${id}`;
  const slug = `test-page-${id}`;

  await publishContentPage(page, { title, slug });

  await page.goto(`/en/${slug}/`);
  await expect(page.getByRole('heading', { name: title })).toBeVisible();
});
