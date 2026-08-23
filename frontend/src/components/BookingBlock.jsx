// 以 CSS 百分比定位（design 決策 5）：left / width 皆為相對於 rangeStart–rangeEnd 總長度的比例，
// 純粹以絕對時間戳（epoch ms）相減計算，不涉及執行環境的本地時區，故不受瀏覽器時區設定影響。
export function BookingBlock({ booking, rangeStart, rangeEnd, currentUserId, onClick }) {
  const totalMs = rangeEnd.getTime() - rangeStart.getTime();
  const start = new Date(booking.start_time);
  const end = new Date(booking.end_time);
  const left = ((start.getTime() - rangeStart.getTime()) / totalMs) * 100;
  const width = ((end.getTime() - start.getTime()) / totalMs) * 100;
  const isMine = booking.user_id === currentUserId;

  return (
    <button
      type="button"
      data-mine={isMine}
      onClick={(event) => {
        event.stopPropagation();
        onClick?.(booking);
      }}
      style={{ left: `${left}%`, width: `${width}%` }}
      title={`${booking.title}（${booking.booked_by_name}）`}
      className={`absolute top-1 bottom-1 overflow-hidden rounded-md px-2 py-1 text-left text-xs text-surface-950 ${
        isMine ? 'bg-accent-400 ring-2 ring-accent-600' : 'bg-status-normal'
      }`}
    >
      <p className="truncate font-medium">{booking.title}</p>
      <p className="truncate">{booking.booked_by_name}</p>
    </button>
  );
}
