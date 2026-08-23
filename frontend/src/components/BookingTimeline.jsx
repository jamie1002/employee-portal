import { BookingBlock } from './BookingBlock.jsx';

// 涵蓋營業時段的固定範圍（design 決策 5）：純 CSS 百分比定位，不引入圖表函式庫。
export const TIMELINE_START_HOUR = 8;
export const TIMELINE_END_HOUR = 20;

function pad(n) {
  return String(n).padStart(2, '0');
}

function rangeFor(date) {
  return {
    start: new Date(`${date}T${pad(TIMELINE_START_HOUR)}:00:00+08:00`),
    end: new Date(`${date}T${pad(TIMELINE_END_HOUR)}:00:00+08:00`),
  };
}

function hourTicks() {
  const ticks = [];
  for (let hour = TIMELINE_START_HOUR; hour <= TIMELINE_END_HOUR; hour += 1) {
    ticks.push(hour);
  }
  return ticks;
}

export function BookingTimeline({ date, rooms, bookings, currentUserId, onSlotClick, onBlockClick }) {
  const { start: rangeStart, end: rangeEnd } = rangeFor(date);
  const totalMinutes = (TIMELINE_END_HOUR - TIMELINE_START_HOUR) * 60;
  const ticks = hourTicks();

  // 點擊時間軸空白時段依點擊位置換算出對應時間（30 分鐘為刻度），供表單預先填入
  // （booking-timeline spec：由時間軸發起預約）。全程僅在「營業時段起算的分鐘偏移量」
  // 空間內運算，不經過 Date 物件的本地時區轉換，避免瀏覽器時區設定造成誤差。
  function handleTrackClick(event, roomId) {
    if (event.target !== event.currentTarget) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const ratio = Math.min(Math.max((event.clientX - rect.left) / rect.width, 0), 1);
    const roundedMinutes = Math.round((ratio * totalMinutes) / 30) * 30;
    const hour = TIMELINE_START_HOUR + Math.floor(roundedMinutes / 60);
    const minute = roundedMinutes % 60;
    onSlotClick?.(roomId, `${pad(hour)}:${pad(minute)}`);
  }

  return (
    <div className="glass-panel rounded-xl p-4">
      <div className="overflow-x-auto">
        <div className="min-w-[720px]">
          <div className="ml-32 flex text-xs text-text-muted">
            {ticks.map((hour) => (
              <span key={hour} className="flex-1 border-l border-border-subtle pl-1">
                {pad(hour)}:00
              </span>
            ))}
          </div>

          <div className="mt-2 space-y-2">
            {rooms.map((room) => (
              <div key={room.id} className="flex items-center">
                <div className="w-32 shrink-0 truncate pr-3 text-sm text-text-secondary">{room.name}</div>
                <div
                  data-testid={`room-track-${room.id}`}
                  onClick={(event) => handleTrackClick(event, room.id)}
                  className="relative h-10 flex-1 cursor-pointer rounded-lg border border-border-subtle bg-surface-900"
                >
                  {bookings
                    .filter((booking) => booking.room_id === room.id)
                    .map((booking) => (
                      <BookingBlock
                        key={booking.id}
                        booking={booking}
                        rangeStart={rangeStart}
                        rangeEnd={rangeEnd}
                        currentUserId={currentUserId}
                        onClick={onBlockClick}
                      />
                    ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {bookings.length === 0 && (
        <p className="mt-4 text-center text-sm text-text-secondary">這一天目前沒有任何場地預約</p>
      )}
    </div>
  );
}
