import { AppError } from '../utils/AppError.js';
import { createRoomBookingSchema, roomBookingQuerySchema } from '../validators/roomBooking.schema.js';
import * as roomBookingService from '../services/roomBooking.service.js';

function firstIssueMessage(zodError) {
  return zodError.issues[0]?.message ?? '請求格式不正確';
}

function parseId(req) {
  const id = Number(req.params.id);
  if (!Number.isInteger(id)) {
    throw new AppError(404, '找不到該預約', 'NOT_FOUND');
  }
  return id;
}

export async function create(req, res, next) {
  try {
    const parsed = createRoomBookingSchema.safeParse(req.body);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const booking = await roomBookingService.createBooking(req.user.id, parsed.data);
    res.status(201).json({ booking });
  } catch (err) {
    next(err);
  }
}

export async function list(req, res, next) {
  try {
    const parsed = roomBookingQuerySchema.safeParse(req.query);
    if (!parsed.success) {
      throw new AppError(400, firstIssueMessage(parsed.error), 'VALIDATION_ERROR');
    }

    const bookings = await roomBookingService.listBookings(parsed.data);
    res.status(200).json({ bookings });
  } catch (err) {
    next(err);
  }
}

export async function cancel(req, res, next) {
  try {
    const id = parseId(req);
    const booking = await roomBookingService.cancelBooking(id, req.user);
    res.status(200).json({ booking });
  } catch (err) {
    next(err);
  }
}

export async function remove(req, res, next) {
  try {
    const id = parseId(req);
    await roomBookingService.forceRelease(id);
    res.status(200).json({ message: '已強制釋放該時段' });
  } catch (err) {
    next(err);
  }
}
