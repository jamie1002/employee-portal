import { apiClient } from './client.js';

export async function getRooms() {
  const res = await apiClient.get('/rooms');
  return res.data;
}

export async function getRoomBookings(params) {
  const res = await apiClient.get('/room-bookings', { params });
  return res.data;
}

export async function createRoomBooking(payload) {
  const res = await apiClient.post('/room-bookings', payload);
  return res.data;
}

export async function cancelRoomBooking(id) {
  const res = await apiClient.patch(`/room-bookings/${id}/cancel`);
  return res.data;
}

export async function forceReleaseRoomBooking(id) {
  const res = await apiClient.delete(`/room-bookings/${id}`);
  return res.data;
}
