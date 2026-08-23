import { describe, it, expect } from 'vitest';
import { getBusinessDate, formatTime } from '../src/utils/datetime.js';

describe('datetime：台北時區推導', () => {
  it('UTC 23:30 對應台北時區的隔日', () => {
    // UTC 某日 23:30 = 台北時間（UTC+8）隔日 07:30
    const utcTime = new Date('2026-03-04T23:30:00.000Z');
    expect(getBusinessDate(utcTime)).toBe('2026-03-05');
  });

  it('UTC 15:30 對應台北時區的同日', () => {
    // UTC 某日 15:30 = 台北時間同日 23:30
    const utcTime = new Date('2026-03-04T15:30:00.000Z');
    expect(getBusinessDate(utcTime)).toBe('2026-03-04');
  });

  it('未設定 APP_TIMEZONE 時使用預設值 Asia/Taipei', () => {
    // env.APP_TIMEZONE 未於 .env 中特別覆寫時，預設即為 Asia/Taipei，
    // 上述兩項測試本身已間接驗證此預設行為。
    const utcTime = new Date('2026-01-01T16:00:00.000Z');
    expect(getBusinessDate(utcTime)).toBe('2026-01-02');
  });

  it('formatTime 回傳台北時區的 HH:mm:ss', () => {
    const utcTime = new Date('2026-03-04T01:05:09.000Z');
    expect(formatTime(utcTime)).toBe('09:05:09');
  });
});
