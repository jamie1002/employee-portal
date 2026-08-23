import { useEffect, useState } from 'react';

// 驗證規則與後端一致（roomBooking.schema.js）：場地／標題／起訖時間必填，結束須晚於開始。
// 起訖時間共用同一個 date（由父層鎖定），故「不得跨日」在此結構下自動成立，不需額外檢查。
export function BookingFormDialog({
  date,
  rooms,
  initialRoomId,
  initialStartTime,
  isSubmitting = false,
  errorMessage = '',
  onSubmit,
  onClose,
}) {
  const [roomId, setRoomId] = useState(initialRoomId ?? rooms[0]?.id ?? '');
  const [title, setTitle] = useState('');
  const [startTime, setStartTime] = useState(initialStartTime ?? '');
  const [endTime, setEndTime] = useState('');
  const [localError, setLocalError] = useState('');

  useEffect(() => {
    if (initialRoomId != null) setRoomId(initialRoomId);
    if (initialStartTime) setStartTime(initialStartTime);
  }, [initialRoomId, initialStartTime]);

  async function handleSubmit(event) {
    event.preventDefault();
    setLocalError('');

    if (!roomId || !title.trim() || !startTime || !endTime) {
      setLocalError('請完整填寫場地、標題與起訖時間');
      return;
    }
    if (endTime <= startTime) {
      setLocalError('結束時間必須晚於開始時間');
      return;
    }

    await onSubmit({
      room_id: Number(roomId),
      title: title.trim(),
      start_time: `${date}T${startTime}:00+08:00`,
      end_time: `${date}T${endTime}:00+08:00`,
    });
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <form onSubmit={handleSubmit} className="glass-panel w-full max-w-md space-y-4 rounded-xl p-6">
        <h3 className="text-lg font-semibold text-text-primary">新增場地預約</h3>

        {(localError || errorMessage) && (
          <p className="text-sm text-status-danger">{localError || errorMessage}</p>
        )}

        <div>
          <label htmlFor="bookingRoom" className="mb-1 block text-xs text-text-muted">
            場地
          </label>
          <select
            id="bookingRoom"
            value={roomId}
            onChange={(event) => setRoomId(event.target.value)}
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          >
            {rooms.map((room) => (
              <option key={room.id} value={room.id}>
                {room.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="bookingTitle" className="mb-1 block text-xs text-text-muted">
            標題
          </label>
          <input
            id="bookingTitle"
            type="text"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          />
        </div>

        <div className="flex flex-wrap gap-4">
          <div>
            <label htmlFor="bookingStart" className="mb-1 block text-xs text-text-muted">
              開始時間
            </label>
            <input
              id="bookingStart"
              type="time"
              value={startTime}
              onChange={(event) => setStartTime(event.target.value)}
              className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
            />
          </div>
          <div>
            <label htmlFor="bookingEnd" className="mb-1 block text-xs text-text-muted">
              結束時間
            </label>
            <input
              id="bookingEnd"
              type="time"
              value={endTime}
              onChange={(event) => setEndTime(event.target.value)}
              className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
            />
          </div>
        </div>

        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-border-subtle px-3 py-2 text-sm text-text-secondary"
          >
            取消
          </button>
          <button
            type="submit"
            disabled={isSubmitting}
            className="rounded-lg bg-accent-500 px-4 py-2 text-sm font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50"
          >
            {isSubmitting ? '送出中...' : '送出預約'}
          </button>
        </div>
      </form>
    </div>
  );
}
