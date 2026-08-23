import { z } from 'zod';

// 密碼規則訊息與前端顯示文字必須一致（見 design 決策 6 附帶說明），
// 兩處若不同步使用者會收到矛盾提示。
export const PASSWORD_RULE_MESSAGE = '新密碼至少需 8 碼，且需同時包含英文字母與數字';

const passwordRule = z
  .string()
  .min(8, PASSWORD_RULE_MESSAGE)
  .refine((value) => /[A-Za-z]/.test(value) && /\d/.test(value), {
    message: PASSWORD_RULE_MESSAGE,
  });

export const loginSchema = z.object({
  email: z.string().min(1, '缺少必填欄位：email'),
  password: z.string().min(1, '缺少必填欄位：password'),
});

export const changePasswordSchema = z.object({
  oldPassword: z.string().min(1, '缺少必填欄位：oldPassword'),
  newPassword: passwordRule,
});
