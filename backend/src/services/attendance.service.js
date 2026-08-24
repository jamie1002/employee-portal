import { AppError } from '../utils/AppError.js';
import { getBusinessDate, toTaipei, zonedTimeToUtc } from '../utils/datetime.js';
import { env } from '../config/env.js';
import * as attendanceRepository from '../repositories/attendance.repository.js';
import * as settingsRepository from '../repositories/settings.repository.js';
import { isWorkday } from './workday.service.js';

const LUNCH_BREAK_MS = 60 * 60 * 1000;
const OVERTIME_REST_MS = 30 * 60 * 1000;

function timeStringToSeconds(timeString) {
  const [hour, minute, second = '0'] = timeString.split(':');
  return Number(hour) * 3600 + Number(minute) * 60 + Number(second);
}

/**
 * 純函式（不讀資料庫、不讀全域時間），供 requests-workflow 的補打卡核准直接複用。
 * 判定邊界為 <=（見 design 決策 2）：punchInTime 等於截止時刻仍視為 normal。
 * 僅適用於工作日；非工作日打卡一律走 'holiday_work'，不呼叫此函式。
 */
export function judgeStatus(punchInTime, settings, timezone) {
  const { hour, minute, second } = toTaipei(punchInTime, timezone);
  const punchInSeconds = hour * 3600 + minute * 60 + second;
  const deadlineSeconds =
    timeStringToSeconds(settings.work_start_time) + settings.grace_period_minutes * 60;
  return punchInSeconds <= deadlineSeconds ? 'normal' : 'late';
}

function lunchWindow(punchDate, timezone) {
  const [year, month, day] = punchDate.split('-').map(Number);
  return {
    lunchStart: zonedTimeToUtc(year, month, day, 12, 0, timezone),
    lunchEnd: zonedTimeToUtc(year, month, day, 13, 0, timezone),
  };
}

/**
 * 當日應工作時數（毫秒）＝ 表定工時 - 1 小時午休，跟著 system_settings 連動，不寫死 8 小時。
 */
function dailyTargetMs(settings) {
  const totalSec = timeStringToSeconds(settings.work_end_time) - timeStringToSeconds(settings.work_start_time);
  return Math.max(totalSec * 1000 - LUNCH_BREAK_MS, 0);
}

/**
 * 純函式：一個工作日等於幾小時（同一套「表定工時 - 1 小時午休」規則），
 * 供 leaveQuota.service.js 把「天」換算成「小時」時使用，跟工時計算共用同一個基準，
 * 避免兩處各自寫一份、系統設定調整時只有一邊跟著變。
 */
export function dailyWorkHours(settings) {
  return dailyTargetMs(settings) / 3_600_000;
}

/**
 * 純函式：從實際上班時間開始累積「當日應工作時數」（自動跳過 12:00–13:00 午休），
 * 回傳累積滿的那個時間點——即彈性工時下「今天的正常工時結束時間」。
 * 例：09:10 上班、表定 09:00–18:00 → 09:10~12:00(2h50m) + 13:00~18:10(5h10m) = 18:10。
 */
export function computeNormalWorkEnd(punchInTime, punchDate, settings, timezone) {
  const targetMs = dailyTargetMs(settings);
  const { lunchStart, lunchEnd } = lunchWindow(punchDate, timezone);
  const start = new Date(punchInTime);

  if (start >= lunchEnd) {
    return new Date(start.getTime() + targetMs);
  }
  if (start >= lunchStart) {
    return new Date(lunchEnd.getTime() + targetMs);
  }
  const beforeLunchMs = lunchStart.getTime() - start.getTime();
  if (beforeLunchMs >= targetMs) {
    return new Date(start.getTime() + targetMs);
  }
  return new Date(lunchEnd.getTime() + (targetMs - beforeLunchMs));
}

/**
 * 純函式：加班需與正常工時間隔至少 30 分鐘（政府規定的加班前休息），
 * 時數要被認列須從此時間點才開始起算。非工作日沒有「正常工時」可言，
 * 整段在班時間都待認列，故直接以上班時間本身作為起點（不需要 30 分鐘間隔）。
 */
export function computeOvertimeEligibleStart(punchInTime, punchDate, settings, timezone, workday = true) {
  if (!workday) return new Date(punchInTime);
  const normalEnd = computeNormalWorkEnd(punchInTime, punchDate, settings, timezone);
  return new Date(normalEnd.getTime() + OVERTIME_REST_MS);
}

