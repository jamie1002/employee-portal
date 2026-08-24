import { z } from 'zod';

export const ROLES = ['admin', 'manager', 'employee'];
export const ROLE_MESSAGE = '角色必須為 admin、manager 或 employee';

export const createUserSchema = z.object({
  name: z.string().trim().min(1, '請填寫姓名'),
  email: z.string().trim().min(1, '請填寫電子郵件').email('電子郵件格式不正確'),
  role: z.enum(ROLES, { message: ROLE_MESSAGE }),
  department_id: z.coerce.number().int().positive().nullable().optional(),
  password: z.string().min(8, '初始密碼至少須 8 碼'),
});

export const updateUserSchema = z.object({
  name: z.string().trim().min(1, '請填寫姓名'),
  email: z.string().trim().min(1, '請填寫電子郵件').email('電子郵件格式不正確'),
  role: z.enum(ROLES, { message: ROLE_MESSAGE }),
  department_id: z.coerce.number().int().positive().nullable().optional(),
  // 建立表單不提供這兩個欄位（見 design 決策：分機事後才補、到職日預設新增當天），
  // 僅「編輯」表單開放填寫；未提供時 undefined，service 層會保留原值不覆蓋。
  extension_number: z.string().trim().max(20, '分機號碼過長').optional(),
  hire_date: z
    .string()
    .regex(/^\d{4}-\d{2}-\d{2}$/, '到職日格式須為 YYYY-MM-DD')
    .optional(),
});

export const userQuerySchema = z.object({
  department_id: z.coerce.number().int().positive().optional(),
});

export const createDepartmentSchema = z.object({
  name: z.string().trim().min(1, '請填寫部門名稱'),
  manager_id: z.coerce.number().int().positive().nullable().optional(),
});

export const updateDepartmentSchema = createDepartmentSchema;
