import { AppError } from '../utils/AppError.js';
import { createUserSchema, updateUserSchema, userQuerySchema } from '../validators/user.schema.js';
import * as userService from '../services/user.service.js';

function firstIssueMessage(zodError) {
  return zodError.issues[0]?.message ?? '請求格式不正確';
}

function parseId(req) {
  const id = Number(req.params.id);
  if (!Number.isInteger(id)) {
    throw new AppError(404, '找不到該使用者', 'NOT_FOUND');
  }
  return id;
}

export async function list(req, res, next) {
  try {
    const parsed = userQuerySchema.safeParse(req.query);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const users = await userService.listUsers(req.user, parsed.data);
    res.status(200).json({ users });
  } catch (err) {
    next(err);
  }
}

export async function create(req, res, next) {
  try {
    const parsed = createUserSchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const user = await userService.createUser(parsed.data);
    res.status(201).json({ user });
  } catch (err) {
    next(err);
  }
}

export async function update(req, res, next) {
  try {
    const id = parseId(req);
    const parsed = updateUserSchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const user = await userService.updateUser(id, parsed.data);
    res.status(200).json({ user });
  } catch (err) {
    next(err);
  }
}

export async function remove(req, res, next) {
  try {
    const id = parseId(req);
    await userService.deleteUser(id, req.user.id);
    res.status(200).json({ message: '帳號已刪除' });
  } catch (err) {
    next(err);
  }
}
