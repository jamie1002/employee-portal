import { z } from 'zod';
import { getBusinessDate } from '../utils/datetime.js';
import { env } from '../config/env.js';

const dateSchema = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, '日期格式須為 YYYY-MM-DD');
const dateTimeSchema = z.coerce.date({ message: '時間格式不正確' });

export const createRoomBookingSchema = z
  .object({
    room_id: z.coerce.number().int().positive({ message: '請選擇場地' }),
    title: z.string().trim().min(1, '請填寫預約標題'),
    start_time: dateTimeSchema,
    end_time: dateTimeSchema,
  })
  .refine((data) => data.end_time > data.start_time, {
    message: '結束時間必須晚於開始時間',
    path: ['end_time'],
  })
  // 單筆預約不得跨日（design 決策 7 的風險段落）：以台北時區判定起訖時間是否同一天。
  .refine(
    (data) =>
      getBusinessDate(data.start_time, env.APP_TIMEZONE) === getBusinessDate(data.end_time, env.APP_TIMEZONE),
    { message: '單筆預約不得跨日', path: ['end_time'] }
  );

export const roomBookingQuerySchema = z.object({
  date: dateSchema,
  room_id: z.coerce.number().int().positive().optional(),
  status: z.enum(['confirmed', 'cancelled']).optional(),
});
