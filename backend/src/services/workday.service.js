import { isWeekend } from '../utils/datetime.js';
import * as holidayRepository from '../repositories/holiday.repository.js';

/**
 * 判斷指定日期（'YYYY-MM-DD'）是否為工作日：非週六日、且不在 holidays 表中。
 * 供打卡（是否適用遲到判定／正常工時上限）與曠職自動標記共用。
 */
export async function isWorkday(dateStr, { client } = {}) {
  if (isWeekend(dateStr)) return false;
  const isHoliday = await holidayRepository.exists(dateStr, { client });
  return !isHoliday;
}
