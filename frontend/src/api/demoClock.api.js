import { apiClient } from './client.js';

export async function getDemoClock() {
  const res = await apiClient.get('/demo/clock');
  return res.data;
}

export async function setDemoClock(virtualNow) {
  const res = await apiClient.put('/demo/clock', { virtual_now: virtualNow });
  return res.data;
}
