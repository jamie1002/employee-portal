import { Router } from 'express';
import { authenticate } from '../middleware/authenticate.js';
import { authorize } from '../middleware/authorize.js';
import * as roomBookingController from '../controllers/roomBooking.controller.js';

export const roomBookingRouter = Router();

roomBookingRouter.get('/room-bookings', authenticate, roomBookingController.list);
roomBookingRouter.post('/room-bookings', authenticate, roomBookingController.create);
roomBookingRouter.patch('/room-bookings/:id/cancel', authenticate, roomBookingController.cancel);
roomBookingRouter.delete(
  '/room-bookings/:id',
  authenticate,
  authorize('admin'),
  roomBookingController.remove
);
