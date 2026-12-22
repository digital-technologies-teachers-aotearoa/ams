import { test as base, expect } from 'playwright/test';

export { expect };

/**
 * Playwright's `test`, with extra checks that apply to every test.
 *
 * Import `test` and `expect` from this file rather than from Playwright, as tests otherwise run
 * without these checks.
 */
export const test = base.extend({
  /**
   * A browser context that blocks requests to other websites, such as Gravatar, so they can't affect
   * the tests.
   */
  context: async ({ context, baseURL }, use) => {
    await context.route(
      (url) => url.origin !== baseURL,
      (route) => route.abort()
    );
    await use(context);
  },

  /** What the Content Security Policy blocked during the test. */
  cspViolations: async ({}, use) => {
    await use([]);
  },

  /**
   * A page that also fails the test if something goes wrong in the background, even if every step in
   * the test passes:
   *
   * - a script on the page throws an error
   * - the website responds to any request with an error (a status of 400 or above)
   * - a static file is missing
   * - the Content Security Policy blocks something
   *
   * The problems are collected while the test runs, and reported together when it ends.
   */
  page: async ({ page, baseURL, cspViolations }, use) => {
    const problems = [];
    page.on('pageerror', (error) => problems.push(error.message));
    page.on('console', (message) => {
      if (
        message.type() === 'error' &&
        message.text().includes('Content Security Policy')
      ) {
        cspViolations.push(message.text());
      }
    });
    page.on('response', (response) => {
      if (response.url().startsWith(baseURL) && response.status() >= 400) {
        problems.push(`${response.status()} ${response.url()}`);
      }
    });
    // A missing style sheet is only reported as a failed request, not as a 404 response. So are the
    // requests that a browser cancels when it leaves a page, so check if the files really exist.
    const failed = new Set();
    page.on('requestfailed', (request) => {
      if (request.url().startsWith(`${baseURL}/static/`)) {
        failed.add(request.url());
      }
    });
    await use(page);
    for (const url of failed) {
      const response = await page.request.get(url);
      if (!response.ok()) {
        problems.push(`${response.status()} ${url}`);
      }
    }
    expect([...problems, ...cspViolations]).toEqual([]);
  },
});
