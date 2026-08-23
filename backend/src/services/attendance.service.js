import { AppError } from '../utils/AppError.js';
import { getBusinessDate, toTaipei } from '../utils/datetime.js';
import { env } from '../config/env.js';
import * as attendanceRepository from '../repositories/attendance.repository.js';
import * as settingsRepository from '../repositories/settings.repository.js';

function timeStringToSeconds(timeString) {
  const [hour, minute, second = '0'] = timeString.split(':');
  return Number(hour) * 3600 + Number(minute) * 60 + Number(second);
}

/**
 * 純函式（不讀資料庫、不讀全域時間），供 requests-workflow 的補打卡核准直接複用。
 * 判定邊界為 <=（見 design 決策 2）：punchInTime 等於截止時刻仍視為 normal。
 */
export function judgeStatus(punchInTime, settings, timezone) {
  const { hour, minute, second } = toTaipei(punchInTime, timezone);
  const punchInSeconds = hour * 3600 + minute * 60 + second;
  const deadlineSeconds =
    timeStringToSeconds(settings.work_start_time) + settings.grace_period_minutes * 60;
  return punchInSeconds <= deadlineSeconds ? 'normal' : 'late';
}

/**
 * 純函式：四捨五入至小數點後兩位；任一時間為空回傳 null。
 */
export function calculateWorkHours(punchInTime, punchOutTime) {
  if (!punchInTime || !punchOutTime) return null;
  const diffMs = new Date(punchOutTime).getTime() - new Date(punchInTime).getTime();
  return Math.round((diffMs / 3_600_000) * 100) / 100;
}

export async function punchIn(userId) {
  const punchDate = getBusinessDate();
  const existing = await attendanceRepository.findByUserAndDate(userId, punchDate);
  if (existing?.punch_in_time) {
    throw new AppError(409, '今日已完成上班打卡', 'ALREADY_PUNCHED_IN');
  }

  const settings = await settingsRepository.getSettings();
  const punchInTime = new Date();
  const status = judgeStatus(punchInTime, settings, env.APP_TIMEZONE);

  return attendanceRepository.upsertAttendance({
    userId,
    punchDate,
    punchInTime,
    punchOutTime: existing?.punch_out_time ?? null,
    status,
  });
}

export async function punchOut(userId) {
  const punchDate = getBusinessDate();
  const existing = await attendanceRepository.findByUserAndDate(userId, punchDate);
  if (!existing || !existing.punch_in_time) {
    throw new AppError(400, '尚未完成上班打卡，無法進行下班打卡', 'NOT_PUNCHED_IN');
  }
  if (existing.punch_out_time) {
    throw new AppError(409, '今日已完成下班打卡', 'ALREADY_PUNCHED_OUT');
  }

  return attendanceRepository.upsertAttendance({
    userId,
    punchDate,
    punchInTime: existing.punch_in_time,
    punchOutTime: new Date(),
    status: existing.status,
  });
}

export async function getToday(userId) {
  const punchDate = getBusinessDate();
  const record = await attendanceRepository.findByUserAndDate(userId, punchDate);

  if (!record) {
    return {
      punch_date: punchDate,
      punch_in_time: null,
      punch_out_time: null,
      status: null,
      work_hours: null,
      has_punched_in: false,
      has_punched_out: false,
    };
  }

  return {
    ...record,
    has_punched_in: Boolean(record.punch_in_time),
    has_punched_out: Boolean(record.punch_out_time),
  };
}

export async function getMyRecords(userId, { startDate, endDate, page = 1, pageSize = 20 } = {}) {
  const [records, total] = await Promise.all([
    attendanceRepository.findByUser(userId, { startDate, endDate, page, pageSize }),
    attendanceRepository.countByUser(userId, { startDate, endDate }),
  ]);
  return { records, total, page, page_size: pageSize };
}

export async function getAll({ userId, departmentId } = {}) {
  return attendanceRepository.findAll({ userId, departmentId });
}
