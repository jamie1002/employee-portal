import { test, expect } from '@playwright/test';

// 對應 SPEC.md §9.2 驗收情境 2：補打卡覆蓋。全程以單一 test 涵蓋
// employee 送出 → manager 核准 → employee 查看結果，並在過程中攔截所有網路回應，
// 斷言全程無 500（見 design 決策 1：COALESCE 缺失或交易誤用最容易在此處產生 500 或靜默壞資料）。
// 依賴 `npm run db:reset` 後的種子資料：employee（id 3）近 13 天的平日皆已有出勤紀錄。

// 新建帳號皆為 is_first_login=true，一鍵代入登入會被導向 /change-password，本檔不測試該流程
// （見 auth.spec.js），故在測試前先透過 API 直接完成一次改密碼以繞過導向。
// is_first_login 一旦變為 false 便不會再變回 true，且 Playwright 對「本檔的 describe.serial
// 區塊」與「本檔的獨立 test」各自視為一個生命週期、各跑一次 beforeAll/afterAll，
// 故此處刻意不依賴 is_first_login 判斷，而是「先嘗試以暫時密碼登入，成功即代表前一個
// 生命週期已完成繞過且尚未還原」，確保在同一次執行中被呼叫多次仍是幂等的。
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
  await ensureTempPassword(request, 'manager@demo.com', 'Manager123!');
});

test.afterAll(async ({ request }) => {
  await restoreSeedPassword(request, 'employee@demo.com', 'Employee123!');
  await restoreSeedPassword(request, 'manager@demo.com', 'Manager123!');
});

function lastBusinessDayBefore(date) {
  const d = new Date(date);
  d.setDate(d.getDate() - 1);
  while (d.getDay() === 0 || d.getDay() === 6) {
    d.setDate(d.getDate() - 1);
  }
  return d;
}

function formatDate(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

const targetDate = formatDate(lastBusinessDayBefore(new Date()));

// 帳號已在 beforeAll 改為 TEMP_PASSWORD，一鍵代入按鈕固定填入種子密碼，故一律採手動登入。
async function loginAs(page, email) {
  await page.goto('/login');
  await page.getByLabel('電子郵件').fill(email);
  await page.getByLabel('密碼', { exact: true }).fill(TEMP_PASSWORD);
  await page.getByRole('button', { name: '登入' }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
}

test.describe.serial('補打卡覆蓋：employee 送出 → manager 核准 → employee 確認', () => {
  test('已有出勤紀錄的日期送出補打卡並經核准後，時間與狀態正確更新，全程無 500', async ({ page }) => {
    const responseStatuses = [];
    page.on('response', (response) => {
      if (response.url().includes('/api/')) {
        responseStatuses.push({ url: response.url(), status: response.status() });
      }
    });

    // 1. employee 登入並對已有出勤紀錄的日期送出補打卡申請（09:25 超過寬限期 → 應改判遲到）。
    await loginAs(page, 'employee@demo.com');

    await page.goto('/requests/punch/new');
    await page.getByLabel('類型').selectOption('補上下班卡');
    await page.getByLabel('日期').fill(targetDate);
    await page.getByLabel('上班時間').fill('09:25');
    await page.getByLabel('下班時間').fill('19:00');
    await page.getByLabel('申請理由').fill('e2e 測試：當日確實有到公司但忘記正常打卡');
    await page.getByRole('button', { name: '送出申請' }).click();

    await expect(page).toHaveURL(/\/requests$/);
    await expect(page.getByText('e2e 測試：當日確實有到公司但忘記正常打卡')).toBeVisible();

    await page.getByRole('button', { name: '登出' }).click();
    await expect(page).toHaveURL(/\/login$/);

    // 2. manager 登入，於審核中心看到該筆申請並核准。
    await loginAs(page, 'manager@demo.com');

    await page.goto('/approvals');
    const pendingRow = page.locator('tr', { hasText: 'e2e 測試：當日確實有到公司但忘記正常打卡' });
    await expect(pendingRow).toBeVisible();
    await pendingRow.getByRole('button', { name: '核准' }).click();
    await expect(page.getByText('e2e 測試：當日確實有到公司但忘記正常打卡')).not.toBeVisible();

    await page.getByRole('button', { name: '登出' }).click();
    await expect(page).toHaveURL(/\/login$/);

    // 3. 切回 employee，出勤紀錄頁應顯示該日時間已更新、狀態已改判為遲到。
    await loginAs(page, 'employee@demo.com');

    await page.goto('/attendance');
    await page.getByLabel('起始日期').fill(targetDate);
    await page.getByLabel('結束日期').fill(targetDate);

    const row = page.locator('tr', { hasText: targetDate });
    await expect(row).toContainText('遲到');
    await expect(row.getByText('19:00')).toBeVisible();

    const serverErrors = responseStatuses.filter((entry) => entry.status >= 500);
    expect(serverErrors).toEqual([]);
  });
});

test('manager 嘗試核准自己送出的申請 → 看到無權限提示', async ({ page }) => {
  await loginAs(page, 'manager@demo.com');

  // manager 自己送出一筆補打卡申請。
  await page.goto('/requests/punch/new');
  await page.getByLabel('類型').selectOption('補上班卡');
  await page.getByLabel('日期').fill(targetDate);
  await page.getByLabel('上班時間').fill('09:00');
  await page.getByLabel('申請理由').fill('e2e 測試：manager 自己送出的申請');
  await page.getByRole('button', { name: '送出申請' }).click();
  await expect(page).toHaveURL(/\/requests$/);

  // 待審清單依 design 決策 6 在資料源頭排除自己送出的申請，manager 於審核中心看不到這筆。
  await page.goto('/approvals');
  await expect(page.getByText('e2e 測試：manager 自己送出的申請')).not.toBeVisible();

  // 直接呼叫審核端點驗證：即使繞過 UI，後端仍拒絕自審並回覆繁體中文無權限提示。
  const token = await page.evaluate(() => localStorage.getItem('token'));
  const myRequestsRes = await page.request.get('/api/punch-requests/me', {
    headers: { Authorization: `Bearer ${token}` },
  });
  const { requests } = await myRequestsRes.json();
  const ownRequestId = requests.find((r) => r.reason === 'e2e 測試：manager 自己送出的申請').id;

  const reviewRes = await page.request.patch(`/api/punch-requests/${ownRequestId}/review`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { action: 'approve' },
  });
  expect(reviewRes.status()).toBe(403);
  const body = await reviewRes.json();
  expect(body.error.message).toBe('不得審核自己送出的申請');
});
