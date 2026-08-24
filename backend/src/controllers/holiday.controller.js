import { AppError } from '../utils/AppError.js';
import { createHolidaySchema } from '../validators/holiday.schema.js';
import * as holidayService from '../services/holiday.service.js';

function firstIssueMessage(zodError) {
  return zodError.issues[0]?.message ?? '請求格式不正確';
}

export async function list(req, res, next) {
  try {
    const holidays = await holidayService.listHolidays();
    res.status(200).json({ holidays });
  } catch (err) {
    next(err);
  }
}

export async function create(req, res, next) {
  try {
    const parsed = createHolidaySchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }
    const holiday = await holidayService.createHoliday(parsed.data);
    res.status(201).json({ holiday });
  } catch (err) {
    next(err);
  }
}

export async function remove(req, res, next) {
  try {
    await holidayService.deleteHoliday(req.params.date);
    res.status(204).send();
  } catch (err) {
    next(err);
  }
}
