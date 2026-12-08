import { defineConfig, devices } from '@playwright/test';

// End-to-end tests live in tests/e2e/{staff,web}. Each project starts its own Vite dev server.
// PLAYWRIGHT_CHROMIUM_PATH lets a machine use a preinstalled Chromium instead of `npx playwright install`.
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_PATH || undefined;

export default defineConfig({
  testDir: '../tests/e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: { trace: 'off', launchOptions: { executablePath } },
  projects: [
    {
      name: 'staff',
      testMatch: 'staff/**/*.spec.ts',
      use: { ...devices['Pixel 7'], baseURL: 'http://localhost:5173' },
    },
    {
      name: 'web',
      testMatch: 'web/**/*.spec.ts',
      use: { ...devices['Desktop Chrome'], baseURL: 'http://localhost:5174' },
    },
  ],
  webServer: [
    { command: 'npm run dev -w staff', url: 'http://localhost:5173', reuseExistingServer: !process.env.CI },
    { command: 'npm run dev -w web', url: 'http://localhost:5174', reuseExistingServer: !process.env.CI },
  ],
});
