import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as departmentController from '../controllers/department.controller.js';

export const departmentRouter = Router();

departmentRouter.get('/departments', authenticate, authorize('admin', 'manager'), departmentController.list);
departmentRouter.post('/departments', authenticate, authorize('admin'), departmentController.create);
departmentRouter.put('/departments/:id', authenticate, authorize('admin'), departmentController.update);
departmentRouter.delete('/departments/:id', authenticate, authorize('admin'), departmentController.remove);
