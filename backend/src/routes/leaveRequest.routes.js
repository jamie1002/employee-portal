import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as leaveRequestController from '../controllers/leaveRequest.controller.js';

export const leaveRequestRouter = Router();

leaveRequestRouter.post('/leave-requests', authenticate, leaveRequestController.create);
leaveRequestRouter.get('/leave-requests/me', authenticate, leaveRequestController.getMyRequests);
leaveRequestRouter.get(
  '/leave-requests/pending',
  authenticate,
  authorize('manager', 'admin'),
  leaveRequestController.getPending
);
leaveRequestRouter.patch(
  '/leave-requests/:id/review',
  authenticate,
  authorize('manager', 'admin'),
  leaveRequestController.review
);
