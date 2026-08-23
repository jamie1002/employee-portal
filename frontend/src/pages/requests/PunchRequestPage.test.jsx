import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { PunchRequestPage } from './PunchRequestPage.jsx';

vi.mock('../../api/requests.api.js');

describe('PunchRequestPage', () => {
  it("類型切為 both → 出現 requested_out_time 欄位且為必填", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <PunchRequestPage />
      </MemoryRouter>
    );

    expect(screen.queryByLabelText('下班時間')).not.toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('類型'), '補上下班卡');

    const outTimeInput = screen.getByLabelText('下班時間');
    expect(outTimeInput).toBeInTheDocument();
    expect(outTimeInput).toBeRequired();
  });
});
