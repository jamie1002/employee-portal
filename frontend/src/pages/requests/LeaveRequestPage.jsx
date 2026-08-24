import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { createLeaveRequest } from '../../api/requests.api.js';
import { getSettings } from '../../api/settings.api.js';

const LEAVE_TYPES = ['事假', '病假', '特別休假', '公假'];
// 特別休假（年假）是員工自己的權益假別，不強制填理由；其餘假別仍為必填（見 request-submission spec）。
const OPTIONAL_REASON_TYPE = '特別休假';

function pad(n) {
  return String(n).padStart(2, '0');
}

function daysBetween(startDate, endDate) {
  const [sy, sm, sd] = startDate.split('-').map(Number);
  const [ey, em, ed] = endDate.split('-').map(Number);
  const cursor = new Date(Date.UTC(sy, sm - 1, sd));
  const last = new Date(Date.UTC(ey, em - 1, ed));
  const dates = [];
  while (cursor.getTime() <= last.getTime()) {
    dates.push(`${cursor.getUTCFullYear()}-${pad(cursor.getUTCMonth() + 1)}-${pad(cursor.getUTCDate())}`);
    cursor.setUTCDate(cursor.getUTCDate() + 1);
  }
  return dates;
}

function weekdayOf(dateStr) {
  const [y, m, d] = dateStr.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d)).getUTCDay();
}

// 與後端 leave_hours.py 的 calculate_leave_hours() 採用同一套演算法（逐工作日交集、跳過週六日、
// 扣除固定午休區間），供表單即時預覽；正式時數仍以後端建立後回傳的 hours 為準。
// 午休區間固定（不隨打卡時間浮動）——請假沒有實際打卡時間可據以浮動，與出勤的浮動午休計算刻意不同。
function calculateLeaveHoursPreview(startDate, startTime, endDate, endTime, settings) {
  if (!startDate || !startTime || !endDate || !endTime || !settings) return null;

  const start = new Date(`${startDate}T${startTime}:00+08:00`);
  const end = new Date(`${endDate}T${endTime}:00+08:00`);
  if (!(end > start)) return null;

  const workStart = settings.work_start_time.slice(0, 5);
  const workEnd = settings.work_end_time.slice(0, 5);
  const lunchStart = (settings.lunch_start_time ?? '12:00').slice(0, 5);
  const lunchEnd = (settings.lunch_end_time ?? '13:00').slice(0, 5);

  let totalMs = 0;
  for (const day of daysBetween(startDate, endDate)) {
    const dow = weekdayOf(day);
    if (dow === 0 || dow === 6) continue;

    const dayWorkStart = new Date(`${day}T${workStart}:00+08:00`);
    const dayWorkEnd = new Date(`${day}T${workEnd}:00+08:00`);
    const dayLunchStart = new Date(`${day}T${lunchStart}:00+08:00`);
    const dayLunchEnd = new Date(`${day}T${lunchEnd}:00+08:00`);

    for (const [segStart, segEnd] of [
      [dayWorkStart, dayLunchStart],
      [dayLunchEnd, dayWorkEnd],
    ]) {
      const lo = start > segStart ? start : segStart;
      const hi = end < segEnd ? end : segEnd;
      const diff = hi.getTime() - lo.getTime();
      if (diff > 0) totalMs += diff;
    }
  }

  return Math.round((totalMs / 3_600_000) * 100) / 100;
}

