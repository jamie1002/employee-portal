import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { VenueBookingPage } from './VenueBookingPage.jsx';
import * as roomsApi from '../api/rooms.api.js';

vi.mock('../api/rooms.api.js');

let mockUser = { id: 3, name: '一般員工', role: 'employee' };
vi.mock('../context/AuthContext.jsx', () => ({
  useAuth: () => ({ user: mockUser }),
}));

const ROOMS = [
  { id: 1, name: '大會議室', capacity: 20, location_info: null },
  { id: 2, name: '小會議室 1', capacity: 6, location_info: null },
  { id: 3, name: '小會議室 2', capacity: 6, location_info: null },
  { id: 4, name: '交誼廳', capacity: 15, location_info: null },
];

function buildBooking(overrides = {}) {
  return {
    id: 1,
    room_id: 1,
    user_id: 3,
    title: '部門週會',
    start_time: '2026-03-05T01:00:00.000Z',
    end_time: '2026-03-05T03:00:00.000Z',
    status: 'confirmed',
    room_name: '大會議室',
    booked_by_name: '一般員工',
    ...overrides,
  };
}

describe('VenueBookingPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUser = { id: 3, name: '一般員工', role: 'employee' };
    roomsApi.getRooms.mockResolvedValue({ rooms: ROOMS });
  });

  it('預約回應 409 → 顯示含預約人姓名的衝突提示，並重新載入時間軸使畫面同步', async () => {
    const user = userEvent.setup();
    roomsApi.getRoomBookings
      .mockResolvedValueOnce({ bookings: [] })
      .mockResolvedValueOnce({ bookings: [buildBooking({ user_id: 99, booked_by_name: '部門主管' })] });
    roomsApi.createRoomBooking.mockRejectedValue({
      response: { status: 409, data: { error: { message: '此時段與既有預約衝突：09:00–11:00（部門主管）' } } },
    });

    render(<VenueBookingPage />);

    const track = await screen.findByTestId('room-track-1');
    vi.spyOn(track, 'getBoundingClientRect').mockReturnValue({
      left: 0,
      width: 600,
      top: 0,
      height: 40,
      right: 600,
      bottom: 40,
    });
    await user.click(track);

    await user.type(screen.getByLabelText('標題'), '衝突測試');
    await user.type(screen.getByLabelText('結束時間'), '15:00');
    await user.click(screen.getByRole('button', { name: '送出預約' }));

    await waitFor(() => {
      expect(screen.getByText(/此時段與既有預約衝突/)).toBeInTheDocument();
    });
    expect(screen.getByText(/此時段與既有預約衝突/).textContent).toContain('部門主管');

    // 衝突後重新載入，時間軸應反映最新的佔用狀況（該衝突時段的色塊出現）。
    await waitFor(() => {
      expect(screen.getByRole('button', { name: /部門週會/ })).toBeInTheDocument();
    });
    expect(roomsApi.getRoomBookings).toHaveBeenCalledTimes(2);
  });

  it('點擊他人色塊（非 admin）不顯示取消選項；點擊自己的色塊顯示取消選項', async () => {
    const user = userEvent.setup();
    roomsApi.getRoomBookings.mockResolvedValue({
      bookings: [
        buildBooking({ id: 1, user_id: 3, title: '我的預約' }),
        buildBooking({ id: 2, user_id: 99, title: '他人的預約', booked_by_name: '部門主管' }),
      ],
    });

    render(<VenueBookingPage />);

    await user.click(await screen.findByRole('button', { name: /他人的預約/ }));
    expect(screen.queryByRole('button', { name: '取消預約' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '強制釋放' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '關閉' }));

    await user.click(screen.getByRole('button', { name: /我的預約/ }));
    expect(screen.getByRole('button', { name: '取消預約' })).toBeInTheDocument();
  });

  it('admin 點擊任何人的色塊 → 顯示強制釋放選項', async () => {
    mockUser = { id: 1, name: '系統管理者', role: 'admin' };
    const user = userEvent.setup();
    roomsApi.getRoomBookings.mockResolvedValue({
      bookings: [buildBooking({ id: 2, user_id: 99, title: '他人的預約', booked_by_name: '部門主管' })],
    });

    render(<VenueBookingPage />);

    await user.click(await screen.findByRole('button', { name: /他人的預約/ }));
    expect(screen.getByRole('button', { name: '強制釋放' })).toBeInTheDocument();
  });
});
