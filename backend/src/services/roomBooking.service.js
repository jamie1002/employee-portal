import { AppError } from '../utils/AppError.js';
import { formatTime } from '../utils/datetime.js';
import * as roomRepository from '../repositories/room.repository.js';
import * as roomBookingRepository from '../repositories/roomBooking.repository.js';

function describeConflict(conflict) {
  const start = formatTime(new Date(conflict.start_time)).slice(0, 5);
  const end = formatTime(new Date(conflict.end_time)).slice(0, 5);
  return `${start}–${end}（${conflict.booked_by_name}）`;
}

function conflictMessage(conflicts) {
  return `此時段與既有預約衝突：${conflicts.map(describeConflict).join('、')}`;
}

/**
 * 雙層防護的第一層（design 決策 1）：先以 SELECT 預檢給出含衝突時段與預約人姓名的
 * 友善訊息，再交由 INSERT 觸發資料庫排除約束把關正確性——就算兩個並行請求都通過了
 * 這裡的預檢，其中一個仍會在 INSERT 時撞上 no_double_booking，由 errorHandler 轉譯為
 * 409（見 db/migrations 的排除約束、errorHandler 的 23P01 對照表），不會外洩為 500。
 * 預約人一律取自 userId（controller 傳入的 req.user.id），故意不理會請求主體的 user_id。
 */
export async function createBooking(userId, input) {
  const room = await roomRepository.findById(input.room_id);
  if (!room) {
    throw new AppError(404, '找不到指定的場地', 'NOT_FOUND');
  }

  const conflicts = await roomBookingRepository.findConflicts(input.room_id, input.start_time, input.end_time);
  if (conflicts.length > 0) {
    throw new AppError(409, conflictMessage(conflicts), 'BOOKING_CONFLICT');
  }

  return roomBookingRepository.create({
    roomId: input.room_id,
    userId,
    title: input.title,
    startTime: input.start_time,
    endTime: input.end_time,
  });
}

export async function listBookings({ date, room_id, status }) {
  return roomBookingRepository.findByDate({
    date,
    roomId: room_id,
    status: status ?? 'confirmed',
  });
}

export async function cancelBooking(id, actor) {
  const booking = await roomBookingRepository.findById(id);
  if (!booking) {
    throw new AppError(404, '找不到該預約', 'NOT_FOUND');
  }
  if (booking.user_id !== actor.id && actor.role !== 'admin') {
    throw new AppError(403, '僅能取消自己的預約', 'FORBIDDEN');
  }
  if (booking.status === 'cancelled') {
    throw new AppError(409, '該預約已被取消', 'ALREADY_CANCELLED');
  }

  return roomBookingRepository.cancelById(id);
}

// 強制釋放僅供 admin 呼叫（由路由層 authorize('admin') 把關），語意為「此預約不該存在」，
// 故實際刪除該列而非軟刪除（見 design 決策 4）。
export async function forceRelease(id) {
  const booking = await roomBookingRepository.findById(id);
  if (!booking) {
    throw new AppError(404, '找不到該預約', 'NOT_FOUND');
  }

  await roomBookingRepository.deleteById(id);
}
