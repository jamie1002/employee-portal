import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as settingsController from '../controllers/settings.controller.js';

export const settingsRouter = Router();

settingsRouter.get('/settings', authenticate, settingsController.getSettings);
settingsRouter.put('/settings', authenticate, authorize('admin'), settingsController.updateSettings);
