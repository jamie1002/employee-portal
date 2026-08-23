import express from 'express';
import cors from 'cors';
import helmet from 'helmet';
import { env } from './config/env.js';
import { healthRouter } from './routes/health.routes.js';
import { authRouter } from './routes/auth.routes.js';
import { attendanceRouter } from './routes/attendance.routes.js';
import { settingsRouter } from './routes/settings.routes.js';
import { errorHandler } from './middleware/errorHandler.js';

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

app.use('/api', healthRouter);
app.use('/api', authRouter);
app.use('/api', attendanceRouter);
app.use('/api', settingsRouter);

app.use(errorHandler);
