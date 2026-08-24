import { apiClient } from './client.js';

export async function getExportPreview(kind, filters, columns) {
  const res = await apiClient.post(`/exports/${kind}`, { filters, columns });
  return res.data;
}

export async function downloadExportXlsx(kind, filters, columns) {
  const res = await apiClient.post(
    `/exports/${kind}`,
    { filters, columns },
    { params: { format: 'xlsx' }, responseType: 'blob' }
  );
  return res.data;
}
