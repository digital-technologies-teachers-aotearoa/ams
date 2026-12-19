import { defineConfig } from 'playwright/test';

export default defineConfig({
  testDir: './tests',
  // The tests are mounted read-only
  outputDir: '/tmp/test-results',
  forbidOnly: true,
  reporter: 'list',
  use: {
    baseURL: 'http://localhost:5000',
    trace: 'retain-on-failure',
  },
});
