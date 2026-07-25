import { defineConfig, devices } from '@playwright/test'
import { existsSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

// Detect by which interpreter actually exists (not by host OS name), so this
// agrees with scripts/setup.sh's detection instead of independently guessing
// from process.platform — a .venv created on a different OS than this is
// running on would otherwise compute a path that doesn't exist.
const posixPython = path.join(__dirname, '../backend/.venv/bin/python')
const backendPython = existsSync(posixPython)
  ? posixPython
  : path.join(__dirname, '../backend/.venv/Scripts/python.exe')

const FRONTEND_URL = process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:5173'
const BACKEND_URL = process.env.PLAYWRIGHT_BACKEND_URL ?? 'http://localhost:8000'

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  reporter: 'list',
  // Ensures onboarding_complete=true before any test runs — see
  // global-setup.ts for why.
  globalSetup: './global-setup.ts',
  use: {
    baseURL: FRONTEND_URL,
  },
  projects: [
    // The full smoke suite (real dev backend, serial DB mutation) runs on
    // chromium only, same as before this feature. conversation.spec.ts is
    // fully network-mocked (no shared backend state touched — see its own
    // header comment), so it's safe to additionally run cross-browser and
    // at a mobile viewport without risking races with the rest of the suite.
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    {
      name: 'firefox',
      use: { ...devices['Desktop Firefox'] },
      testMatch: /conversation\.spec\.ts/,
    },
    {
      name: 'webkit',
      use: { ...devices['Desktop Safari'] },
      testMatch: /conversation\.spec\.ts/,
    },
    {
      name: 'mobile-chrome',
      use: { ...devices['Pixel 7'] },
      testMatch: /conversation\.spec\.ts/,
    },
  ],
  // Requires `backend/.venv` to already exist (see scripts/setup.sh /
  // scripts/setup.ps1) and frontend-dashboard dependencies to be installed.
  webServer: [
    {
      // Migrate first — same "migrate then serve" order as the Makefile's
      // backend-dev target and the Docker image's CMD (see
      // docs/architecture/03_DATABASE_DESIGN.md). A fresh checkout's DB has
      // no tables until this runs.
      command: `"${backendPython}" -m alembic upgrade head && "${backendPython}" -m uvicorn app.main:app --port 8000`,
      cwd: path.join(__dirname, '../backend'),
      url: `${BACKEND_URL}/api/v1/health`,
      reuseExistingServer: !process.env.CI,
      timeout: 30_000,
      // 017_Reminders' e2e spec needs the scheduler's due-check sweep to
      // run within the test's own timeout — the production default
      // (30s) would make that test needlessly slow. Only affects this
      // e2e-only backend process, not `make backend-dev`/Docker's own
      // (unset, production-default) value.
      env: { REMINDER_CHECK_INTERVAL_SECONDS: '2' },
    },
    {
      command: 'npm run dev',
      cwd: path.join(__dirname, '../frontend-dashboard'),
      url: FRONTEND_URL,
      reuseExistingServer: !process.env.CI,
      timeout: 30_000,
    },
  ],
})
