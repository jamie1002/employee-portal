import { apiClient } from './client.js';

export async function resetDemoData() {
  const res = await apiClient.post('/demo/reset');
  return res.data;
}
