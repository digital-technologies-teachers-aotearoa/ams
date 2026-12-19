import { expect } from './fixtures.js';

// The account made by the create_sample_admin command
export const admin = {
  email: 'admin@ams.com',
  password: 'password',
  name: 'Admin Account',
};

export async function logIn(page, user) {
  await page.goto('/en/accounts/login/');
  await page.getByLabel('Email').fill(user.email);
  await page.getByLabel('Password').fill(user.password);
  await page.getByRole('button', { name: 'Sign In' }).click();
  await expect(page.getByRole('heading', { name: user.name })).toBeVisible();
}

// Publishes an empty content page under the English home page
export async function publishContentPage(page, { title, slug }) {
  await page.goto('/cms/pages/');
  await page
    .getByRole('row')
    .filter({ hasText: 'English' })
    .getByRole('link', { name: "Explore child pages of 'Home'" })
    .click();
  await page
    .getByRole('navigation', { name: 'Actions' })
    .getByRole('link', { name: 'Add child page' })
    .click();
  await page.getByRole('link', { name: 'Content page', exact: true }).click();
  await page.getByRole('textbox', { name: 'Title' }).fill(title);

  // Wagtail fills in the slug shortly after leaving the title, and can't publish without it
  await page.getByRole('tab', { name: 'Promote' }).click();
  await expect(page.getByRole('textbox', { name: 'Slug' })).toHaveValue(slug);

  await page.getByRole('button', { name: 'More actions' }).click();
  await page.getByRole('button', { name: 'Publish' }).click();
  await expect(
    page.getByText(`'${title}' created and published`)
  ).toBeVisible();
}
