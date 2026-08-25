import { useEffect, useRef, useState } from 'react';
import { getSettings, updateSettings } from '../../api/settings.api.js';
import { RoleGate } from '../../components/RoleGate.jsx';

// 與後端 backend/app/schemas/settings.py 的訊息常數完全一致，
// 兩處不同步會讓使用者收到矛盾提示（見 spec：前後端驗證訊息一致）。
const END_TIME_MESSAGE = '下班時間必須晚於上班時間';
const INTERVAL_ORDER_MESSAGE = '時間區間須符合「上班時間 < 午休開始 < 午休結束 < 下班時間」';
const DEFAULT_ERROR_MESSAGE = '設定更新失敗，請稍後再試';

function SettingsForm() {
  const [workStartTime, setWorkStartTime] = useState('');
  const [workEndTime, setWorkEndTime] = useState('');
  const [lunchStartTime, setLunchStartTime] = useState('');
  const [lunchEndTime, setLunchEndTime] = useState('');
  const [gracePeriodMinutes, setGracePeriodMinutes] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [successMessage, setSuccessMessage] = useState(null);
  const isSubmittingRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    getSettings()
      .then(({ settings }) => {
        if (cancelled) return;
        setWorkStartTime(settings.work_start_time.slice(0, 5));
        setWorkEndTime(settings.work_end_time.slice(0, 5));
        setLunchStartTime(settings.lunch_start_time.slice(0, 5));
        setLunchEndTime(settings.lunch_end_time.slice(0, 5));
        setGracePeriodMinutes(settings.grace_period_minutes);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    if (isSubmittingRef.current) return;

    setError(null);
    setSuccessMessage(null);

    if (workEndTime <= workStartTime) {
      setError(END_TIME_MESSAGE);
      return;
    }
    if (!(workStartTime < lunchStartTime && lunchStartTime < lunchEndTime && lunchEndTime < workEndTime)) {
      setError(INTERVAL_ORDER_MESSAGE);
      return;
    }

    isSubmittingRef.current = true;
    setIsSubmitting(true);
    try {
      const { settings } = await updateSettings({
        work_start_time: workStartTime,
        work_end_time: workEndTime,
        grace_period_minutes: Number(gracePeriodMinutes),
        lunch_start_time: lunchStartTime,
        lunch_end_time: lunchEndTime,
      });
      setWorkStartTime(settings.work_start_time.slice(0, 5));
      setWorkEndTime(settings.work_end_time.slice(0, 5));
      setLunchStartTime(settings.lunch_start_time.slice(0, 5));
      setLunchEndTime(settings.lunch_end_time.slice(0, 5));
      setGracePeriodMinutes(settings.grace_period_minutes);
      setSuccessMessage('設定已更新');
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  }

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-8 text-text-secondary">載入中...</div>;
  }

  return (
    <div className="glass-panel max-w-lg rounded-xl p-6">
      <h2 className="text-xl font-semibold text-text-primary">考勤設定</h2>
      <p className="mt-1 text-sm text-text-secondary">修改僅影響後續打卡，不回溯重算歷史紀錄。</p>

      <form onSubmit={handleSubmit} className="mt-6 space-y-4">
        <div>
          <label htmlFor="workStartTime" className="mb-1 block text-sm text-text-secondary">
            上班時間
          </label>
          <input
            id="workStartTime"
            type="time"
            value={workStartTime}
            onChange={(event) => setWorkStartTime(event.target.value)}
            disabled={isSubmitting}
            required
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-text-primary disabled:opacity-50"
          />
        </div>

        <div>
          <label htmlFor="workEndTime" className="mb-1 block text-sm text-text-secondary">
            下班時間
          </label>
          <input
            id="workEndTime"
            type="time"
            value={workEndTime}
            onChange={(event) => setWorkEndTime(event.target.value)}
            disabled={isSubmitting}
            required
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-text-primary disabled:opacity-50"
          />
        </div>

        <div>
          <label htmlFor="lunchStartTime" className="mb-1 block text-sm text-text-secondary">
            午休開始時間
          </label>
          <input
            id="lunchStartTime"
            type="time"
            value={lunchStartTime}
            onChange={(event) => setLunchStartTime(event.target.value)}
            disabled={isSubmitting}
            required
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-text-primary disabled:opacity-50"
          />
        </div>

        <div>
          <label htmlFor="lunchEndTime" className="mb-1 block text-sm text-text-secondary">
            午休結束時間
          </label>
          <input
            id="lunchEndTime"
            type="time"
            value={lunchEndTime}
            onChange={(event) => setLunchEndTime(event.target.value)}
            disabled={isSubmitting}
            required
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-text-primary disabled:opacity-50"
          />
        </div>

        <div>
          <label htmlFor="gracePeriodMinutes" className="mb-1 block text-sm text-text-secondary">
            緩衝時間（分鐘）
          </label>
          <input
            id="gracePeriodMinutes"
            type="number"
            min="0"
            max="240"
            value={gracePeriodMinutes}
            onChange={(event) => setGracePeriodMinutes(event.target.value)}
            disabled={isSubmitting}
            required
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-text-primary disabled:opacity-50"
          />
          <p className="mt-1 text-xs text-text-secondary">
            同時作為提早／延後到班的雙向緩衝：提早或延後到班在此範圍內，午休與正常下班時間會同步平移；超出範圍的部分不計入正常工時。早退判定不套用此緩衝，下班時間只要早於當天正常工時結束時間即視為早退。
          </p>
        </div>

        {error && <p className="text-sm text-status-danger">{error}</p>}
        {successMessage && <p className="text-sm text-accent-400">{successMessage}</p>}

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full rounded-lg bg-accent-500 py-2 font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50"
        >
          {isSubmitting ? '儲存中...' : '儲存設定'}
        </button>
      </form>
    </div>
  );
}

export function SettingsPage() {
  return (
    <RoleGate roles={['admin']}>
      <SettingsForm />
    </RoleGate>
  );
}
