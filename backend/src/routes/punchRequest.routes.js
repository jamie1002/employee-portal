import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as punchRequestController from '../controllers/punchRequest.controller.js';

export const punchRequestRouter = Router();

punchRequestRouter.post('/punch-requests', authenticate, punchRequestController.create);
punchRequestRouter.get('/punch-requests/me', authenticate, punchRequestController.getMyRequests);
punchRequestRouter.get(
  '/punch-requests/pending',
  authenticate,
  authorize('manager', 'admin'),
  punchRequestController.getPending
);
punchRequestRouter.patch(
  '/punch-requests/:id/review',
  authenticate,
  authorize('manager', 'admin'),
  punchRequestController.review
);
