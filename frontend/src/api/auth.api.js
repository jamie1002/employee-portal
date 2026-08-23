import { apiClient } from './client.js';

export async function login(email, password) {
  const res = await apiClient.post('/auth/login', { email, password });
  return res.data;
}

export async function getMe() {
  const res = await apiClient.get('/auth/me');
  return res.data;
}

export async function changePassword(oldPassword, newPassword) {
  const res = await apiClient.post('/auth/change-password', { oldPassword, newPassword });
  return res.data;
}