export function LeaveRequestPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  // 首頁異常通知的請假連結帶 ?date= 預填申請日期（見 MonthlyAttendanceSummary）。
  const prefilledDate = searchParams.get('date') ?? '';
  const [settings, setSettings] = useState(null);
  const [leaveType, setLeaveType] = useState(LEAVE_TYPES[0]);
  const [isFullDay, setIsFullDay] = useState(false);
  const [startDate, setStartDate] = useState(prefilledDate);
  const [startTime, setStartTime] = useState('');
  const [endDate, setEndDate] = useState(prefilledDate);
  const [endTime, setEndTime] = useState('');
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const isReasonRequired = leaveType !== OPTIONAL_REASON_TYPE;

  useEffect(() => {
    let cancelled = false;
    getSettings().then((data) => {
      if (!cancelled) setSettings(data.settings);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  // 勾選「整天」後帶入當天表定工時；再取消勾選則恢復手動輸入（不清空已填時間）。
  function handleFullDayToggle(checked) {
    setIsFullDay(checked);
    if (checked && settings) {
      const today = startDate || new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Taipei' });
      setStartDate(today);
      setEndDate(today);
      setStartTime(settings.work_start_time.slice(0, 5));
      setEndTime(settings.work_end_time.slice(0, 5));
    }
  }

  const previewHours = calculateLeaveHoursPreview(startDate, startTime, endDate, endTime, settings);

  async function handleSubmit(event) {
    event.preventDefault();
    if (isSubmitting) return;

    setIsSubmitting(true);
    setError('');
    try {
      await createLeaveRequest({
        leave_type: leaveType,
        start_time: `${startDate}T${startTime}:00+08:00`,
        end_time: `${endDate}T${endTime}:00+08:00`,
        reason,
      });
      navigate('/requests');
    } catch (err) {
      setError(err.response?.data?.error?.message ?? '申請失敗，請稍後再試');
      setIsSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">請假申請</h2>

      <form onSubmit={handleSubmit} className="glass-panel space-y-4 rounded-xl p-6">
        {error && <p className="text-sm text-status-danger">{error}</p>}

        <div>
          <label htmlFor="leaveType" className="mb-1 block text-xs text-text-muted">
            假別
          </label>
          <select
            id="leaveType"
            value={leaveType}
            onChange={(event) => setLeaveType(event.target.value)}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          >
            {LEAVE_TYPES.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </div>

        <label htmlFor="isFullDay" className="flex items-center gap-2 text-sm text-text-secondary">
          <input
            id="isFullDay"
            type="checkbox"
            checked={isFullDay}
            onChange={(event) => handleFullDayToggle(event.target.checked)}
            className="rounded border-border-subtle"
          />
          整天（自動帶入當天表定上下班時間）
        </label>

        <div className="flex flex-wrap gap-4">
          <div>
            <label htmlFor="startDate" className="mb-1 block text-xs text-text-muted">
              開始日期
            </label>
            <input
              id="startDate"
              type="date"
              required
              value={startDate}
              onChange={(event) => setStartDate(event.target.value)}
              className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
            />
          </div>
          <div>
            <label htmlFor="startTime" className="mb-1 block text-xs text-text-muted">
              開始時間
            </label>
            <input
              id="startTime"
              type="time"
              required
              disabled={isFullDay}
              value={startTime}
              onChange={(event) => setStartTime(event.target.value)}
              className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-4">
          <div>
            <label htmlFor="endDate" className="mb-1 block text-xs text-text-muted">
              結束日期
            </label>
            <input
              id="endDate"
              type="date"
              required
              value={endDate}
              onChange={(event) => setEndDate(event.target.value)}
              className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
            />
          </div>
          <div>
            <label htmlFor="endTime" className="mb-1 block text-xs text-text-muted">
              結束時間
            </label>
            <input
              id="endTime"
              type="time"
              required
              disabled={isFullDay}
              value={endTime}
              onChange={(event) => setEndTime(event.target.value)}
              className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
            />
          </div>
        </div>

        <p className="text-sm text-text-secondary">
          預估時數：<span className="text-accent-400">{previewHours ?? '—'}</span>
        </p>

        <div>
          <label htmlFor="reason" className="mb-1 block text-xs text-text-muted">
            申請理由{!isReasonRequired && '（特別休假可不填）'}
          </label>
          <textarea
            id="reason"
            required={isReasonRequired}
            rows={3}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          />
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="rounded-lg bg-accent-500 px-4 py-2 font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50"
        >
          {isSubmitting ? '送出中...' : '送出申請'}
        </button>
      </form>
    </div>
  );
}
