import { apiClient } from './client.js';

export async function createPunchRequest(payload) {
  const res = await apiClient.post('/punch-requests', payload);
  return res.data;
}
export async function getMyPunchRequests(params) {
  const res = await apiClient.get('/punch-requests/me', { params });
  return res.data;
}
export async function getPendingPunchRequests() {
  const res = await apiClient.get('/punch-requests/pending');
  return res.data;
}
export async function reviewPunchRequest(id, payload) {
  const res = await apiClient.patch(`/punch-requests/${id}/review`, payload);
  return res.data;
}

export async function createLeaveRequest(payload) {
  const res = await apiClient.post('/leave-requests', payload);
  return res.data;
}
export async function getMyLeaveRequests(params) {
  const res = await apiClient.get('/leave-requests/me', { params });
  return res.data;
}
export async function getPendingLeaveRequests() {
  const res = await apiClient.get('/leave-requests/pending');
  return res.data;
}
export async function reviewLeaveRequest(id, payload) {
  const res = await apiClient.patch(`/leave-requests/${id}/review`, payload);
  return res.data;
}

export async function createOvertimeRequest(payload) {
  const res = await apiClient.post('/overtime-requests', payload);
  return res.data;
}
export async function getMyOvertimeRequests(params) {
  const res = await apiClient.get('/overtime-requests/me', { params });
  return res.data;
}
export async function getPendingOvertimeRequests() {
  const res = await apiClient.get('/overtime-requests/pending');
  return res.data;
}
export async function reviewOvertimeRequest(id, payload) {
  const res = await apiClient.patch(`/overtime-requests/${id}/review`, payload);
  return res.data;
}
