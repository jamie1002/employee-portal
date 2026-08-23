import { test, expect } from '@playwright/test';

// 對應 SPEC.md §9.2 驗收情境 1：首次登入改密碼。
// 用 test.describe.serial 依序執行，因為後面的測試依賴前面測試留下的登入狀態
// （改密碼、以新密碼登入）。跑完後在 afterAll 直接呼叫 API 把密碼改回種子預設值，
// 避免影響同一次 CI 執行中共用同一份資料庫的其他 e2e 測試檔（見 SPEC.md §9.4）。
test.describe.serial('首次登入改密碼', () => {
  const EMPLOYEE_EMAIL = 'employee@demo.com';
  const OLD_PASSWORD = 'Employee123!';
  const NEW_PASSWORD = 'NewPass456!';

  test.afterAll(async ({ request }) => {
    const loginRes = await request.post('/api/auth/login', {
      data: { email: EMPLOYEE_EMAIL, password: NEW_PASSWORD },
    });
    if (!loginRes.ok()) return;
    const { token } = await loginRes.json();
    await request.post('/api/auth/change-password', {
      headers: { Authorization: `Bearer ${token}` },
      data: { oldPassword: NEW_PASSWORD, newPassword: OLD_PASSWORD },
    });
  });

  test('點擊「💻 一般員工」按鈕 → 自動登入 → 被導向 /change-password', async ({ page }) => {
    await page.goto('/login');
    await page.getByRole('button', { name: /一般員工 Employee/ }).click();

    await expect(page).toHaveURL(/\/change-password$/);
  });

  test('手動輸入 /dashboard 網址 → 仍被導回 /change-password', async ({ page }) => {
    await page.goto('/login');
    await page.getByRole('button', { name: /一般員工 Employee/ }).click();
    await expect(page).toHaveURL(/\/change-password$/);

    await page.goto('/dashboard');
    await expect(page).toHaveURL(/\/change-password$/);
  });

  test('完成密碼修改 → 進入儀表板', async ({ page }) => {
    await page.goto('/login');
    await page.getByRole('button', { name: /一般員工 Employee/ }).click();
    await expect(page).toHaveURL(/\/change-password$/);

    await page.getByLabel('舊密碼', { exact: true }).fill(OLD_PASSWORD);
    await page.getByLabel('新密碼', { exact: true }).fill(NEW_PASSWORD);
    await page.getByLabel('確認新密碼', { exact: true }).fill(NEW_PASSWORD);
    await page.getByRole('button', { name: '確認修改' }).click();

    await expect(page).toHaveURL(/\/dashboard$/);
  });

  test('登出 → 以新密碼手動登入成功，且不再被導向改密碼頁', async ({ page }) => {
    // 此時 employee@demo.com 的密碼已在前一個測試改為 NEW_PASSWORD，
    // 一鍵代入按鈕仍固定填入預設密碼，因此改用手動輸入表單登入。
    await page.goto('/login');
    await page.getByLabel('電子郵件').fill(EMPLOYEE_EMAIL);
    await page.getByLabel('密碼', { exact: true }).fill(NEW_PASSWORD);
    await page.getByRole('button', { name: '登入' }).click();
    await expect(page).toHaveURL(/\/dashboard$/);

    await page.getByRole('button', { name: '登出' }).click();
    await expect(page).toHaveURL(/\/login$/);

    await page.getByLabel('電子郵件').fill(EMPLOYEE_EMAIL);
    await page.getByLabel('密碼', { exact: true }).fill(NEW_PASSWORD);
    await page.getByRole('button', { name: '登入' }).click();

    await expect(page).toHaveURL(/\/dashboard$/);
  });

  test('以舊密碼登入 → 顯示錯誤訊息且停留在登入頁', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel('電子郵件').fill(EMPLOYEE_EMAIL);
    await page.getByLabel('密碼', { exact: true }).fill(OLD_PASSWORD);
    await page.getByRole('button', { name: '登入' }).click();

    await expect(page.getByText('電子郵件或密碼錯誤')).toBeVisible();
    await expect(page).toHaveURL(/\/login$/);
  });
});
