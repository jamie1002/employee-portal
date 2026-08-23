import { env } from '../config/env.js';

/**
 * 集中的時區工具。所有「今天是哪一天」的判斷皆應經由此模組，
 * 禁止在其他檔案中直接使用伺服器本地時間或硬編碼時區字串。
 *
 * 核心原則（見 SPEC.md §5.1）：存 UTC、算用台北、顯示用台北。
 */

const DEFAULT_TIMEZONE = env.APP_TIMEZONE || 'Asia/Taipei';

/**
 * 取得指定時間點在目標時區下的營業日（YYYY-MM-DD）。
 * 使用 en-CA locale 是因為它原生輸出 YYYY-MM-DD 格式，避免手動拼接數字造成的邊界錯誤。
 */
export function getBusinessDate(date = new Date(), timezone = DEFAULT_TIMEZONE) {
  const formatter = new Intl.DateTimeFormat('en-CA', {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  });
  return formatter.format(date);
}

/**
 * 將時間點轉為目標時區下的 { year, month, day, hour, minute, second } 各欄位數值。
 */
export function toTaipei(date = new Date(), timezone = DEFAULT_TIMEZONE) {
  const formatter = new Intl.DateTimeFormat('en-CA', {
    timeZone: timezone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });

  const parts = formatter.formatToParts(date).reduce((acc, part) => {
    acc[part.type] = part.value;
    return acc;
  }, {});

  return {
    year: Number(parts.year),
    month: Number(parts.month),
    day: Number(parts.day),
    hour: Number(parts.hour === '24' ? '0' : parts.hour),
    minute: Number(parts.minute),
    second: Number(parts.second),
  };
}

/**
 * 將時間點格式化為目標時區下的 HH:mm:ss 字串。
 */
export function formatTime(date = new Date(), timezone = DEFAULT_TIMEZONE) {
  const { hour, minute, second } = toTaipei(date, timezone);
  const pad = (n) => String(n).padStart(2, '0');
  return `${pad(hour)}:${pad(minute)}:${pad(second)}`;
}
