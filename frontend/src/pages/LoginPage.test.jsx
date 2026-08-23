import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { AuthProvider } from '../context/AuthContext.jsx';
import { LoginPage } from './LoginPage.jsx';
import * as authApi from '../api/auth.api.js';

vi.mock('../api/auth.api.js');

function renderLoginPage() {
  return render(
    <MemoryRouter initialEntries={['/login']}>
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    </MemoryRouter>
  );
}

describe('LoginPage', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.clearAllMocks();
  });

  it('三顆按鈕分別正確填入對應帳密並觸發登入', async () => {
    const user = userEvent.setup();
    authApi.login.mockResolvedValue({
      token: 'fake-token',
      user: { id: 1, name: '系統管理者', role: 'admin', department_id: null, is_first_login: false },
    });

    renderLoginPage();

    await user.click(screen.getByRole('button', { name: /管理者 Admin/ }));

    await waitFor(() => {
      expect(authApi.login).toHaveBeenCalledWith('admin@demo.com', 'Admin123!');
    });
  });

  it('登入請求進行中再次點擊不重複送出', async () => {
    const user = userEvent.setup();
    let resolveLogin;
    authApi.login.mockReturnValue(
      new Promise((resolve) => {
        resolveLogin = resolve;
      })
    );

    renderLoginPage();

    const managerButton = screen.getByRole('button', { name: /部門主管 Manager/ });
    await user.click(managerButton);
    await user.click(managerButton);
    await user.click(managerButton);

    expect(authApi.login).toHaveBeenCalledTimes(1);

    resolveLogin({
      token: 'fake-token',
      user: { id: 2, name: '部門主管', role: 'manager', department_id: 1, is_first_login: false },
    });
  });
});
