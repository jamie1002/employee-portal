import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { PunchPanel } from './PunchPanel.jsx';
import * as attendanceApi from '../api/attendance.api.js';
import * as settingsApi from '../api/settings.api.js';

vi.mock('../api/attendance.api.js');
vi.mock('../api/settings.api.js');

// PunchPanel 內部改用 useNavigate（下班打卡超過 19 點的彈窗選「申請加班」時導頁），
// 元件測試須提供 Router context 才能渲染，否則會拋出
// 「useNavigate() may be used only in the context of a <Router> component」。
function renderPunchPanel() {
  return render(
    <MemoryRouter>
      <PunchPanel />
    </MemoryRouter>
  );
}

function buildToday(overrides = {}) {
  return {
    punch_date: '2026-03-04',
    punch_in_time: null,
    punch_out_time: null,
    status: null,
    work_hours: null,
    has_punched_in: false,
    has_punched_out: false,
    ...overrides,
  };
}

describe('PunchPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    settingsApi.getSettings.mockResolvedValue({
      settings: { work_start_time: '09:00:00', work_end_time: '18:00:00', grace_period_minutes: 10 },
    });
  });

  it('尚未打卡時「上班打卡」啟用、「下班打卡」停用', async () => {
    attendanceApi.getToday.mockResolvedValue({ attendance: buildToday() });
    renderPunchPanel();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: '上班打卡' })).toBeEnabled();
    });
    expect(screen.getByRole('button', { name: '下班打卡' })).toBeDisabled();
  });

  it('已上班未下班時按鈕狀態互換，且顯示打卡時間與狀態徽章', async () => {
    attendanceApi.getToday.mockResolvedValue({
      attendance: buildToday({
        punch_in_time: '2026-03-04T01:05:00.000Z',
        status: 'normal',
        has_punched_in: true,
      }),
    });
    renderPunchPanel();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: '下班打卡' })).toBeEnabled();
    });
    expect(screen.getByRole('button', { name: '上班打卡' })).toBeDisabled();
    expect(screen.getByText('正常')).toBeInTheDocument();
    expect(screen.getByText(/09:05/)).toBeInTheDocument();
  });

  it('打卡成功後狀態卡即時更新，未觸發頁面重新載入', async () => {
    const user = userEvent.setup();
    attendanceApi.getToday.mockResolvedValue({ attendance: buildToday() });
    attendanceApi.punchIn.mockResolvedValue({
      attendance: buildToday({
        punch_in_time: '2026-03-04T01:05:00.000Z',
        status: 'normal',
        has_punched_in: true,
      }),
    });

    renderPunchPanel();
    await waitFor(() => expect(screen.getByRole('button', { name: '上班打卡' })).toBeEnabled());

    await user.click(screen.getByRole('button', { name: '上班打卡' }));

    await waitFor(() => {
      expect(screen.getByRole('button', { name: '下班打卡' })).toBeEnabled();
    });
    expect(attendanceApi.getToday).toHaveBeenCalledTimes(1);
  });

  it('打卡回應 409 時顯示錯誤提示並重新取得今日狀態', async () => {
    const user = userEvent.setup();
    attendanceApi.getToday
      .mockResolvedValueOnce({ attendance: buildToday() })
      .mockResolvedValueOnce({
        attendance: buildToday({
          punch_in_time: '2026-03-04T01:05:00.000Z',
          status: 'normal',
          has_punched_in: true,
        }),
      });
    attendanceApi.punchIn.mockRejectedValue({
      response: { data: { error: { message: '今日已完成上班打卡' } } },
    });

    renderPunchPanel();
    await waitFor(() => expect(screen.getByRole('button', { name: '上班打卡' })).toBeEnabled());

    await user.click(screen.getByRole('button', { name: '上班打卡' }));

    await waitFor(() => {
      expect(screen.getByText('今日已完成上班打卡')).toBeInTheDocument();
    });
    expect(attendanceApi.getToday).toHaveBeenCalledTimes(2);
    await waitFor(() => {
      expect(screen.getByRole('button', { name: '下班打卡' })).toBeEnabled();
    });
  });

  it('送出中再次點擊不重複送出', async () => {
    const user = userEvent.setup();
    attendanceApi.getToday.mockResolvedValue({ attendance: buildToday() });
    let resolvePunchIn;
    attendanceApi.punchIn.mockReturnValue(
      new Promise((resolve) => {
        resolvePunchIn = resolve;
      })
    );

    renderPunchPanel();
    await waitFor(() => expect(screen.getByRole('button', { name: '上班打卡' })).toBeEnabled());

    const punchInButton = screen.getByRole('button', { name: /上班打卡/ });
    await user.click(punchInButton);
    await user.click(punchInButton);
    await user.click(punchInButton);

    expect(attendanceApi.punchIn).toHaveBeenCalledTimes(1);

    resolvePunchIn({ attendance: buildToday({ has_punched_in: true, status: 'normal' }) });
  });
});
