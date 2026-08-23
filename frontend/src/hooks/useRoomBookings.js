import { useEffect, useRef, useState } from 'react';
import * as roomsApi from '../api/rooms.api.js';

export function useRoomBookings(date) {
  const [rooms, setRooms] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const isSubmittingRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    roomsApi.getRooms().then(({ rooms: data }) => {
      if (!cancelled) setRooms(data);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  async function refresh() {
    const { bookings: data } = await roomsApi.getRoomBookings({ date });
    setBookings(data);
  }

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    refresh().finally(() => {
      if (!cancelled) setIsLoading(false);
    });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [date]);

  // 成功與衝突失敗都重新載入該日資料：成功時確保新色塊具備 room_name／booked_by_name
  // 等 JOIN 欄位；衝突時讓時間軸反映最新佔用狀況（見 booking-timeline spec 的兩個情境）。
  // 不整頁重新整理，僅重抓資料。
  async function createBooking(payload) {
    if (isSubmittingRef.current) return;
    isSubmittingRef.current = true;
    setIsSubmitting(true);
    try {
      await roomsApi.createRoomBooking(payload);
      await refresh();
    } catch (err) {
      await refresh();
      throw err;
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  }

  async function cancelBooking(id) {
    await roomsApi.cancelRoomBooking(id);
    setBookings((prev) => prev.filter((booking) => booking.id !== id));
  }

  async function forceRelease(id) {
    await roomsApi.forceReleaseRoomBooking(id);
    setBookings((prev) => prev.filter((booking) => booking.id !== id));
  }

  return {
    rooms,
    bookings,
    isLoading,
    isSubmitting,
    createBooking,
    cancelBooking,
    forceRelease,
  };
}
