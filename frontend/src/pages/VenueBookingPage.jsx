import { useState } from 'react';
import { useAuth } from '../context/AuthContext.jsx';
import { useRoomBookings } from '../hooks/useRoomBookings.js';
import { BookingTimeline } from '../components/BookingTimeline.jsx';
import { BookingFormDialog } from '../components/BookingFormDialog.jsx';

function pad(n) {
  return String(n).padStart(2, '0');
}

function todayInTaipei() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Taipei',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const map = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  return `${map.year}-${map.month}-${map.day}`;
}

function errorMessageOf(err, fallback) {
  return err.response?.data?.error?.message ?? fallback;
}

export function VenueBookingPage() {
  const { user } = useAuth();
  const [date, setDate] = useState(todayInTaipei);
  const { rooms, bookings, isLoading, isSubmitting, createBooking, cancelBooking, forceRelease } =
    useRoomBookings(date);

  const [formState, setFormState] = useState(null);
  const [formError, setFormError] = useState('');
  const [selectedBooking, setSelectedBooking] = useState(null);
  const [actionError, setActionError] = useState('');

  function handleSlotClick(roomId, startTime) {
    setFormError('');
    setFormState({ roomId, startTime });
  }

  async function handleSubmitBooking(payload) {
    setFormError('');
    try {
      await createBooking(payload);
      setFormState(null);
    } catch (err) {
      setFormError(errorMessageOf(err, '預約失敗，請稍後再試'));
    }
  }

  function handleBlockClick(booking) {
    setActionError('');
    setSelectedBooking(booking);
  }

  async function handleCancel(booking) {
    setActionError('');
    try {
      await cancelBooking(booking.id);
      setSelectedBooking(null);
    } catch (err) {
      setActionError(errorMessageOf(err, '取消失敗，請稍後再試'));
    }
  }

  async function handleForceRelease(booking) {
    setActionError('');
    try {
      await forceRelease(booking.id);
      setSelectedBooking(null);
    } catch (err) {
      setActionError(errorMessageOf(err, '強制釋放失敗，請稍後再試'));
    }
  }

  const isMine = selectedBooking?.user_id === user.id;
  const isAdmin = user.role === 'admin';

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold text-text-primary">場地借用</h2>
        <div>
          <label htmlFor="bookingDate" className="mb-1 block text-xs text-text-muted">
            日期
          </label>
          <input
            id="bookingDate"
            type="date"
            value={date}
            onChange={(event) => setDate(event.target.value)}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          />
        </div>
      </div>

      {isLoading ? (
        <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>
      ) : (
        <BookingTimeline
          date={date}
          rooms={rooms}
          bookings={bookings}
          currentUserId={user.id}
          onSlotClick={handleSlotClick}
          onBlockClick={handleBlockClick}
        />
      )}

      {formState && (
        <BookingFormDialog
          date={date}
          rooms={rooms}
          initialRoomId={formState.roomId}
          initialStartTime={formState.startTime}
          isSubmitting={isSubmitting}
          errorMessage={formError}
          onSubmit={handleSubmitBooking}
          onClose={() => setFormState(null)}
        />
      )}

      {selectedBooking && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
          <div className="glass-panel w-full max-w-sm space-y-3 rounded-xl p-6">
            <h3 className="text-lg font-semibold text-text-primary">{selectedBooking.title}</h3>
            <p className="text-sm text-text-secondary">預約人：{selectedBooking.booked_by_name}</p>
            <p className="text-sm text-text-secondary">場地：{selectedBooking.room_name}</p>

            {actionError && <p className="text-sm text-status-danger">{actionError}</p>}

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSelectedBooking(null)}
                className="rounded-lg border border-border-subtle px-3 py-2 text-sm text-text-secondary"
              >
                關閉
              </button>
              {isMine && (
                <button
                  type="button"
                  onClick={() => handleCancel(selectedBooking)}
                  className="rounded-lg bg-status-danger px-3 py-2 text-sm font-medium text-surface-950"
                >
                  取消預約
                </button>
              )}
              {isAdmin && (
                <button
                  type="button"
                  onClick={() => handleForceRelease(selectedBooking)}
                  className="rounded-lg border border-status-danger px-3 py-2 text-sm text-status-danger"
                >
                  強制釋放
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
