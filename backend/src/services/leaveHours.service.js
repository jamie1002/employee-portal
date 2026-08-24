import { toTaipei, zonedTimeToUtc } from '../utils/datetime.js';

function timeStringToSeconds(timeString) {
  const [hour, minute, second = '0'] = timeString.split(':');
  return Number(hour) * 3600 + Number(minute) * 60 + Number(second);
}

function secondsToHm(seconds) {
  return { hour: Math.floor(seconds / 3600), minute: Math.floor((seconds % 3600) / 60) };
}

function pad(n) {
  return String(n).padStart(2, '0');
}

/**
 * 純函式（不讀資料庫、不讀全域時間，設定與時區皆由參數傳入，見 design 決策 4）。
 * 將請假區間依台北時區逐日切分，跳過週六日與 holidayDates 內的國定假日，
 * 每個工作日僅計入與表定工時的交集，負值（該日與表定工時無交集）取 0，
 * 最後加總並四捨五入至小數點後兩位。
 *
 * holidayDates：'YYYY-MM-DD' 字串的 Set，由呼叫端（service 層）一次查完 holidays 表傳入，
 * 保持本函式不讀資料庫的純函式特性。
 */
export function calculateLeaveHours(startTime, endTime, settings, timezone, holidayDates = new Set()) {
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
    const dateStr = `${year}-${pad(month)}-${pad(day)}`;

    if (dayOfWeek !== 0 && dayOfWeek !== 6 && !holidayDates.has(dateStr)) {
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
