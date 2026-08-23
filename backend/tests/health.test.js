import { describe, it, expect, vi, afterEach } from 'vitest';
import request from 'supertest';
import { app } from '../src/app.js';
import { pool } from '../src/config/db.js';

describe('GET /api/health', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('資料庫正常時回應 200 並包含服務與資料庫狀態', async () => {
    const res = await request(app).get('/api/health');

    expect(res.status).toBe(200);
    expect(res.body.status).toBe('ok');
    expect(res.body.database).toBe('connected');
    expect(res.body.serverTime).toBeTruthy();
  });

  it('資料庫不可用時回應 503', async () => {
    vi.spyOn(pool, 'query').mockRejectedValueOnce(new Error('連線逾時'));

    const res = await request(app).get('/api/health');

    expect(res.status).toBe(503);
    expect(res.body.database).toBe('unavailable');
  });
});
