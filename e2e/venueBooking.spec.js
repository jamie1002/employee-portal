import { test, expect } from '@playwright/test';

// 對應 SPEC.md §9.2 驗收情境 3：場地預約。全程攔截所有 /api 回應，斷言無 500
// （見 design 決策 1：雙層防護中任一層誤用都最容易在此處產生 500）。
const TEMP_PASSWORD = 'TempPass456!';

async function ensureTempPassword(request, email, seedPassword) {
  const tempLogin = await request.post('/api/auth/login', { data: { email, password: TEMP_PASSWORD } });
  if (tempLogin.ok()) return;

  const seedLogin = await request.post('/api/auth/login', { data: { email, password: seedPassword } });
  if (!seedLogin.ok()) {
    throw new Error(`[ensureTempPassword] ${email} 無法以暫時密碼或種子密碼登入：${seedLogin.status()}`);
  }
  const { token } = await seedLogin.json();
  const changeRes = await request.post('/api/auth/change-password', {
    headers: { Authorization: `Bearer ${token}` },
    data: { oldPassword: seedPassword, newPassword: TEMP_PASSWORD },
  });
  if (!changeRes.ok()) {
    throw new Error(`[ensureTempPassword] ${email} 改密碼失敗：${changeRes.status()} ${await changeRes.text()}`);
  }
}

async function restoreSeedPassword(request, email, seedPassword) {
  const loginRes = await request.post('/api/auth/login', { data: { email, password: TEMP_PASSWORD } });
  if (!loginRes.ok()) return;
  const { token } = await loginRes.json();
  await request.post('/api/auth/change-password', {
    headers: { Authorization: `Bearer ${token}` },
    data: { oldPassword: TEMP_PASSWORD, newPassword: seedPassword },
  });
}

test.beforeAll(async ({ request }) => {
  await ensureTempPassword(request, 'employee@demo.com', 'Employee123!');
});

test.afterAll(async ({ request }) => {
  await restoreSeedPassword(request, 'employee@demo.com', 'Employee123!');
});

async function loginAs(page, email) {
  await page.goto('/login');
  await page.getByLabel('電子郵件').fill(email);
  await page.getByLabel('密碼', { exact: true }).fill(TEMP_PASSWORD);
  await page.getByRole('button', { name: '登入' }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
}

async function openBookingForm(page) {
  // 點擊時間軸空白處開啟表單；起訖時間隨後於表單內明確覆寫，故點擊位置本身不影響測試結果，
  // 僅需確保點在尚未被既有色塊佔用的空白區域（見本檔案內各步驟的位置安排）。
  await page.locator('[data-testid="room-track-1"]').click({ position: { x: 10, y: 10 } });
  await page.getByLabel('場地').selectOption('1');
}

// 選用遠期固定日期，避開種子資料中「明天／後天」的既有預約，確保本測試獨立可重複執行。
const BOOKING_DATE = '2099-06-15';

test('場地借用：建立、衝突提示、首尾相接放行、取消後重新預約，全程無 500', async ({ page }) => {
  const responseStatuses = [];
  page.on('response', (response) => {
    if (response.url().includes('/api/')) {
      responseStatuses.push({ url: response.url(), status: response.status() });
    }
  });

  await loginAs(page, 'employee@demo.com');

  await page.goto('/venue');
  await page.getByLabel('日期').fill(BOOKING_DATE);

  // 1. 建立一筆 09:00–11:00 的預約，色塊應出現。
  await openBookingForm(page);
  await page.getByLabel('標題').fill('e2e 測試：部門會議');
  await page.getByLabel('開始時間').fill('09:00');
  await page.getByLabel('結束時間').fill('11:00');
  await page.getByRole('button', { name: '送出預約' }).click();

  await expect(page.getByRole('button', { name: /e2e 測試：部門會議/ })).toBeVisible();

  // 2. 再送出同場地 10:00–12:00 的預約 → 409 衝突提示，內容包含衝突時段與預約人姓名。
  await openBookingForm(page);
  await page.getByLabel('標題').fill('e2e 測試：衝突預約');
  await page.getByLabel('開始時間').fill('10:00');
  await page.getByLabel('結束時間').fill('12:00');
  await page.getByRole('button', { name: '送出預約' }).click();

  const conflictMessage = page.getByText(/此時段與既有預約衝突/);
  await expect(conflictMessage).toBeVisible();
  await expect(conflictMessage).toContainText('09:00');
  await expect(conflictMessage).toContainText('11:00');
  await expect(conflictMessage).toContainText('一般員工');

  await page.getByRole('button', { name: '取消' }).click();

  // 3. 送出同場地 11:00–12:00 的預約 → 首尾相接必須放行，成功建立。
  await openBookingForm(page);
  await page.getByLabel('標題').fill('e2e 測試：緊接的會議');
  await page.getByLabel('開始時間').fill('11:00');
  await page.getByLabel('結束時間').fill('12:00');
  await page.getByRole('button', { name: '送出預約' }).click();

  await expect(page.getByRole('button', { name: /e2e 測試：緊接的會議/ })).toBeVisible();

  // 4. 取消第一筆自己的預約 → 色塊消失，同時段可重新預約成功。
  await page.getByRole('button', { name: /e2e 測試：部門會議/ }).click();
  await page.getByRole('button', { name: '取消預約' }).click();
  await expect(page.getByRole('button', { name: /e2e 測試：部門會議/ })).not.toBeVisible();

  await openBookingForm(page);
  await page.getByLabel('標題').fill('e2e 測試：重新預約');
  await page.getByLabel('開始時間').fill('09:00');
  await page.getByLabel('結束時間').fill('11:00');
  await page.getByRole('button', { name: '送出預約' }).click();

  await expect(page.getByRole('button', { name: /e2e 測試：重新預約/ })).toBeVisible();

  const serverErrors = responseStatuses.filter((entry) => entry.status >= 500);
  expect(serverErrors).toEqual([]);
});
