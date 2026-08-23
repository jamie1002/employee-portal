import { AppError } from '../utils/AppError.js';
import {
  myAttendanceQuerySchema,
  companyAttendanceQuerySchema,
} from '../validators/attendance.schema.js';
import * as attendanceService from '../services/attendance.service.js';

function firstIssueMessage(zodError) {
  return zodError.issues[0]?.message ?? '請求格式不正確';
}

// 打卡對象一律取自 token（req.user.id），故意不解析 req.body 中的任何 user_id（見 design 決策 3）。
export async function punchIn(req, res, next) {
  try {
    const attendance = await attendanceService.punchIn(req.user.id);
    res.status(201).json({ attendance });
  } catch (err) {
    next(err);
  }
}

export async function punchOut(req, res, next) {
  try {
    const attendance = await attendanceService.punchOut(req.user.id);
    res.status(200).json({ attendance });
  } catch (err) {
    next(err);
  }
}

export async function getToday(req, res, next) {
  try {
    const attendance = await attendanceService.getToday(req.user.id);
    res.status(200).json({ attendance });
  } catch (err) {
    next(err);
  }
}

// 查詢對象一律取自 token，故意不解析 req.query 中的任何 user_id（見 design 決策 3）。
export async function getMyRecords(req, res, next) {
  try {
    const parsed = myAttendanceQuerySchema.safeParse(req.query);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const { start_date, end_date, page, page_size } = parsed.data;
    const result = await attendanceService.getMyRecords(req.user.id, {
      startDate: start_date,
      endDate: end_date,
      page,
      pageSize: page_size,
    });

    res.status(200).json({
      records: result.records,
      total: result.total,
      page: result.page,
      page_size: result.page_size,
    });
  } catch (err) {
    next(err);
  }
}

export async function getAll(req, res, next) {
  try {
    const parsed = companyAttendanceQuerySchema.safeParse(req.query);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const records = await attendanceService.getAll({
      userId: parsed.data.user_id,
      departmentId: parsed.data.department_id,
    });
    res.status(200).json({ records });
  } catch (err) {
    next(err);
  }
}
