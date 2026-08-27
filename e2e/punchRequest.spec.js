import { test, expect } from '@playwright/test';

// 對應 SPEC.md §9.2 驗收情境 2：補打卡覆蓋。全程以單一 test 涵蓋
// employee 送出 → manager 核准 → employee 查看結果，並在過程中攔截所有網路回應，
// 斷言全程無 500（見 design 決策 1：COALESCE 缺失或交易誤用最容易在此處產生 500 或靜默壞資料）。
// 依賴 `npm run db:reset` 後的種子資料：employee（id 3）近 13 天的平日皆已有出勤紀錄。

// 三組展示帳號固定 is_first_login=false 且密碼不可變更（見 auth.service.js 的
// DEMO_ACCOUNT_EMAILS 鎖定），因此不需要像過去那樣繞過首次登入導向，直接以種子密碼登入即可。
const SEED_PASSWORDS = {
  'employee@demo.com': 'Employee123!',
  'manager@demo.com': 'Manager123!',
};

function formatDate(date) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

// 種子資料的 2026 年國定假日（見 db/seed/001_seed.sql），跟週末一起排除，避免補打卡
// 核准後因為落在非工作日而被判定 status='holiday_work' 而非預期的 'late'。
const SEEDED_HOLIDAYS = new Set([
  '2026-01-01', '2026-02-16', '2026-02-17', '2026-02-18', '2026-02-19',
  '2026-02-28', '2026-04-04', '2026-04-05', '2026-05-01', '2026-06-19',
  '2026-09-25', '2026-09-28', '2026-10-10', '2026-10-25', '2026-12-25',
]);

function lastBusinessDayBefore(date) {
  const d = new Date(date);
  d.setDate(d.getDate() - 1);
  while (d.getDay() === 0 || d.getDay() === 6 || SEEDED_HOLIDAYS.has(formatDate(d))) {
    d.setDate(d.getDate() - 1);
  }
  return d;
}

// 這是一套展示系統，「今天」由虛擬時鐘決定（見 db/seed/001_seed.sql 的固定錨點
// DATE '2026-08-24'，db:reset 後一律回到這個起點），不是這台機器的真實日期——用
// new Date() 算出來的「最近工作日」只要跟真實日期一起往前走，遲早會超過虛擬時鐘
// 卡死的 2026-08-24，被後端判定為未來日期而遭拒（實測：2026-08-28 執行時算出
// 2026-08-27，虛擬時鐘卻停在 2026-08-24，補打卡直接被拒絕「不得為未來日期」）。
// 改成以這個固定錨點為基準往前推，測試結果就跟執行當下的真實日期完全無關。
const DEMO_CLOCK_TODAY = new Date(2026, 7, 24);
const targetDate = formatDate(lastBusinessDayBefore(DEMO_CLOCK_TODAY));

async function loginAs(page, email) {
  await page.goto('/login');
  await page.getByLabel('電子郵件').fill(email);
  await page.getByLabel('密碼', { exact: true }).fill(SEED_PASSWORDS[email]);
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
