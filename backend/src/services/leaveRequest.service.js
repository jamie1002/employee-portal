import { AppError } from '../utils/AppError.js';
import { env } from '../config/env.js';
import * as requestRepository from '../repositories/request.repository.js';
import * as settingsRepository from '../repositories/settings.repository.js';
import { calculateLeaveHours } from './leaveHours.service.js';

const TABLE = 'leave_requests';

export async function create(userId, input) {
  const settings = await settingsRepository.getSettings();
  const hours = calculateLeaveHours(input.start_time, input.end_time, settings, env.APP_TIMEZONE);

  if (hours <= 0) {
    throw new AppError(400, '所選區間不含任何工作日，無法計算請假時數', 'VALIDATION_ERROR');
  }

  return requestRepository.create(TABLE, {
    user_id: userId,
    leave_type: input.leave_type,
    start_time: input.start_time,
    end_time: input.end_time,
    hours,
    reason: input.reason,
  });
}

export async function getMyRequests(userId, { status } = {}) {
  return requestRepository.findByUser(TABLE, userId, { status });
}

export async function getPending(reviewer) {
  return requestRepository.findPending(TABLE, reviewer);
}
