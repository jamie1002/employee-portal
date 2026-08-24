import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as holidayController from '../controllers/holiday.controller.js';

export const holidayRouter = Router();

// 清單所有已登入角色皆可查（首頁/假別頁的行事曆顯示需要），新增/刪除僅限 admin 維護。
holidayRouter.get('/holidays', authenticate, holidayController.list);
holidayRouter.post('/holidays', authenticate, authorize('admin'), holidayController.create);
holidayRouter.delete('/holidays/:date', authenticate, authorize('admin'), holidayController.remove);
