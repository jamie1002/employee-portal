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
});

export const userQuerySchema = z.object({
  department_id: z.coerce.number().int().positive().optional(),
});

export const createDepartmentSchema = z.object({
  name: z.string().trim().min(1, '請填寫部門名稱'),
  manager_id: z.coerce.number().int().positive().nullable().optional(),
});

export const updateDepartmentSchema = createDepartmentSchema;
