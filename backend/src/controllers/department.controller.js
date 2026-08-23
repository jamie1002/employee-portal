import { AppError } from '../utils/AppError.js';
import { createDepartmentSchema, updateDepartmentSchema } from '../validators/user.schema.js';
import * as departmentService from '../services/department.service.js';

function firstIssueMessage(zodError) {
  return zodError.issues[0]?.message ?? '請求格式不正確';
}

function parseId(req) {
  const id = Number(req.params.id);
  if (!Number.isInteger(id)) {
    throw new AppError(404, '找不到該部門', 'NOT_FOUND');
  }
  return id;
}

export async function list(req, res, next) {
  try {
    const departments = await departmentService.listDepartments();
    res.status(200).json({ departments });
  } catch (err) {
    next(err);
  }
}

export async function create(req, res, next) {
  try {
    const parsed = createDepartmentSchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const department = await departmentService.createDepartment(parsed.data);
    res.status(201).json({ department });
  } catch (err) {
    next(err);
  }
}

export async function update(req, res, next) {
  try {
    const id = parseId(req);
    const parsed = updateDepartmentSchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const department = await departmentService.updateDepartment(id, parsed.data);
    res.status(200).json({ department });
  } catch (err) {
    next(err);
  }
}

export async function remove(req, res, next) {
  try {
    const id = parseId(req);
    await departmentService.deleteDepartment(id);
    res.status(200).json({ message: '部門已刪除' });
  } catch (err) {
    next(err);
  }
}
