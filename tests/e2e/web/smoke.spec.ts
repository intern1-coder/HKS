import { expect, test } from '@playwright/test';

// P0-06: the website loads with the right title.
test('website loads', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle('Lakshmi Enterprises, Mysuru');
  await expect(page.getByRole('heading', { name: 'Lakshmi Enterprises' })).toBeVisible();
});
