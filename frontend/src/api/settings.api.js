import { apiClient } from './client.js';

export async function getSettings() {
  const res = await apiClient.get('/settings');
  return res.data;
}

export async function updateSettings(payload) {
  const res = await apiClient.put('/settings', payload);
  return res.data;
}
