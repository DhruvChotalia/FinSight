import { test, expect } from '@playwright/test'
import { mockAllAPIs, MOCK_LLM_ANSWER } from '../fixtures/api-mock'

test.describe('Ask AI Page', () => {
  test.beforeEach(async ({ page }) => {
    await mockAllAPIs(page)
    await page.goto('/ask')
  })

  test('renders empty state with suggested questions', async ({ page }) => {
    await expect(page.getByText('Financial Intelligence Ready')).toBeVisible()
    await expect(page.getByText('What are the top risk factors for JPMorgan Chase?')).toBeVisible()
  })

  test('shows page title and model info', async ({ page }) => {
    await expect(page.getByText('Ask FinSight AI')).toBeVisible()
    await expect(page.getByText(/Needs an LLM endpoint/i)).toBeVisible()
  })

  test('clicking suggested question sends it', async ({ page }) => {
    await page.getByText('What are the top risk factors for JPMorgan Chase?').click()
    // User message should appear
    await expect(page.getByText('What are the top risk factors for JPMorgan Chase?')).toBeVisible()
    // Answer should appear
    await expect(page.getByText(MOCK_LLM_ANSWER.answer.slice(0, 40))).toBeVisible()
  })

  test('typing and submitting a question works', async ({ page }) => {
    const input = page.locator('input[placeholder*="Ask about"]')
    await input.fill('What is the SEC risk for Apple?')
    await page.getByRole('button').filter({ has: page.locator('svg') }).last().click()

    await expect(page.getByText('What is the SEC risk for Apple?')).toBeVisible()
    await expect(page.getByText(MOCK_LLM_ANSWER.answer.slice(0, 40))).toBeVisible()
  })

  test('a failed question shows an error instead of nothing', async ({ page }) => {
    await page.route('**/api/llm/ask', route => route.fulfill({ status: 500, json: { detail: 'timeout' } }))
    await page.getByText('What are the top risk factors for JPMorgan Chase?').click()
    await expect(page.getByText(/couldn't answer that/)).toBeVisible()
  })

  test('shows formatting and source numbers instead of raw symbols', async ({ page }) => {
    await page.route('**/api/llm/ask', route => route.fulfill({
      json: { ...MOCK_LLM_ANSWER, answer: '### Findings\n* **Credit risk:** defaults could rise [chunk_0, chunk_4].' },
    }))
    await page.getByText('What are the top risk factors for JPMorgan Chase?').click()
    await expect(page.locator('strong', { hasText: 'Credit risk:' })).toBeVisible()
    await expect(page.getByText('[1]', { exact: true })).toBeVisible()
    await expect(page.getByText('[5]', { exact: true })).toBeVisible()
    await expect(page.getByText(/chunk_|\*\*|###/)).toHaveCount(0)
  })

  test('answer shows citation count toggle', async ({ page }) => {
    await page.getByText('What are the top risk factors for JPMorgan Chase?').click()
    await expect(page.getByText('1 source')).toBeVisible()
  })

  test('expanding citations shows source details', async ({ page }) => {
    await page.getByText('What are the top risk factors for JPMorgan Chase?').click()
    await page.getByText('1 source').click()
    await expect(page.getByText('sec_edgar', { exact: false }).first()).toBeVisible()
  })

  test('ticker focus filter changes value', async ({ page }) => {
    const focusInput = page.locator('input[placeholder="AAPL"]')
    await focusInput.fill('TSLA')
    await expect(focusInput).toHaveValue('TSLA')
  })

  test('send button disabled when input is empty', async ({ page }) => {
    const sendBtn = page.getByRole('button').filter({ has: page.locator('svg') }).last()
    await expect(sendBtn).toBeDisabled()
  })

  test('send button enabled when input has text', async ({ page }) => {
    const input   = page.locator('input[placeholder*="Ask about"]')
    const sendBtn = page.getByRole('button').filter({ has: page.locator('svg') }).last()
    await input.fill('test question')
    await expect(sendBtn).toBeEnabled()
  })
})
