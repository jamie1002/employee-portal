import { test, expect } from '@playwright/test';

// 對應 SPEC.md §9.2 驗收情境 1：首次登入改密碼。
//
// 三組展示帳號（admin/manager/employee@demo.com）固定 is_first_login=false 且密碼
// 不可變更（見 backend/src/services/auth.service.js 的 DEMO_ACCOUNT_EMAILS 鎖定），
// 一鍵代入按鈕會直接登入，不再強制走改密碼流程——訪客體驗此功能改為「登入後自行
// 建立一個新員工帳號」，因此本檔改用 admin 在 beforeAll 建立的一個全新員工帳號測試，
// 而非展示帳號本身。用 test.describe.serial 依序執行，因為後面的測試依賴前面測試
// 留下的登入狀態（改密碼、以新密碼登入）；afterAll 刪除這個測試帳號，避免重複執行
// 本檔時因 email 重複而建立失敗。
test.describe.serial('首次登入改密碼', () => {
  const NEW_HIRE_EMAIL = 'e2e-newhire@demo.com';
  const OLD_PASSWORD = 'Newhire123!';
  const NEW_PASSWORD = 'NewPass456!';
  let adminToken;
  let newHireId;

  test.beforeAll(async ({ request }) => {
    const adminLoginRes = await request.post('/api/auth/login', {
      data: { email: 'admin@demo.com', password: 'Admin123!' },
    });
    ({ token: adminToken } = await adminLoginRes.json());

    const createRes = await request.post('/api/users', {
      headers: { Authorization: `Bearer ${adminToken}` },
      data: {
        name: 'E2E 新進員工',
        email: NEW_HIRE_EMAIL,
        role: 'employee',
        department_id: 1,
        password: OLD_PASSWORD,
      },
    });
    if (!createRes.ok()) {
      throw new Error(`[auth.spec] 建立測試用新進員工失敗：${createRes.status()} ${await createRes.text()}`);
    }
    const { user } = await createRes.json();
    newHireId = user.id;
  });

  test.afterAll(async ({ request }) => {
    if (!newHireId) return;
    await request.delete(`/api/users/${newHireId}`, {
      headers: { Authorization: `Bearer ${adminToken}` },
    });
  });

  async function loginAsNewHire(page, password) {
    await page.goto('/login');
    await page.getByLabel('電子郵件').fill(NEW_HIRE_EMAIL);
    await page.getByLabel('密碼', { exact: true }).fill(password);
    await page.getByRole('button', { name: '登入' }).click();
  }

  test('新建帳號首次登入 → 被導向 /change-password', async ({ page }) => {
    await loginAsNewHire(page, OLD_PASSWORD);

    await expect(page).toHaveURL(/\/change-password$/);
  });

  test('手動輸入 /dashboard 網址 → 仍被導回 /change-password', async ({ page }) => {
    await loginAsNewHire(page, OLD_PASSWORD);
    await expect(page).toHaveURL(/\/change-password$/);

    await page.goto('/dashboard');
    await expect(page).toHaveURL(/\/change-password$/);
  });

  test('完成密碼修改 → 進入儀表板', async ({ page }) => {
    await loginAsNewHire(page, OLD_PASSWORD);
    await expect(page).toHaveURL(/\/change-password$/);

    await page.getByLabel('舊密碼', { exact: true }).fill(OLD_PASSWORD);
    await page.getByLabel('新密碼', { exact: true }).fill(NEW_PASSWORD);
    await page.getByLabel('確認新密碼', { exact: true }).fill(NEW_PASSWORD);
    await page.getByRole('button', { name: '確認修改' }).click();

    await expect(page).toHaveURL(/\/dashboard$/);
  });

  test('登出 → 以新密碼登入成功，且不再被導向改密碼頁', async ({ page }) => {
    // 此時新進員工的密碼已在前一個測試改為 NEW_PASSWORD。
    await loginAsNewHire(page, NEW_PASSWORD);
    await expect(page).toHaveURL(/\/dashboard$/);

    await page.getByRole('button', { name: '登出' }).click();
    await expect(page).toHaveURL(/\/login$/);

    await loginAsNewHire(page, NEW_PASSWORD);
    await expect(page).toHaveURL(/\/dashboard$/);
  });

  test('以舊密碼登入 → 顯示錯誤訊息且停留在登入頁', async ({ page }) => {
    await loginAsNewHire(page, OLD_PASSWORD);

    await expect(page.getByText('電子郵件或密碼錯誤')).toBeVisible();
    await expect(page).toHaveURL(/\/login$/);
  });
});

test.describe('一鍵代入測試帳號：直接登入，不強制改密碼', () => {
  test('點擊「👑 管理者 Admin」→ 直接進入儀表板，不會被導向 /change-password', async ({ page }) => {
    await page.goto('/login');
    await page.getByRole('button', { name: /管理者 Admin/ }).click();

    await expect(page).toHaveURL(/\/dashboard$/);
  });

  test('展示帳號嘗試改密碼 → 403，帳密維持不變', async ({ page, request }) => {
    const loginRes = await request.post('/api/auth/login', {
      data: { email: 'employee@demo.com', password: 'Employee123!' },
    });
    const { token } = await loginRes.json();

    const changeRes = await request.post('/api/auth/change-password', {
      headers: { Authorization: `Bearer ${token}` },
      data: { oldPassword: 'Employee123!', newPassword: 'ShouldFail123!' },
    });
    expect(changeRes.status()).toBe(403);

    const stillWorksRes = await request.post('/api/auth/login', {
      data: { email: 'employee@demo.com', password: 'Employee123!' },
    });
    expect(stillWorksRes.ok()).toBe(true);
  });
});
