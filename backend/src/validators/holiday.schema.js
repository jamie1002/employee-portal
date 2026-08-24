import { z } from 'zod';

const dateSchema = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, '日期格式須為 YYYY-MM-DD');

export const createHolidaySchema = z.object({
  holiday_date: dateSchema,
  name: z.string().trim().min(1, '請填寫假日名稱'),
});
