import { expect, test } from '@playwright/test';

// P0-06: the staff app loads with the right title.
test('staff app loads', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle('Lakshmi Enterprises Staff');
  await expect(page.getByRole('heading', { name: 'Lakshmi Enterprises' })).toBeVisible();
});
