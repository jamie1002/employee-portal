import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as userController from '../controllers/user.controller.js';

export const userRouter = Router();

// 員工資訊是全公司通訊錄用途，任何已登入角色皆可查（見 design 決策：全員可查，異動操作仍鎖 admin）。
userRouter.get('/users', authenticate, userController.list);
userRouter.post('/users', authenticate, authorize('admin'), userController.create);
userRouter.put('/users/:id', authenticate, authorize('admin'), userController.update);
userRouter.delete('/users/:id', authenticate, authorize('admin'), userController.remove);
