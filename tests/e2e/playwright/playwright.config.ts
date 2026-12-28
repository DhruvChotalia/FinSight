import { defineConfig, devices } from '@playwright/test'

export default defineConfig({
  testDir:   './tests',
  fullyParallel: true,
  retries:   process.env.CI ? 2 : 0,
  workers:   process.env.CI ? 2 : undefined,
  reporter:  [
    ['html', { outputFolder: 'playwright-report', open: 'never' }],
    ['junit', { outputFile: 'playwright-results.xml' }],
    ['list'],
  ],
  use: {
    baseURL:          process.env.FRONTEND_URL || 'http://localhost:3000',
    trace:            'on-first-retry',
    screenshot:       'only-on-failure',
    video:            'retain-on-failure',
    actionTimeout:    15_000,
    navigationTimeout: 30_000,
  },
  projects: [
    {
      name:  'chromium',
      use:   { ...devices['Desktop Chrome'] },
    },
    {
      name:  'firefox',
      use:   { ...devices['Desktop Firefox'] },
    },
  ],
  // Start the React dev server if not already running
  webServer: process.env.CI ? undefined : {
    command:   'npm run dev',
    cwd:       '../../../frontend',
    url:       'http://localhost:3000',
    reuseExistingServer: true,
    timeout:   30_000,
  },
  timeout: 60_000,
})
