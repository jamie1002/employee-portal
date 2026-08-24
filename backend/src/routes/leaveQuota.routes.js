import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import * as leaveQuotaController from '../controllers/leaveQuota.controller.js';

export const leaveQuotaRouter = Router();

leaveQuotaRouter.get('/leave-quota/me', authenticate, leaveQuotaController.getMine);
