import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { DemoResetButton } from './DemoResetButton.jsx';
import { useAuth } from '../context/AuthContext.jsx';
import * as demoApi from '../api/demo.api.js';

vi.mock('../context/AuthContext.jsx', () => ({
  useAuth: vi.fn(),
}));
vi.mock('../api/demo.api.js');

describe('DemoResetButton', () => {
  const logout = vi.fn();

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(useAuth).mockReturnValue({ logout });
  });

  it('點擊後彈出確認對話框，未確認不送出請求', async () => {
    const user = userEvent.setup();
    render(<DemoResetButton />);

    await user.click(screen.getByRole('button', { name: '重置展示資料' }));

    expect(screen.getByText(/此操作將清除所有非種子資料/)).toBeInTheDocument();
    expect(demoApi.resetDemoData).not.toHaveBeenCalled();
  });

  it('執行中按鈕停用，不可重複觸發', async () => {
    const user = userEvent.setup();
    let resolveReset;
    demoApi.resetDemoData.mockReturnValue(
      new Promise((resolve) => {
        resolveReset = resolve;
      })
    );

    render(<DemoResetButton />);
    await user.click(screen.getByRole('button', { name: '重置展示資料' }));

    const confirmButton = screen.getByRole('button', { name: '確認重置' });
    await user.click(confirmButton);
    await waitFor(() => expect(screen.getByRole('button', { name: '重置中...' })).toBeDisabled());

    await user.click(screen.getByRole('button', { name: '重置中...' }));
    expect(demoApi.resetDemoData).toHaveBeenCalledTimes(1);

    resolveReset({ counts: { rooms: 4 } });
  });

  it('重置成功後觸發登出並導向登入頁', async () => {
    const user = userEvent.setup();
    demoApi.resetDemoData.mockResolvedValue({ counts: { rooms: 4, system_settings: 1 } });

    render(<DemoResetButton />);
    await user.click(screen.getByRole('button', { name: '重置展示資料' }));
    await user.click(screen.getByRole('button', { name: '確認重置' }));

    await waitFor(() => expect(logout).toHaveBeenCalledTimes(1));
    expect(screen.getByText(/展示資料已重置/)).toBeInTheDocument();
  });
});
