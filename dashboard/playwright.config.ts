import { defineConfig } from '@playwright/test';

// The built site, served as GitHub Pages serves it. Run "npm run build" first.
export default defineConfig({
  testDir: 'tests/browser',
  forbidOnly: !!process.env.CI,
  reporter: process.env.CI ? 'github' : 'list',
  use: { baseURL: 'http://localhost:4173/h-transport-materials/next/' },
  webServer: {
    command: 'node scripts/serve.mjs',
    url: 'http://localhost:4173/h-transport-materials/',
    reuseExistingServer: !process.env.CI
  }
});
