import { query } from '../config/db.js';
import { zonedTimeToUtc } from '../utils/datetime.js';
import { env } from '../config/env.js';
import { dailyWorkHours } from './attendance.service.js';
import * as settingsRepository from '../repositories/settings.repository.js';

// 事假／病假／公假採曆年制（每年 1/1 歸零），僅特別休假採到職週年制
// （法規原文以到職日為基準，見 SPEC.md 附錄的假別配額規則）。
const CALENDAR_YEAR_TYPES = {
  事假: { annualDays: 14 },
  病假: { annualDays: 30 },
  公假: { annualDays: null }, // 不設固定上限，只登記已使用時數
};

function pad(n) {
  return String(n).padStart(2, '0');
}

/**
 * 純函式：勞基法第 38 條特別休假天數對照表。
 * totalMonths 為「該期間起點時」已滿的完整到職月數（例：滿 3 年整＝36）。
 */
export function specialLeaveDays(totalMonths) {
  if (totalMonths < 6) return 0;
  if (totalMonths < 12) return 3;
  const years = Math.floor(totalMonths / 12);
  if (years === 1) return 7;
  if (years === 2) return 10;
  if (years >= 3 && years < 5) return 14;
  if (years >= 5 && years < 10) return 15;
  return Math.min(15 + (years - 10), 30);
}

function parseDateParts(dateStr) {
  const [year, month, day] = dateStr.split('-').map(Number);
  return { year, month, day };
}

/**
 * 把 { year, month, day } 往後加 n 個月，日期超過該月天數上限時自動夾在月底
 * （例：1/31 加 1 個月會是 2/28，不會進位變成 3/3）。
 */
function addMonthsClamped({ year, month, day }, n) {
  const totalMonthIndex = (month - 1) + n;
  const newYear = year + Math.floor(totalMonthIndex / 12);
  const newMonth = (((totalMonthIndex % 12) + 12) % 12) + 1;
  const daysInNewMonth = new Date(Date.UTC(newYear, newMonth, 0)).getUTCDate();
  return { year: newYear, month: newMonth, day: Math.min(day, daysInNewMonth) };
}

function monthsSince(hireParts, todayParts) {
  let months = (todayParts.year - hireParts.year) * 12 + (todayParts.month - hireParts.month);
  if (todayParts.day < hireParts.day) months -= 1;
  return Math.max(months, 0);
}

/**
 * 算出「今天」所屬的特別休假到職週年制區間：[periodStart, periodEnd) 與該區間的天數配額。
 * 未滿 6 個月：0 天，區間為 [到職日, 到職滿 6 個月)；
 * 滿 6 個月未滿 1 年：3 天，區間為 [到職滿 6 個月, 到職滿 1 年)；
 * 滿 1 年以上：每滿一次週年重新起算一個 12 個月區間，天數依該週年時的完整年資對照表。
 */
export function currentSpecialLeavePeriod(hireDate, todayDate) {
  const hireParts = parseDateParts(hireDate);
  const todayParts = parseDateParts(todayDate);
  const months = monthsSince(hireParts, todayParts);

  if (months < 6) {
    return { periodStart: hireParts, periodEnd: addMonthsClamped(hireParts, 6), days: 0 };
  }
  if (months < 12) {
    return {
      periodStart: addMonthsClamped(hireParts, 6),
      periodEnd: addMonthsClamped(hireParts, 12),
      days: 3,
    };
  }
  const k = Math.floor(months / 12);
  return {
    periodStart: addMonthsClamped(hireParts, 12 * k),
    periodEnd: addMonthsClamped(hireParts, 12 * (k + 1)),
    days: specialLeaveDays(12 * k),
  };
}

function toDateStr(parts) {
  if (typeof parts === 'string') return parts;
  return `${parts.year}-${pad(parts.month)}-${pad(parts.day)}`;
}

async function sumApprovedHours(userId, leaveType, periodStartDate, periodEndDate, timezone) {
  const startParts = parseDateParts(toDateStr(periodStartDate));
  const endParts = parseDateParts(toDateStr(periodEndDate));
  const periodStartUtc = zonedTimeToUtc(startParts.year, startParts.month, startParts.day, 0, 0, timezone);
  const periodEndUtc = zonedTimeToUtc(endParts.year, endParts.month, endParts.day, 0, 0, timezone);

  const res = await query(
    `SELECT COALESCE(SUM(hours), 0) AS used_hours
     FROM leave_requests
     WHERE user_id = $1 AND leave_type = $2 AND status = 'approved'
       AND start_time >= $3 AND start_time < $4`,
    [userId, leaveType, periodStartUtc, periodEndUtc]
  );
  return Number(res.rows[0].used_hours);
}

/**
 * 回傳使用者四種假別在「目前所屬計算週期」的配額／已用／剩餘時數。
 * 特別休假用到職週年制，其餘三種用曆年制；換算天數 → 小時的每日工時基準
 * 跟 attendance.service.js 的正常工時計算共用（見 dailyWorkHours）。
 */
export async function getMyLeaveQuota(user, todayDate) {
  const settings = await settingsRepository.getSettings();
  const hoursPerDay = dailyWorkHours(settings);
  const timezone = env.APP_TIMEZONE;
  const todayParts = parseDateParts(todayDate);
  const calendarYearStart = { year: todayParts.year, month: 1, day: 1 };
  const calendarYearEnd = { year: todayParts.year + 1, month: 1, day: 1 };

  const results = [];

  const specialPeriod = currentSpecialLeavePeriod(user.hire_date, todayDate);
  const specialQuotaHours = Math.round(specialPeriod.days * hoursPerDay * 100) / 100;
  const specialUsedHours = await sumApprovedHours(
    user.id,
    '特別休假',
    specialPeriod.periodStart,
    specialPeriod.periodEnd,
    timezone
  );
  results.push({
    leave_type: '特別休假',
    quota_hours: specialQuotaHours,
    used_hours: specialUsedHours,
    remaining_hours: Math.round((specialQuotaHours - specialUsedHours) * 100) / 100,
    period_start: toDateStr(specialPeriod.periodStart),
    period_end: toDateStr(specialPeriod.periodEnd),
  });

  for (const [leaveType, { annualDays }] of Object.entries(CALENDAR_YEAR_TYPES)) {
    const usedHours = await sumApprovedHours(
      user.id,
      leaveType,
      calendarYearStart,
      calendarYearEnd,
      timezone
    );
    const quotaHours = annualDays === null ? null : Math.round(annualDays * hoursPerDay * 100) / 100;
    results.push({
      leave_type: leaveType,
      quota_hours: quotaHours,
      used_hours: usedHours,
      remaining_hours: quotaHours === null ? null : Math.round((quotaHours - usedHours) * 100) / 100,
      period_start: toDateStr(calendarYearStart),
      period_end: toDateStr(calendarYearEnd),
    });
  }

  return results;
}
