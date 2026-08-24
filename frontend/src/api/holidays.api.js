import { apiClient } from './client.js';

export async function getHolidays() {
  const res = await apiClient.get('/holidays');
  return res.data;
}

export async function createHoliday(payload) {
  const res = await apiClient.post('/holidays', payload);
  return res.data;
}

export async function deleteHoliday(date) {
  const res = await apiClient.delete(`/holidays/${date}`);
  return res.data;
}
