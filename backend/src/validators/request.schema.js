import { z } from 'zod';
import { getBusinessDate } from '../utils/datetime.js';
import { env } from '../config/env.js';

export const LEAVE_TYPES = ['事假', '病假', '特別休假', '公假'];

const dateSchema = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, '日期格式須為 YYYY-MM-DD');
const dateTimeSchema = z.coerce.date({ message: '時間格式不正確' });

export const createPunchRequestSchema = z
  .object({
    type: z.enum(['in', 'out', 'both']),
    target_date: dateSchema,
    requested_in_time: dateTimeSchema.optional(),
    requested_out_time: dateTimeSchema.optional(),
    reason: z.string().trim().min(1, '請填寫申請理由'),
  })
  .refine((data) => data.type !== 'in' || data.requested_in_time, {
    message: '補上班卡必須提供 requested_in_time',
    path: ['requested_in_time'],
  })
  .refine((data) => data.type !== 'out' || data.requested_out_time, {
    message: '補下班卡必須提供 requested_out_time',
    path: ['requested_out_time'],
  })
  .refine((data) => data.type !== 'both' || (data.requested_in_time && data.requested_out_time), {
    message: '同時補上下班卡須提供 requested_in_time 與 requested_out_time',
    path: ['requested_out_time'],
  })
  .refine(
    (data) =>
      !(data.type === 'both' && data.requested_in_time && data.requested_out_time) ||
      data.requested_out_time > data.requested_in_time,
    { message: '下班時間必須晚於上班時間', path: ['requested_out_time'] }
  )
  .refine((data) => data.target_date <= getBusinessDate(new Date(), env.APP_TIMEZONE), {
    message: '補打卡日期不得為未來日期',
    path: ['target_date'],
  });

export const createLeaveRequestSchema = z
  .object({
    leave_type: z.enum(LEAVE_TYPES),
    start_time: dateTimeSchema,
    end_time: dateTimeSchema,
    reason: z.string().trim().min(1, '請填寫申請理由'),
  })
  .refine((data) => data.end_time > data.start_time, {
    message: '結束時間必須晚於開始時間',
    path: ['end_time'],
  });

export const createOvertimeRequestSchema = z
  .object({
    start_time: dateTimeSchema,
    end_time: dateTimeSchema,
    reason: z.string().trim().min(1, '請填寫加班事由'),
  })
  .refine((data) => data.end_time > data.start_time, {
    message: '結束時間必須晚於開始時間',
    path: ['end_time'],
  });

export const requestQuerySchema = z.object({
  status: z.enum(['pending', 'approved', 'rejected']).optional(),
});
