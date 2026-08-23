import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as demoController from '../controllers/demo.controller.js';

export const demoRouter = Router();

demoRouter.post('/demo/reset', authenticate, authorize('admin'), demoController.reset);
