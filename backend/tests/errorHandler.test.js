import { describe, it, expect } from 'vitest';
import express from 'express';
import request from 'supertest';
import { errorHandler } from '../src/middleware/errorHandler.js';
import { AppError } from '../src/utils/AppError.js';

function buildTestApp() {
  const app = express();

  app.get('/unique-violation', () => {
    const err = new Error('duplicate key value violates unique constraint');
    err.code = '23505';
    throw err;
  });

  app.get('/exclusion-violation', () => {
    const err = new Error('conflicting key value violates exclusion constraint');
    err.code = '23P01';
    throw err;
  });

  app.get('/foreign-key-violation', () => {
    const err = new Error('insert or update violates foreign key constraint');
    err.code = '23503';
    throw err;
  });

  app.get('/app-error', () => {
    throw new AppError(403, '你沒有權限執行此操作。', 'FORBIDDEN');
  });

  app.get('/unexpected', () => {
    throw new Error('SELECT * FROM secret_table WHERE 1=1');
  });

  app.use(errorHandler);
  return app;
}

describe('errorHandler：PostgreSQL 錯誤碼轉譯', () => {
  const app = buildTestApp();

  it('23505 唯一約束違反轉譯為 409', async () => {
    const res = await request(app).get('/unique-violation');
    expect(res.status).toBe(409);
    expect(res.body.error.message).not.toMatch(/SELECT|INSERT|constraint/i);
  });

  it('23P01 排除約束違反轉譯為 409', async () => {
    const res = await request(app).get('/exclusion-violation');
    expect(res.status).toBe(409);
  });

  it('23503 外鍵約束違反轉譯為 400', async () => {
    const res = await request(app).get('/foreign-key-violation');
    expect(res.status).toBe(400);
  });

  it('AppError 依其 statusCode 回應', async () => {
    const res = await request(app).get('/app-error');
    expect(res.status).toBe(403);
    expect(res.body.error.code).toBe('FORBIDDEN');
  });

  it('未預期的錯誤回應 500 且不含堆疊追蹤或 SQL 語句', async () => {
    const res = await request(app).get('/unexpected');
    expect(res.status).toBe(500);
    expect(res.text).not.toMatch(/SELECT|secret_table/i);
    expect(res.body.error.message).not.toMatch(/SELECT|secret_table/i);
  });
});
