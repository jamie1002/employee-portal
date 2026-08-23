import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import * as authController from '../controllers/auth.controller.js';

export const authRouter = Router();

authRouter.post('/auth/login', authController.login);
authRouter.get('/auth/me', authenticate, authController.getMe);
authRouter.post('/auth/change-password', authenticate, authController.changePassword);
