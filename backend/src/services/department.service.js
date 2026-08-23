import { AppError } from '../utils/AppError.js';
import * as departmentRepository from '../repositories/department.repository.js';
import { findById as findUserById } from '../repositories/user.repository.js';

export async function listDepartments() {
  return departmentRepository.findAll();
}

/**
 * 部門主管必須具備 manager 或 admin 角色，否則拋 400（見 spec：部門管理）。
 */
async function assertValidManager(managerId) {
  if (managerId === undefined || managerId === null) return;

  const candidate = await findUserById(managerId);
  if (!candidate || !['manager', 'admin'].includes(candidate.role)) {
    throw new AppError(400, '部門主管必須具備 manager 或 admin 角色', 'INVALID_MANAGER_ROLE');
  }
}

export async function createDepartment({ name, manager_id }) {
  await assertValidManager(manager_id);
  return departmentRepository.create({ name, managerId: manager_id ?? null });
}

export async function updateDepartment(id, { name, manager_id }) {
  await assertValidManager(manager_id);
  const updated = await departmentRepository.update(id, { name, managerId: manager_id ?? null });
  if (!updated) {
    throw new AppError(404, '找不到該部門', 'NOT_FOUND');
  }
  return updated;
}

// 成員的 department_id 由外鍵 ON DELETE SET NULL 自動處理，成員本身保留（見 spec）。
export async function deleteDepartment(id) {
  const deleted = await departmentRepository.deleteById(id);
  if (!deleted) {
    throw new AppError(404, '找不到該部門', 'NOT_FOUND');
  }
}
