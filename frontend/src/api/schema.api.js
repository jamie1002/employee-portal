import { apiClient } from './client.js';

export async function getSchemaOverview() {
  const res = await apiClient.get('/admin/schema');
  return res.data;
}

export async function getTablePreview(table) {
  const res = await apiClient.get(`/admin/schema/${table}/rows`);
  return res.data;
}
