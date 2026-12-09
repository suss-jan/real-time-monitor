import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests/live',
  use: { baseURL: 'http://127.0.0.1:5173', browserName: 'chromium' },
  webServer: { command: 'npm run dev -- --port 5173 --strictPort',
    env: { VITE_MONITOR_MODE: 'live' }, url: 'http://127.0.0.1:5173', reuseExistingServer: false },
});
