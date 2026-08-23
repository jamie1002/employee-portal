import { AppError } from '../utils/AppError.js';
import { hashPassword } from '../utils/password.js';
import * as userRepository from '../repositories/user.repository.js';
import * as departmentRepository from '../repositories/department.repository.js';
import { sendMail, buildAccountCreatedMail } from './mailer.service.js';

const EMAIL_CONFLICT_MESSAGE = '此電子郵件已被使用';

async function assertDepartmentExists(departmentId) {
  if (departmentId === undefined || departmentId === null) return;
  const department = await departmentRepository.findById(departmentId);
  if (!department) {
    throw new AppError(400, '指定的部門不存在', 'DEPARTMENT_NOT_FOUND');
  }
}

/**
 * manager 一律限縮為自身部門，忽略請求帶來的任何部門參數（見 design 決策 3）；
 * admin 可選擇以 department_id 篩選，未指定時回傳全公司。
 */
export async function listUsers(actor, { department_id } = {}) {
  if (actor.role === 'manager') {
    if (actor.department_id === null || actor.department_id === undefined) {
      return [];
    }
    return userRepository.findAll({ departmentId: actor.department_id });
  }
  return userRepository.findAll({ departmentId: department_id ?? undefined });
}

/**
 * 先寫入資料庫並提交，再發信；發信採不等待的方式送出，
 * 呼叫端絕不因發信結果（成功、失敗、耗時）而改變此函式的行為（見 design 決策 1）。
 */
export async function createUser({ name, email, role, department_id, password }) {
  await assertDepartmentExists(department_id);

  const passwordHash = await hashPassword(password);
  let user;
  try {
    user = await userRepository.create({
      name,
      email,
      passwordHash,
      role,
      departmentId: department_id ?? null,
    });
  } catch (err) {
    if (err.code === '23505') {
      throw new AppError(409, EMAIL_CONFLICT_MESSAGE, 'EMAIL_ALREADY_EXISTS');
    }
    throw err;
  }

  sendMail(buildAccountCreatedMail({ name: user.name, email: user.email })).catch(() => {});

  return user;
}

/**
 * 若目標使用者目前是 admin、且變更後不再是 admin，須先確認系統還有其他 admin，
 * 否則會出現「零管理者」的死局——連 admin-only 的重置展示資料或改回角色都做不到
 * （見 SPEC.md §3 RBAC 矩陣，管理者相關功能一律限定 admin 才能操作）。
 */
async function assertNotLastAdmin(userId, newRole) {
  if (newRole === 'admin') return;

  const existing = await userRepository.findPublicById(userId);
  if (existing?.role !== 'admin') return;

  const adminCount = await userRepository.countByRole('admin');
  if (adminCount <= 1) {
    throw new AppError(400, '系統至少須保留一位系統管理者，無法變更最後一位管理者的角色', 'LAST_ADMIN_PROTECTED');
  }
}

export async function updateUser(id, { name, email, role, department_id }) {
  await assertDepartmentExists(department_id);
  await assertNotLastAdmin(id, role);

  let updated;
  try {
    updated = await userRepository.update(id, {
      name,
      email,
      role,
      departmentId: department_id ?? null,
    });
  } catch (err) {
    if (err.code === '23505') {
      throw new AppError(409, EMAIL_CONFLICT_MESSAGE, 'EMAIL_ALREADY_EXISTS');
    }
    throw err;
  }

  if (!updated) {
    throw new AppError(404, '找不到該使用者', 'NOT_FOUND');
  }
  return updated;
}

export async function deleteUser(id, actorId) {
  if (id === actorId) {
    throw new AppError(400, '不得刪除自己的帳號', 'CANNOT_DELETE_SELF');
  }

  const deleted = await userRepository.deleteById(id);
  if (!deleted) {
    throw new AppError(404, '找不到該使用者', 'NOT_FOUND');
  }
}
