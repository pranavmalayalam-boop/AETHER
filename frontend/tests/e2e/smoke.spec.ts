import { expect, test } from '@playwright/test';

test('home page renders AETHER shell', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'AETHER' })).toBeVisible();
});
