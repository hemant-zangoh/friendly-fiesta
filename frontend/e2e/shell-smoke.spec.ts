import { expect, test } from '@playwright/test'

test('recruiter shell renders its primary landmarks', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByRole('banner')).toContainText('Interview OS')
  await expect(page.getByRole('banner')).toContainText('recruiter')
  await expect(page.getByRole('navigation', { name: 'Primary' })).toBeVisible()
  await expect(page.getByRole('main')).toContainText('Dashboard')
})

test('navigation marks the active dashboard and receives keyboard focus', async ({ page }) => {
  await page.goto('/')

  const navigation = page.getByRole('navigation', { name: 'Primary' })
  const dashboardLink = navigation.getByRole('link', { name: 'Dashboard' })
  const candidatesLink = navigation.getByRole('link', { name: 'Candidates' })
  const reviewsLink = navigation.getByRole('link', { name: 'Reviews' })

  await expect(dashboardLink).toHaveAttribute('aria-current', 'page')
  await expect(candidatesLink).not.toHaveAttribute('aria-current', 'page')
  await expect(reviewsLink).not.toHaveAttribute('aria-current', 'page')

  await page.keyboard.press('Tab')
  await expect
    .poll(() => page.evaluate(() => document.activeElement?.closest('nav') !== null))
    .toBe(true)
  await expect(dashboardLink).toBeFocused()

  await page.keyboard.press('Tab')
  await page.keyboard.press('Tab')
  await expect(reviewsLink).toBeFocused()

  await page.keyboard.press('Tab')
  await expect
    .poll(() => page.evaluate(() => document.activeElement?.closest('main') !== null))
    .toBe(true)
  await expect(page.getByRole('button', { name: 'Review submissions' })).toBeFocused()
})
