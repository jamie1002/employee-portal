import { apiClient } from './client.js';

export async function getAttendanceChanges(params) {
  const res = await apiClient.get('/attendance/changes', { params });
  return res.data;
}
