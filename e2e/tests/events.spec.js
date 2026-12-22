import { test, expect } from '../fixtures.js';

test('map markers have an image', async ({ page }) => {
  await page.goto('/en/events/');

  // There are no events to put on the map, so load the image that a marker would use
  const width = await page.evaluate(async () => {
    const image = new window.L.Icon.Default().createIcon();
    await image.decode();
    return image.naturalWidth;
  });

  expect(width).toBeGreaterThan(0);
});
