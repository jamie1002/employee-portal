import { z } from 'zod';

export const TIME_FORMAT_MESSAGE = '時間格式須為 HH:mm';
export const GRACE_PERIOD_RANGE_MESSAGE = '寬限分鐘數須為 0 到 240 之間的整數';
// 前端 SettingsPage.jsx 需顯示與此完全一致的訊息，兩處不同步會讓使用者收到矛盾提示。
export const END_TIME_MESSAGE = '下班時間必須晚於上班時間';

const timeSchema = z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/, TIME_FORMAT_MESSAGE);

export const updateSettingsSchema = z
  .object({
    work_start_time: timeSchema,
    work_end_time: timeSchema,
    grace_period_minutes: z
      .number()
      .int(GRACE_PERIOD_RANGE_MESSAGE)
      .min(0, GRACE_PERIOD_RANGE_MESSAGE)
      .max(240, GRACE_PERIOD_RANGE_MESSAGE),
  })
  .refine((data) => data.work_end_time > data.work_start_time, {
    message: END_TIME_MESSAGE,
    path: ['work_end_time'],
  });
