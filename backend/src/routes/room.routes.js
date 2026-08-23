import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import * as roomController from '../controllers/room.controller.js';

export const roomRouter = Router();

roomRouter.get('/rooms', authenticate, roomController.list);
