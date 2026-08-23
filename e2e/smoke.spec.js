import { test, expect } from '@playwright/test';

test('首頁可開啟並顯示標題', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('Employee Portal')).toBeVisible();
});
