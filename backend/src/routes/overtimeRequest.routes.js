import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as overtimeRequestController from '../controllers/overtimeRequest.controller.js';

export const overtimeRequestRouter = Router();

overtimeRequestRouter.post('/overtime-requests', authenticate, overtimeRequestController.create);
overtimeRequestRouter.get('/overtime-requests/me', authenticate, overtimeRequestController.getMyRequests);
overtimeRequestRouter.get(
  '/overtime-requests/pending',
  authenticate,
  authorize('manager', 'admin'),
  overtimeRequestController.getPending
);
overtimeRequestRouter.patch(
  '/overtime-requests/:id/review',
  authenticate,
  authorize('manager', 'admin'),
  overtimeRequestController.review
);
