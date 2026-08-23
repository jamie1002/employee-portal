import * as requestRepository from '../repositories/request.repository.js';
import { calculateOvertimeHours } from './leaveHours.service.js';

const TABLE = 'overtime_requests';

export async function create(userId, input) {
  const hours = calculateOvertimeHours(input.start_time, input.end_time);

  return requestRepository.create(TABLE, {
    user_id: userId,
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
