import { defineConfig } from '@playwright/test';

// The built site, served as GitHub Pages serves it. Run "npm run build" first.
const address = `http://localhost:${process.env.PORT ?? 4173}/h-transport-materials/`;

export default defineConfig({
  testDir: 'tests/browser',
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? 'github' : 'list',
  use: { baseURL: address },
  webServer: {
    command: 'node scripts/serve.mjs',
    url: address,
    reuseExistingServer: !process.env.CI
  }
});
