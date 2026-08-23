import { env } from '../config/env.js';
import * as requestRepository from '../repositories/request.repository.js';
import * as attendanceRepository from '../repositories/attendance.repository.js';
import * as settingsRepository from '../repositories/settings.repository.js';
import { judgeStatus, calculateWorkHours } from './attendance.service.js';

const TABLE = 'punch_requests';

// 申請人恆取自 req.user.id（由 controller 傳入），故意不理會請求主體中的 user_id。
export async function create(userId, input) {
  return requestRepository.create(TABLE, {
    user_id: userId,
    target_date: input.target_date,
    type: input.type,
    requested_in_time: input.requested_in_time ?? null,
    requested_out_time: input.requested_out_time ?? null,
    reason: input.reason,
  });
}

export async function getMyRequests(userId, { status } = {}) {
  return requestRepository.findByUser(TABLE, userId, { status });
}

export async function getPending(reviewer) {
  return requestRepository.findPending(TABLE, reviewer);
}

/**
 * 核准後的出勤覆蓋（design 決策 1–3）：以同一個交易 client 讀取既有出勤紀錄，
 * 在應用層合併出「若核准生效後」的上下班時間，用合併後的時間重算 status 與
 * work_hours（必須先合併才能算出正確結果，見 design 決策 1 的「重算順序」）。
 *
 * 送進 upsertAttendance() 的 punchInTime/punchOutTime 仍是申請單「原始、未合併」的值
 * （未指定的一側維持 null），交由 SQL 層的 COALESCE 在寫入當下與資料庫現況合併——
 * 這一層是真正防止「僅補一側卻把另一側清空」的防線，不能用應用層合併後的值取代，
 * 否則交易期間若有其他寫入competing，仍可能覆蓋掉不該動的欄位。
 * status 與 work_hours 則無條件採用重算結果（design 決策 1 的不對稱要求）。
 */
export async function onApprove(client, request) {
  const existing = await attendanceRepository.findByUserAndDate(request.user_id, request.target_date, {
    client,
  });
  const settings = await settingsRepository.getSettings({ client });

  const mergedInTime = request.requested_in_time ?? existing?.punch_in_time ?? null;
  const mergedOutTime = request.requested_out_time ?? existing?.punch_out_time ?? null;

  const status = mergedInTime
    ? judgeStatus(mergedInTime, settings, env.APP_TIMEZONE)
    : existing?.status ?? 'normal';
  const workHours = calculateWorkHours(mergedInTime, mergedOutTime);

  return attendanceRepository.upsertAttendance(
    {
      userId: request.user_id,
      punchDate: request.target_date,
      punchInTime: request.requested_in_time ?? null,
      punchOutTime: request.requested_out_time ?? null,
      status,
      workHours,
      merge: true,
    },
    { client }
  );
}
