import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as attendanceController from '../controllers/attendance.controller.js';

export const attendanceRouter = Router();

attendanceRouter.post('/attendance/punch-in', authenticate, attendanceController.punchIn);
attendanceRouter.post('/attendance/punch-out', authenticate, attendanceController.punchOut);
attendanceRouter.get('/attendance/today', authenticate, attendanceController.getToday);
attendanceRouter.get('/attendance/me', authenticate, attendanceController.getMyRecords);
attendanceRouter.get('/attendance', authenticate, authorize('admin'), attendanceController.getAll);
