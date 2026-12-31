import { test, expect } from '@playwright/test'
import { mockAllAPIs, MOCK_RISK_PROFILE } from '../fixtures/api-mock'

test.describe('Company Detail Page', () => {
  test.beforeEach(async ({ page }) => {
    await mockAllAPIs(page)
  })

  test('renders risk gauge and company name', async ({ page }) => {
    await page.goto('/company/AAPL')
    await expect(page.getByRole('heading', { name: 'AAPL' })).toBeVisible()
    await expect(page.getByText('AAPL Corp')).toBeVisible()
    // Risk score from mock
    await expect(page.getByText('6.8')).toBeVisible()
  })

  test('shows risk factors list', async ({ page }) => {
    await page.goto('/company/AAPL')
    // The radar chart repeats these names as SVG labels, so look in the list only
    const list = page.locator('.panel', { has: page.getByRole('heading', { name: /^Risk Factors \(/ }) })
    for (const factor of MOCK_RISK_PROFILE('AAPL').riskFactors) {
      await expect(list.getByText(factor)).toBeVisible()
    }
  })

  test('shows regulatory exposures', async ({ page }) => {
    await page.goto('/company/AAPL')
    await expect(page.getByText('SEC')).toBeVisible()
    await expect(page.getByText('FTC')).toBeVisible()
  })

  test('shows risk peers', async ({ page }) => {
    await page.goto('/company/AAPL')
    await expect(page.getByText('MSFT')).toBeVisible()
    await expect(page.getByText('GOOGL')).toBeVisible()
  })

  test('clicking peer ticker navigates to their detail', async ({ page }) => {
    await page.goto('/company/AAPL')
    await page.locator('a[href="/company/MSFT"]').first().click()
    await expect(page).toHaveURL('/company/MSFT')
  })

  test('news shows its sentiment, or says there is no label', async ({ page }) => {
    await page.goto('/company/AAPL')
    await expect(page.getByText('Shares jump after strong quarter')).toBeVisible()
    await expect(page.getByText('Bullish', { exact: true })).toBeVisible()
    await expect(page.getByText('No label', { exact: true })).toBeVisible()
  })

  test('shows the latest closing price and its date', async ({ page }) => {
    await page.goto('/company/AAPL')
    await expect(page.getByText('$308.22')).toBeVisible()
    await expect(page.getByText('▼ 0.95%')).toBeVisible()
    await expect(page.getByText('Close on 2026-12-30')).toBeVisible()
  })

  test('radar chart SVG renders', async ({ page }) => {
    await page.goto('/company/AAPL')
    // Recharts renders SVG
    await expect(page.locator('svg').first()).toBeVisible()
  })

  test('back button navigates to dashboard', async ({ page }) => {
    await page.goto('/company/AAPL')
    await page.getByText('Back').click()
    await expect(page).toHaveURL('/')
  })

  test('unknown ticker shows not found state', async ({ page }) => {
    // Override mock to return 404 for unknown
    await page.route('**/company/ZZZZZ/risk-profile', route =>
      route.fulfill({ status: 404, json: { detail: 'Not found' } })
    )
    await page.goto('/company/ZZZZZ')
    await expect(page.getByText('No data found for')).toBeVisible()
  })
})
