import { toTaipei } from '../utils/datetime.js';

function timeStringToSeconds(timeString) {
  const [hour, minute, second = '0'] = timeString.split(':');
  return Number(hour) * 3600 + Number(minute) * 60 + Number(second);
}

function secondsToHm(seconds) {
  return { hour: Math.floor(seconds / 3600), minute: Math.floor((seconds % 3600) / 60) };
}

/**
 * 將指定時區下的「年月日時分」轉為對應的 UTC 時間點：先猜一個 UTC 時間，
 * 用目標時區格式化回去算出偏移量，再反推真正的 UTC 時間。
 * 對 Asia/Taipei 這種全年固定 UTC+8（無日光節約）的時區而言即為精確解。
 */
function zonedTimeToUtc(year, month, day, hour, minute, timezone) {
  const utcGuess = new Date(Date.UTC(year, month - 1, day, hour, minute, 0));
  const zoned = toTaipei(utcGuess, timezone);
  const zonedAsUtc = Date.UTC(zoned.year, zoned.month - 1, zoned.day, zoned.hour, zoned.minute, zoned.second);
  const offsetMs = zonedAsUtc - utcGuess.getTime();
  return new Date(utcGuess.getTime() - offsetMs);
}

/**
 * 純函式（不讀資料庫、不讀全域時間，設定與時區皆由參數傳入，見 design 決策 4）。
 * 將請假區間依台北時區逐日切分，跳過週六日，每個工作日僅計入與表定工時的交集，
 * 負值（該日與表定工時無交集）取 0，最後加總並四捨五入至小數點後兩位。
 */
export function calculateLeaveHours(startTime, endTime, settings, timezone) {
  const start = new Date(startTime);
  const end = new Date(endTime);
  const startParts = toTaipei(start, timezone);
  const endParts = toTaipei(end, timezone);

  const workStart = secondsToHm(timeStringToSeconds(settings.work_start_time));
  const workEnd = secondsToHm(timeStringToSeconds(settings.work_end_time));

  let totalMs = 0;
  const cursor = new Date(Date.UTC(startParts.year, startParts.month - 1, startParts.day));
  const lastDay = new Date(Date.UTC(endParts.year, endParts.month - 1, endParts.day));

  while (cursor.getTime() <= lastDay.getTime()) {
    const year = cursor.getUTCFullYear();
    const month = cursor.getUTCMonth() + 1;
    const day = cursor.getUTCDate();
    const dayOfWeek = cursor.getUTCDay();

    if (dayOfWeek !== 0 && dayOfWeek !== 6) {
      const dayWorkStart = zonedTimeToUtc(year, month, day, workStart.hour, workStart.minute, timezone);
      const dayWorkEnd = zonedTimeToUtc(year, month, day, workEnd.hour, workEnd.minute, timezone);

      const lo = start > dayWorkStart ? start : dayWorkStart;
      const hi = end < dayWorkEnd ? end : dayWorkEnd;

      const diffMs = hi.getTime() - lo.getTime();
      if (diffMs > 0) totalMs += diffMs;
    }

    cursor.setUTCDate(cursor.getUTCDate() + 1);
  }

  return Math.round((totalMs / 3_600_000) * 100) / 100;
}

/**
 * 純函式：加班時數即為區間長度，刻意不扣除週末（見 design 決策 5），
 * 與請假時數計算規則不共用，避免為了共用而把週末規則參數化。
 */
export function calculateOvertimeHours(startTime, endTime) {
  const diffMs = new Date(endTime).getTime() - new Date(startTime).getTime();
  return Math.round((diffMs / 3_600_000) * 100) / 100;
}
