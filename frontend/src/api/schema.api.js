import { apiClient } from './client.js';

export async function getSchemaOverview() {
  const res = await apiClient.get('/admin/schema');
  return res.data;
}
