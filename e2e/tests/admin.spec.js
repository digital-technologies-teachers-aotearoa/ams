import { test, expect } from '../fixtures.js';
import { admin, logIn } from '../helpers.js';

test.beforeEach(async ({ page }) => {
  await logIn(page, admin);
});

test('an administrator can see the list of users', async ({ page }) => {
  await page.goto('/admin/users/user/');
  await expect(page.getByRole('link', { name: admin.email })).toBeVisible();
});