function effectiveWorkMs(fromTime, toTime, punchDate, timezone) {
  const from = new Date(fromTime);
  const to = new Date(toTime);
  if (to <= from) return 0;
  const { lunchStart, lunchEnd } = lunchWindow(punchDate, timezone);
  let ms = to.getTime() - from.getTime();
  const overlapStart = Math.max(from.getTime(), lunchStart.getTime());
  const overlapEnd = Math.min(to.getTime(), lunchEnd.getTime());
  if (overlapEnd > overlapStart) ms -= overlapEnd - overlapStart;
  return ms;
}

/**
 * 純函式：算出當日 attendances.work_hours——只反映「正常工時」部分，扣除午休。
 * 工作日時，超過「正常工時結束時間」（見 computeNormalWorkEnd）的部分不計入，
 * 需另外送加班申請經審核才算數，避免打卡自動認列加班。
 * 非工作日（isWorkday=false）沒有正常工時上限，整段扣午休後的有效時間都計入，
 * 全部視為待認列的加班時間（見 workday 判斷，通常搭配 status='holiday_work'）。
 */
export function calculateWorkHours(punchInTime, punchOutTime, punchDate, settings, timezone, { workday = true } = {}) {
  if (!punchInTime || !punchOutTime) return null;

  let cappedOutTime = new Date(punchOutTime);
  if (workday) {
    const normalEnd = computeNormalWorkEnd(punchInTime, punchDate, settings, timezone);
    if (cappedOutTime > normalEnd) cappedOutTime = normalEnd;
  }

  const ms = effectiveWorkMs(punchInTime, cappedOutTime, punchDate, timezone);
  return Math.round((ms / 3_600_000) * 100) / 100;
}

// getToday／punchIn／punchOut 三者回應的出勤物件形狀必須一致（皆含 has_punched_in／
// has_punched_out），前端 PunchPanel 直接拿任一個 API 的回應更新畫面狀態來決定按鈕
// 是否可按；若打卡動作的回應少了這兩個欄位，畫面會誤判成「還沒打卡」而讓按鈕維持
// 可點擊，使用者能連續點兩次上班打卡（第二次才被後端擋下回 409）。
function withPunchFlags(record) {
  return {
    ...record,
    has_punched_in: Boolean(record.punch_in_time),
    has_punched_out: Boolean(record.punch_out_time),
  };
}

export async function punchIn(userId) {
  const punchDate = getBusinessDate();
  const existing = await attendanceRepository.findByUserAndDate(userId, punchDate);
  if (existing?.punch_in_time) {
    throw new AppError(409, '今日已完成上班打卡', 'ALREADY_PUNCHED_IN');
  }

  const settings = await settingsRepository.getSettings();
  const punchInTime = new Date();
  const workday = await isWorkday(punchDate);
  const status = workday ? judgeStatus(punchInTime, settings, env.APP_TIMEZONE) : 'holiday_work';
  const punchOutTime = existing?.punch_out_time ?? null;
  const workHours = calculateWorkHours(punchInTime, punchOutTime, punchDate, settings, env.APP_TIMEZONE, {
    workday,
  });

  const record = await attendanceRepository.upsertAttendance({
    userId,
    punchDate,
    punchInTime,
    punchOutTime,
    status,
    workHours,
  });
  return { ...withPunchFlags(record), is_workday: workday };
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

  const settings = await settingsRepository.getSettings();
  const punchOutTime = new Date();
  const workday = await isWorkday(punchDate);
  const workHours = calculateWorkHours(
    existing.punch_in_time,
    punchOutTime,
    punchDate,
    settings,
    env.APP_TIMEZONE,
    { workday }
  );
  const overtimeEligibleStart = computeOvertimeEligibleStart(
    existing.punch_in_time,
    punchDate,
    settings,
    env.APP_TIMEZONE,
    workday
  );

  const record = await attendanceRepository.upsertAttendance({
    userId,
    punchDate,
    punchInTime: existing.punch_in_time,
    punchOutTime,
    status: existing.status,
    workHours,
  });
  return {
    ...withPunchFlags(record),
    is_workday: workday,
    overtime_eligible_start: overtimeEligibleStart.toISOString(),
  };
}

export async function getToday(userId) {
  const punchDate = getBusinessDate();
  const record = await attendanceRepository.findByUserAndDate(userId, punchDate);
  const workday = await isWorkday(punchDate);

  if (!record) {
    return {
      punch_date: punchDate,
      punch_in_time: null,
      punch_out_time: null,
      status: null,
      work_hours: null,
      has_punched_in: false,
      has_punched_out: false,
      is_workday: workday,
    };
  }

  return { ...withPunchFlags(record), is_workday: workday };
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
