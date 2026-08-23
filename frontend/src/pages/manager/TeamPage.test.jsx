import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { TeamPage } from './TeamPage.jsx';
import * as usersApi from '../../api/users.api.js';

vi.mock('../../api/users.api.js');

let mockUser = { id: 2, name: '部門主管', role: 'manager', department_id: 1 };
vi.mock('../../context/AuthContext.jsx', () => ({
  useAuth: () => ({ user: mockUser }),
}));

describe('TeamPage（manager 唯讀部門成員檢視）', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUser = { id: 2, name: '部門主管', role: 'manager', department_id: 1 };
    usersApi.getUsers.mockResolvedValue({
      users: [
        { id: 2, name: '部門主管', email: 'manager@demo.com', role: 'manager', department_id: 1 },
        { id: 3, name: '一般員工', email: 'employee@demo.com', role: 'employee', department_id: 1 },
      ],
    });
  });

  it('顯示部門成員清單，不渲染任何建立、修改、刪除按鈕', async () => {
    render(<TeamPage />);

    await waitFor(() => expect(screen.getByText('employee@demo.com')).toBeInTheDocument());
    expect(screen.getByText('manager@demo.com')).toBeInTheDocument();

    expect(screen.queryByRole('button', { name: /建立/ })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /編輯/ })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /刪除/ })).not.toBeInTheDocument();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  });

  it('employee 檢視此頁 → 不渲染任何內容', () => {
    mockUser = { id: 3, name: '一般員工', role: 'employee', department_id: 1 };
    render(<TeamPage />);

    expect(screen.queryByText('部門成員')).not.toBeInTheDocument();
  });
});
