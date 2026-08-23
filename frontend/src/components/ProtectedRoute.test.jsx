import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { ProtectedRoute } from './ProtectedRoute.jsx';
import { useAuth } from '../context/AuthContext.jsx';

vi.mock('../context/AuthContext.jsx', () => ({
  useAuth: vi.fn(),
}));

function renderWithRoute(initialPath) {
  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route path="/login" element={<div>登入頁</div>} />
        <Route element={<ProtectedRoute />}>
          <Route path="/change-password" element={<div>改密碼頁</div>} />
          <Route path="/dashboard" element={<div>儀表板</div>} />
          <Route path="/other" element={<div>其他頁面</div>} />
        </Route>
      </Routes>
    </MemoryRouter>
  );
}

describe('ProtectedRoute', () => {
  beforeEach(() => {
    vi.mocked(useAuth).mockReset();
  });

  it('未登入導向登入頁', () => {
    vi.mocked(useAuth).mockReturnValue({ user: null, isLoading: false });

    renderWithRoute('/dashboard');

    expect(screen.getByText('登入頁')).toBeInTheDocument();
    expect(screen.queryByText('儀表板')).not.toBeInTheDocument();
  });

  it('is_first_login 為 true 時導向改密碼頁，即使目標是其他受保護頁面', () => {
    vi.mocked(useAuth).mockReturnValue({
      user: { id: 3, role: 'employee', is_first_login: true },
      isLoading: false,
    });

    renderWithRoute('/dashboard');
    expect(screen.getByText('改密碼頁')).toBeInTheDocument();
  });

  it('is_first_login 為 true 時無法繞道其他受保護頁面', () => {
    vi.mocked(useAuth).mockReturnValue({
      user: { id: 3, role: 'employee', is_first_login: true },
      isLoading: false,
    });

    renderWithRoute('/other');
    expect(screen.getByText('改密碼頁')).toBeInTheDocument();
    expect(screen.queryByText('其他頁面')).not.toBeInTheDocument();
  });

  it('is_first_login 為 false 時可正常存取受保護頁面', () => {
    vi.mocked(useAuth).mockReturnValue({
      user: { id: 3, role: 'employee', is_first_login: false },
      isLoading: false,
    });

    renderWithRoute('/dashboard');
    expect(screen.getByText('儀表板')).toBeInTheDocument();
  });
});
