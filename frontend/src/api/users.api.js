import { apiClient } from './client.js';

export async function getUsers(params) {
  const res = await apiClient.get('/users', { params });
  return res.data;
}

export async function createUser(payload) {
  const res = await apiClient.post('/users', payload);
  return res.data;
}

export async function updateUser(id, payload) {
  const res = await apiClient.put(`/users/${id}`, payload);
  return res.data;
}

export async function deleteUser(id) {
  const res = await apiClient.delete(`/users/${id}`);
  return res.data;
}

export async function getDepartments() {
  const res = await apiClient.get('/departments');
  return res.data;
}

export async function createDepartment(payload) {
  const res = await apiClient.post('/departments', payload);
  return res.data;
}

export async function updateDepartment(id, payload) {
  const res = await apiClient.put(`/departments/${id}`, payload);
  return res.data;
}

export async function deleteDepartment(id) {
  const res = await apiClient.delete(`/departments/${id}`);
  return res.data;
}
