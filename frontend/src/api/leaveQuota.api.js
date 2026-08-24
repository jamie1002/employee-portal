import { apiClient } from './client.js';

export async function getMyLeaveQuota() {
  const res = await apiClient.get('/leave-quota/me');
  return res.data;
}
