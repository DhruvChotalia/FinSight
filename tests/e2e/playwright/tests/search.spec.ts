import { test, expect } from '@playwright/test'
import { mockAllAPIs, MOCK_SEARCH_RESULTS } from '../fixtures/api-mock'

test.describe('Search Page', () => {
  test.beforeEach(async ({ page }) => {
    await mockAllAPIs(page)
  })

  test('navigating to /search renders search input', async ({ page }) => {
    await page.goto('/search')
    await expect(page.getByPlaceholder(/search sec filings/i)).toBeVisible()
  })

  test('search from header navigates to search page with query', async ({ page }) => {
    await page.goto('/')
    const headerSearch = page.locator('header input[placeholder]')
    await headerSearch.fill('credit risk')
    await headerSearch.press('Enter')
    await expect(page).toHaveURL(/\/search\?q=credit\+risk/)
  })

  test('submitting search shows results', async ({ page }) => {
    await page.goto('/search')
    await page.getByPlaceholder(/search sec filings/i).fill('regulatory risk')
    await page.getByRole('button', { name: 'Search' }).click()

    // Results should appear
    await expect(page.getByText('Apple Inc faces significant regulatory risk')).toBeVisible()
    await expect(page.getByText('JPMorgan disclosed credit risk')).toBeVisible()
  })

  test('search mode buttons are clickable', async ({ page }) => {
    await page.goto('/search')
    for (const mode of ['hybrid', 'vector', 'keyword']) {
      await page.getByText(mode, { exact: true }).click()
      await expect(page.getByText(mode, { exact: true })).toHaveClass(/border-brand/)
    }
  })

  test('ticker filter input accepts text', async ({ page }) => {
    await page.goto('/search')
    const filterInput = page.locator('input[placeholder="Filter: AAPL"]')
    await filterInput.fill('JPM')
    await expect(filterInput).toHaveValue('JPM')
  })

  test('result shows entity tags', async ({ page }) => {
    await page.goto('/search?q=regulatory')
    await expect(page.getByText('regulatory risk').first()).toBeVisible()
  })

  test('result ticker links to company detail', async ({ page }) => {
    await page.goto('/search?q=regulatory')
    // AAPL ticker in result is a link
    await page.locator('a[href="/company/AAPL"]').first().click()
    await expect(page).toHaveURL('/company/AAPL')
  })

  test('shows result count and mode', async ({ page }) => {
    await page.goto('/search?q=regulatory')
    await expect(page.getByText('2 results')).toBeVisible()
    await expect(page.getByText('hybrid')).toBeVisible()
  })
})
