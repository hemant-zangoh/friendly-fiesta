import { execFileSync } from 'node:child_process'
import path from 'node:path'
import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

/**
 * Auth screens and session gate (CAST-53). Accounts and memberships are
 * provisioned directly in the isolated Playwright database by
 * fixtures/provision_accounts.py; every flow below signs in through the
 * normal form. No dev-token or fixture-identity path is used.
 */

interface FixtureAccount {
  email: string
  password: string
}

interface Fixtures {
  recruiter: FixtureAccount
  candidate: FixtureAccount
  reset: FixtureAccount & { validToken: string; expiredToken: string }
}

let fixtures: Fixtures

test.beforeAll(() => {
  const databasePath = process.env.CAST_PLAYWRIGHT_DATABASE_PATH
  if (!databasePath) {
    throw new Error(
      'CAST_PLAYWRIGHT_DATABASE_PATH is not set; auth fixtures need the isolated Playwright database path.',
    )
  }
  const script = path.join(
    process.cwd(),
    'e2e',
    'fixtures',
    'provision_accounts.py',
  )
  const output = execFileSync('python3', [script, '--database', databasePath], {
    encoding: 'utf8',
  })
  fixtures = JSON.parse(output) as Fixtures
})

async function signIn(page: Page, account: FixtureAccount) {
  await page.goto('/#/sign-in')
  await page.getByLabel('Work email').fill(account.email)
  await page.getByLabel('Password').fill(account.password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
}

test('signs in through the normal form and opens the recruiter dashboard', async ({
  page,
}) => {
  await signIn(page, fixtures.recruiter)
  await expect(page.getByRole('banner')).toContainText('Interview OS')
  await expect(page.getByRole('main')).toContainText('Dashboard')
})

test('rejects wrong credentials without dropping valid input', async ({
  page,
}) => {
  await page.goto('/#/sign-in')
  await page.getByLabel('Work email').fill(fixtures.recruiter.email)
  await page.getByLabel('Password').fill('definitely-wrong-password')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText(
    'Email or password is incorrect',
  )
  await expect(page.getByLabel('Work email')).toHaveValue(
    fixtures.recruiter.email,
  )
})

test('redirects unauthenticated protected routes to sign-in', async ({
  page,
}) => {
  await page.goto('/#/')
  await expect(
    page.getByRole('heading', { name: 'Sign in' }),
  ).toBeVisible()
  await expect(
    page.getByRole('navigation', { name: 'Primary' }),
  ).toHaveCount(0)
})

test('preserves the session across refresh', async ({ page }) => {
  await signIn(page, fixtures.recruiter)
  await expect(page.getByRole('banner')).toBeVisible()
  await page.reload()
  await expect(page.getByRole('banner')).toContainText('Interview OS')
  await expect(page.getByRole('main')).toContainText('Dashboard')
})

test('clears the session on logout', async ({ page }) => {
  await signIn(page, fixtures.recruiter)
  await expect(page.getByRole('banner')).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(
    page.getByRole('heading', { name: 'Sign in' }),
  ).toBeVisible()
  await page.reload()
  await expect(
    page.getByRole('heading', { name: 'Sign in' }),
  ).toBeVisible()
  await expect(page.getByRole('banner')).toHaveCount(0)
})

test('denies the candidate role the recruiter dashboard', async ({ page }) => {
  await signIn(page, fixtures.candidate)
  await expect(
    page.getByRole('heading', { name: 'Candidate area' }),
  ).toBeVisible()
  await expect(
    page.getByRole('navigation', { name: 'Primary' }),
  ).toHaveCount(0)
})

test('routes recovery through neutral check-email guidance', async ({
  page,
}) => {
  await page.goto('/#/forgot-password')
  await page.getByLabel('Work email').fill(fixtures.reset.email)
  await page.getByRole('button', { name: 'Send recovery email' }).click()
  await expect(
    page.getByRole('heading', { name: 'Check your email' }),
  ).toBeVisible()
  await expect(
    page.getByText('The link expires in 30 minutes.'),
  ).toBeVisible()
  await page.getByRole('button', { name: 'Resend email' }).click()
  await expect(page.getByRole('status')).toContainText('If the account exists')
})

test('renders an invalid state for expired reset tokens', async ({ page }) => {
  await page.goto(`/#/reset?token=${fixtures.reset.expiredToken}`)
  await expect(page.getByRole('alert')).toContainText('invalid or expired')
})

test('rejects mismatched reset confirmations without consuming the token', async ({
  page,
}) => {
  await page.goto(`/#/reset?token=${fixtures.reset.validToken}`)
  await page.getByLabel('New password').fill('E2E-Updated-Pass1')
  await page.getByLabel('Confirm password').fill('E2E-Other-Pass1')
  await page.getByRole('button', { name: 'Update password' }).click()
  await expect(page.getByRole('alert')).toContainText('Passwords do not match')
})

test('resets with a valid token and signs in with the new password', async ({
  page,
}) => {
  await page.goto(`/#/reset?token=${fixtures.reset.validToken}`)
  await page.getByLabel('New password').fill('E2E-Updated-Pass1')
  await page.getByLabel('Confirm password').fill('E2E-Updated-Pass1')
  await page.getByRole('button', { name: 'Update password' }).click()
  await expect(
    page.getByRole('heading', { name: 'Sign in' }),
  ).toBeVisible()
  await expect(page.getByRole('status')).toContainText('Password updated')
  await page.getByLabel('Work email').fill(fixtures.reset.email)
  await page.getByLabel('Password').fill('E2E-Updated-Pass1')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(
    page.getByRole('heading', { name: 'Candidate area' }),
  ).toBeVisible()
})

test('sign-in screen has no serious or critical accessibility violations', async ({
  page,
}) => {
  await page.goto('/#/sign-in')
  await expect(
    page.getByRole('heading', { name: 'Sign in' }),
  ).toBeVisible()
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze()
  const blockingViolations = results.violations.filter(
    (violation) =>
      violation.impact === 'serious' || violation.impact === 'critical',
  )
  expect(
    blockingViolations.map((violation) => ({
      id: violation.id,
      impact: violation.impact,
    })),
  ).toEqual([])
})
