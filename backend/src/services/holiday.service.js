import { AppError } from '../utils/AppError.js';
import * as holidayRepository from '../repositories/holiday.repository.js';

export async function listHolidays() {
  return holidayRepository.findAll();
}

export async function createHoliday({ holiday_date, name }) {
  try {
    return await holidayRepository.create({ holiday_date, name });
  } catch (err) {
    if (err.code === '23505') {
      throw new AppError(409, '這天已經登記為國定假日', 'HOLIDAY_ALREADY_EXISTS');
    }
    throw err;
  }
}

export async function deleteHoliday(holidayDate) {
  const deleted = await holidayRepository.deleteByDate(holidayDate);
  if (!deleted) {
    throw new AppError(404, '找不到該筆國定假日', 'NOT_FOUND');
  }
}
