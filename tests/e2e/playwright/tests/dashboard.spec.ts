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

  test('risk scores are labelled illustrative', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByText('Illustrative score')).toHaveCount(5)
  })

  test('service status shows how many services respond', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByText('2 OF 2 SERVICES RESPONDING')).toBeVisible()
  })

  test('feed shows only the newest alert of a type per company', async ({ page }) => {
    const older = { ...MOCK_ALERTS[0], id: 'alert-000', summary: 'Replaced by a newer alert',
      detectedAt: new Date(Date.now() - 7200_000).toISOString() }
    await page.route('**/api/alerts**', route => route.fulfill({ json: [older, ...MOCK_ALERTS] }))
    await page.goto('/')
    await expect(page.getByText(MOCK_ALERTS[0].summary)).toBeVisible()
    await expect(page.getByText(older.summary)).toHaveCount(0)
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

  test('shows which companies share risks and which stand alone', async ({ page }) => {
    await page.goto('/')
    const section = page.getByRole('region', { name: 'Companies that share risks' })
    await expect(section.getByText('Group 1 · 3 companies')).toBeVisible()
    await expect(section.getByText('Not in a group')).toBeVisible()
    await section.getByRole('link', { name: 'BAC' }).click()
    await expect(page).toHaveURL('/company/BAC')
  })

  test('says so when company groups are unavailable', async ({ page }) => {
    await page.route('**/api/graph/communities', route => route.fulfill({ status: 500 }))
    await page.goto('/')
    await expect(page.getByText('Groups are unavailable right now')).toBeVisible()
  })

  test('activity chart renders', async ({ page }) => {
    await page.goto('/')
    // Recharts renders SVG elements
    await expect(page.locator('svg').first()).toBeVisible()
  })
})
