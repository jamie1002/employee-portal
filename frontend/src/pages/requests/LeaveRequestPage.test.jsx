import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { LeaveRequestPage } from './LeaveRequestPage.jsx';
import * as settingsApi from '../../api/settings.api.js';

vi.mock('../../api/settings.api.js');
vi.mock('../../api/requests.api.js');

describe('LeaveRequestPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    settingsApi.getSettings.mockResolvedValue({
      settings: {
        work_start_time: '09:00:00',
        work_end_time: '18:00:00',
        grace_period_minutes: 10,
        lunch_start_time: '12:00:00',
        lunch_end_time: '13:00:00',
      },
    });
  });

  it('選定跨週末區間（週五 09:00 至下週一 18:00）→ 預估時數為 16（扣除午休），與後端計算規則一致', async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <LeaveRequestPage />
      </MemoryRouter>
    );

    await waitFor(() => expect(settingsApi.getSettings).toHaveBeenCalled());

    // 2026-03-06 為週五，2026-03-09 為下週一，兩個工作日各扣 1 小時午休 = 16 小時。
    await user.type(screen.getByLabelText('開始日期'), '2026-03-06');
    await user.type(screen.getByLabelText('開始時間'), '09:00');
    await user.type(screen.getByLabelText('結束日期'), '2026-03-09');
    await user.type(screen.getByLabelText('結束時間'), '18:00');

    await waitFor(() => {
      expect(screen.getByText('16')).toBeInTheDocument();
    });
  });
});
