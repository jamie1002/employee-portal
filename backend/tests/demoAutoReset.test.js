import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

vi.mock('../src/services/demo.service.js', () => ({
  resetDemoData: vi.fn().mockResolvedValue({}),
}));

async function loadScheduler(envOverrides) {
  vi.resetModules();
  vi.doMock('../src/config/env.js', () => ({
    env: { NODE_ENV: 'production', DEMO_RESET_IDLE_MINUTES: 15, ...envOverrides },
  }));
  return import('../src/jobs/demoAutoReset.js');
}

describe('展示資料自動重置排程（閒置觸發）', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.doUnmock('../src/config/env.js');
    vi.restoreAllMocks();
  });

  it('非 production 環境不啟用，不呼叫 resetDemoData', async () => {
    const { resetDemoData } = await import('../src/services/demo.service.js');
    const { scheduleDemoAutoReset } = await loadScheduler({ NODE_ENV: 'development' });

    const timer = scheduleDemoAutoReset();

    expect(timer).toBeNull();
    expect(resetDemoData).not.toHaveBeenCalled();
  });

  it('DEMO_RESET_IDLE_MINUTES 為 0 時關閉自動重置', async () => {
    const { resetDemoData } = await import('../src/services/demo.service.js');
    const { scheduleDemoAutoReset } = await loadScheduler({ DEMO_RESET_IDLE_MINUTES: 0 });

    const timer = scheduleDemoAutoReset();

    expect(timer).toBeNull();
    expect(resetDemoData).not.toHaveBeenCalled();
  });

  it('production 環境啟動時立即重置一次', async () => {
    const { resetDemoData } = await import('../src/services/demo.service.js');
    const { scheduleDemoAutoReset } = await loadScheduler({ DEMO_RESET_IDLE_MINUTES: 15 });

    scheduleDemoAutoReset();
    await vi.advanceTimersByTimeAsync(0);

    expect(resetDemoData).toHaveBeenCalledTimes(1);
  });

  it('持續有活動（markActivity）→ 即使過了閒置門檻時間也不會再次重置', async () => {
    const { resetDemoData } = await import('../src/services/demo.service.js');
    const { scheduleDemoAutoReset, markActivity } = await loadScheduler({ DEMO_RESET_IDLE_MINUTES: 15 });

    scheduleDemoAutoReset();
    await vi.advanceTimersByTimeAsync(0);
    expect(resetDemoData).toHaveBeenCalledTimes(1);

    // 每 5 分鐘檢查一次，期間持續模擬有請求進來，共經過 20 分鐘（超過 15 分鐘門檻）
    for (let i = 0; i < 4; i += 1) {
      markActivity();
      await vi.advanceTimersByTimeAsync(5 * 60 * 1000);
    }

    expect(resetDemoData).toHaveBeenCalledTimes(1);
  });

  it('真的閒置超過門檻 → 觸發第二次重置', async () => {
    const { resetDemoData } = await import('../src/services/demo.service.js');
    const { scheduleDemoAutoReset } = await loadScheduler({ DEMO_RESET_IDLE_MINUTES: 15 });

    scheduleDemoAutoReset();
    await vi.advanceTimersByTimeAsync(0);
    expect(resetDemoData).toHaveBeenCalledTimes(1);

    // 完全沒有活動，經過 20 分鐘（超過 15 分鐘門檻）
    await vi.advanceTimersByTimeAsync(20 * 60 * 1000);

    expect(resetDemoData).toHaveBeenCalledTimes(2);
  });
});
