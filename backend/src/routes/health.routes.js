import { Router } from 'express';
import { pool } from '../config/db.js';

export const healthRouter = Router();

healthRouter.get('/health', async (req, res) => {
  try {
    await pool.query('SELECT 1');
    res.status(200).json({
      status: 'ok',
      database: 'connected',
      serverTime: new Date().toISOString(),
    });
  } catch (err) {
    res.status(503).json({
      status: 'error',
      database: 'unavailable',
      message: '資料庫目前無法連線。',
    });
  }
});
