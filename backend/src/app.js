import express from 'express';
import cors from 'cors';
import helmet from 'helmet';
import { env } from './config/env.js';
import { healthRouter } from './routes/health.routes.js';
import { authRouter } from './routes/auth.routes.js';
import { attendanceRouter } from './routes/attendance.routes.js';
import { settingsRouter } from './routes/settings.routes.js';
import { punchRequestRouter } from './routes/punchRequest.routes.js';
import { leaveRequestRouter } from './routes/leaveRequest.routes.js';
import { overtimeRequestRouter } from './routes/overtimeRequest.routes.js';
import { roomRouter } from './routes/room.routes.js';
import { roomBookingRouter } from './routes/roomBooking.routes.js';
import { userRouter } from './routes/user.routes.js';
import { departmentRouter } from './routes/department.routes.js';
import { demoRouter } from './routes/demo.routes.js';
import { holidayRouter } from './routes/holiday.routes.js';
import { leaveQuotaRouter } from './routes/leaveQuota.routes.js';
import { errorHandler } from './middleware/errorHandler.js';
import { markActivity } from './jobs/demoAutoReset.js';

const allowedOrigins = (env.CORS_ORIGINS || 'http://localhost:5173')
  .split(',')
  .map((origin) => origin.trim())
  .filter(Boolean);

export const app = express();

app.use(helmet());
app.use(
  cors({
    origin: allowedOrigins,
    credentials: false,
  })
);
app.use(express.json());

// 排除 /api/health：雲端平台（Render）本身會定期打健康檢查，若計入活動時間，
// 展示資料的閒置重置永遠不會觸發（見 jobs/demoAutoReset.js）。
app.use((req, res, next) => {
  if (req.path !== '/api/health') {
    markActivity();
  }
  next();
});

app.use('/api', healthRouter);
app.use('/api', authRouter);
app.use('/api', attendanceRouter);
app.use('/api', settingsRouter);
app.use('/api', punchRequestRouter);
app.use('/api', leaveRequestRouter);
app.use('/api', overtimeRequestRouter);
app.use('/api', roomRouter);
app.use('/api', roomBookingRouter);
app.use('/api', userRouter);
app.use('/api', departmentRouter);
app.use('/api', demoRouter);
app.use('/api', holidayRouter);
app.use('/api', leaveQuotaRouter);

app.use(errorHandler);
