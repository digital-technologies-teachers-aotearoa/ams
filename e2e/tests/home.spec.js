import { test, expect } from '../fixtures.js';

test.beforeEach(async ({ page }) => {
  await page.goto('/');
});

test('opens in English', async ({ page }) => {
  await expect(page).toHaveURL('/en/');
  await expect(page.getByRole('link', { name: 'Sign In' })).toBeVisible();
});

test('can be switched to Māori', async ({ page }) => {
  await page
    .getByRole('contentinfo')
    .getByRole('link', { name: 'Te Reo Māori' })
    .click();

  await expect(page).toHaveURL('/mi/');
  await expect(page.getByRole('link', { name: 'Te Takiuru' })).toBeVisible();
});
