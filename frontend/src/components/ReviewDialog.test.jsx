import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ReviewDialog } from './ReviewDialog.jsx';
import { ReviewCenterPage } from '../pages/review/ReviewCenterPage.jsx';
import * as requestsApi from '../api/requests.api.js';

vi.mock('../api/requests.api.js');

function buildPendingRequest(overrides = {}) {
  return {
    id: 1,
    user_id: 3,
    applicant_name: '一般員工',
    department_name: '資訊部',
    target_date: '2026-01-15',
    type: 'in',
    reason: '忘記打卡',
    status: 'pending',
    ...overrides,
  };
}

describe('ReviewDialog', () => {
  it('駁回時未填備註 → 送出按鈕停用；填寫後啟用', async () => {
    const user = userEvent.setup();
    const onReject = vi.fn();
    render(<ReviewDialog onApprove={vi.fn()} onReject={onReject} />);

    await user.click(screen.getByRole('button', { name: '駁回' }));
    const confirmButton = screen.getByRole('button', { name: '確認駁回' });
    expect(confirmButton).toBeDisabled();

    await user.type(screen.getByPlaceholderText('請填寫駁回原因'), '證明文件不足');
    expect(confirmButton).toBeEnabled();

    await user.click(confirmButton);
    expect(onReject).toHaveBeenCalledWith('證明文件不足');
  });
});

describe('ReviewCenterPage（透過 ReviewDialog 互動）', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    requestsApi.getPendingLeaveRequests.mockResolvedValue({ requests: [] });
    requestsApi.getPendingOvertimeRequests.mockResolvedValue({ requests: [] });
  });

  it('核准後該筆自清單移除且待審數量減一', async () => {
    const user = userEvent.setup();
    requestsApi.getPendingPunchRequests.mockResolvedValue({ requests: [buildPendingRequest()] });
    requestsApi.reviewPunchRequest.mockResolvedValue({ request: buildPendingRequest({ status: 'approved' }) });

    render(<ReviewCenterPage />);

    await waitFor(() => expect(screen.getByText('補打卡（1）')).toBeInTheDocument());
    expect(screen.getByText('一般員工')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: '核准' }));

    await waitFor(() => expect(screen.getByText('補打卡（0）')).toBeInTheDocument());
    expect(screen.queryByText('一般員工')).not.toBeInTheDocument();
  });

  it('審核回應 409 → 顯示提示並重新載入待審清單', async () => {
    const user = userEvent.setup();
    requestsApi.getPendingPunchRequests
      .mockResolvedValueOnce({ requests: [buildPendingRequest()] })
      .mockResolvedValueOnce({ requests: [] });
    requestsApi.reviewPunchRequest.mockRejectedValue({ response: { status: 409 } });

    render(<ReviewCenterPage />);

    await waitFor(() => expect(screen.getByText('補打卡（1）')).toBeInTheDocument());

    await user.click(screen.getByRole('button', { name: '核准' }));

    await waitFor(() => {
      expect(screen.getByText('此申請已被其他人審核，清單已重新載入')).toBeInTheDocument();
    });
    expect(requestsApi.getPendingPunchRequests).toHaveBeenCalledTimes(2);
    await waitFor(() => expect(screen.getByText('補打卡（0）')).toBeInTheDocument());
  });
});
