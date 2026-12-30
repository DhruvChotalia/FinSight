import { test, expect } from '@playwright/test'
import { mockAllAPIs, MOCK_GRAPH_STATS, MOCK_ALERTS } from '../fixtures/api-mock'

test.describe('Dashboard', () => {
  test.beforeEach(async ({ page }) => {
    await mockAllAPIs(page)
  })

  test('loads and shows KPI strip', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByText('Platform Overview')).toBeVisible()

    // KPI cards show graph stats (the header repeats them on wide screens)
    const main = page.getByRole('main')
    await expect(main.getByText(MOCK_GRAPH_STATS.totalNodes.toLocaleString('en-US'))).toBeVisible()
    await expect(main.getByText(MOCK_GRAPH_STATS.companyCount.toString(), { exact: true })).toBeVisible()
  })

  test('shows watched company cards', async ({ page }) => {
    await page.goto('/')
    // All 5 watched tickers should render
    for (const ticker of ['AAPL', 'MSFT', 'TSLA', 'JPM', 'GS']) {
      await expect(page.getByText(ticker).first()).toBeVisible()
    }
  })

  test('shows live alert in feed', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByText('SEC investigation opened')).toBeVisible()
    await expect(page.getByText('AAPL').first()).toBeVisible()
  })

  test('LIVE indicator is visible', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByText('LIVE', { exact: true })).toBeVisible()
  })

  test('clicking company card navigates to detail', async ({ page }) => {
    await page.goto('/')
    // Click the AAPL company card
    await page.locator('a[href="/company/AAPL"]').first().click()
    await expect(page).toHaveURL('/company/AAPL')
  })

  test('clicking View all alerts navigates to alerts page', async ({ page }) => {
    await page.goto('/')
    await page.getByText('View all →').click()
    await expect(page).toHaveURL('/alerts')
  })

  test('activity chart renders', async ({ page }) => {
    await page.goto('/')
    // Recharts renders SVG elements
    await expect(page.locator('svg').first()).toBeVisible()
  })
})
