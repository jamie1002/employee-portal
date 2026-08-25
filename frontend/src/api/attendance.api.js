import { apiClient } from './client.js';

export async function getToday() {
  const res = await apiClient.get('/attendance/today');
  return res.data;
}

export async function punchIn() {
  const res = await apiClient.post('/attendance/punch-in');
  return res.data;
}

export async function punchOut() {
  const res = await apiClient.post('/attendance/punch-out');
  return res.data;
}

export async function markTodayNote() {
  const res = await apiClient.post('/attendance/today/note');
  return res.data;
}

export async function getMyRecords(params) {
  const res = await apiClient.get('/attendance/me', { params });
  return res.data;
}

export async function getCompanyRecords(params) {
  const res = await apiClient.get('/attendance', { params });
  return res.data;
}
