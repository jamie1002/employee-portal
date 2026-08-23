import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { BookingTimeline } from './BookingTimeline.jsx';

const ROOMS = [
  { id: 1, name: '大會議室', capacity: 20, location_info: null },
  { id: 2, name: '小會議室 1', capacity: 6, location_info: null },
  { id: 3, name: '小會議室 2', capacity: 6, location_info: null },
  { id: 4, name: '交誼廳', capacity: 15, location_info: null },
];

const DATE = '2026-03-05';

// 09:00–11:00（台北時區）以 UTC 表示為 01:00–03:00，時間軸自 08:00 起算。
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

describe('BookingTimeline', () => {
  it('四個場地全部渲染，順序穩定', () => {
    const { container } = render(<BookingTimeline date={DATE} rooms={ROOMS} bookings={[]} currentUserId={3} />);

    const positions = ROOMS.map((room) => container.textContent.indexOf(room.name));
    expect(positions.every((pos) => pos >= 0)).toBe(true);
    expect(positions).toEqual([...positions].sort((a, b) => a - b));
  });

  it('一筆 09:00–11:00 的預約（時間軸自 08:00 起算）→ 色塊的 left 與 width 百分比正確', () => {
    render(
      <BookingTimeline date={DATE} rooms={ROOMS} bookings={[buildBooking()]} currentUserId={3} />
    );

    const block = screen.getByRole('button', { name: /部門週會/ });
    const left = parseFloat(block.style.left);
    const width = parseFloat(block.style.width);

    expect(left).toBeCloseTo((1 / 12) * 100, 4);
    expect(width).toBeCloseTo((2 / 12) * 100, 4);
  });

  it('自己的預約色塊具備區隔樣式', () => {
    render(
      <BookingTimeline date={DATE} rooms={ROOMS} bookings={[buildBooking({ user_id: 3 })]} currentUserId={3} />
    );

    const own = screen.getByRole('button', { name: /部門週會/ });
    expect(own).toHaveAttribute('data-mine', 'true');
  });

  it('他人的預約色塊不具備「自己」的區隔樣式', () => {
    render(
      <BookingTimeline date={DATE} rooms={ROOMS} bookings={[buildBooking({ user_id: 99 })]} currentUserId={3} />
    );

    const others = screen.getByRole('button', { name: /部門週會/ });
    expect(others).toHaveAttribute('data-mine', 'false');
  });

  it('當日無預約 → 仍渲染場地與刻度並顯示空狀態', () => {
    render(<BookingTimeline date={DATE} rooms={ROOMS} bookings={[]} currentUserId={3} />);

    for (const room of ROOMS) {
      expect(screen.getByText(room.name)).toBeInTheDocument();
    }
    expect(screen.getByText('08:00')).toBeInTheDocument();
    expect(screen.getByText('20:00')).toBeInTheDocument();
    expect(screen.getByText('這一天目前沒有任何場地預約')).toBeInTheDocument();
  });
});
