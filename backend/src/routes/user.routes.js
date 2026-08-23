import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as userController from '../controllers/user.controller.js';

export const userRouter = Router();

userRouter.get('/users', authenticate, authorize('admin', 'manager'), userController.list);
userRouter.post('/users', authenticate, authorize('admin'), userController.create);
userRouter.put('/users/:id', authenticate, authorize('admin'), userController.update);
userRouter.delete('/users/:id', authenticate, authorize('admin'), userController.remove);
