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

export async function updateUser(id, { name, email, role, department_id }) {
  await assertDepartmentExists(department_id);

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
