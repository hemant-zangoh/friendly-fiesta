import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { defineConfig, devices } from '@playwright/test'

const frontendPort = Number(process.env.PLAYWRIGHT_FRONTEND_PORT ?? 4173)
const backendPort = Number(process.env.PLAYWRIGHT_BACKEND_PORT ?? 8100)
const frontendUrl = `http://127.0.0.1:${frontendPort}`
const backendUrl = `http://127.0.0.1:${backendPort}`
const databaseDirectory = fs.mkdtempSync(
  path.join(os.tmpdir(), 'cast-playwright-'),
)

export default defineConfig({
  testDir: './e2e',
  forbidOnly: Boolean(process.env.CI),
  fullyParallel: true,
  retries: process.env.CI ? 2 : 0,
  reporter: 'list',
  use: {
    baseURL: frontendUrl,
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: [
    {
      command: `python3 -m uvicorn backend.app.main:app --host 127.0.0.1 --port ${backendPort}`,
      cwd: '..',
      url: `${backendUrl}/api/v1/health/live`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...process.env,
        DATABASE_PATH: path.join(databaseDirectory, 'tasks.db'),
      },
    },
    {
      command: `npm run build && npm run preview -- --host 127.0.0.1 --port ${frontendPort}`,
      url: frontendUrl,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        ...process.env,
        CAST_API_PROXY_TARGET: backendUrl,
      },
    },
  ],
})

export async function globalTeardown() {
  await fs.promises.rm(databaseDirectory, { recursive: true, force: true })
}
