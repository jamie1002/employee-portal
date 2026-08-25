const STATUS_LABEL = {
  normal: '正常',
  late: '遲到',
  absent: '缺勤',
  holiday_work: '假日出勤',
  on_leave: '請假',
};

const STATUS_CLASS = {
  normal: 'text-accent-400 border-accent-400',
  late: 'text-status-late border-status-late',
  absent: 'text-status-danger border-status-danger',
  holiday_work: 'text-purple-400 border-purple-400',
  on_leave: 'text-blue-400 border-blue-400',
};

function formatTime(isoString) {
  if (!isoString) return '—';
  return new Date(isoString).toLocaleTimeString('zh-TW', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Taipei',
  });
}

export function TodayStatusCard({ today }) {
  if (!today) return null;

  return (
    <div className="glass-panel rounded-xl p-6">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold text-text-primary">今日出勤狀態</h3>
        <span className="flex gap-1.5">
          {today.status && (
            <span
              className={`rounded-full border px-3 py-0.5 text-xs ${STATUS_CLASS[today.status] ?? ''}`}
            >
              {STATUS_LABEL[today.status] ?? today.status}
            </span>
          )}
          {today.is_early_leave && (
            <span className="rounded-full border border-status-late px-3 py-0.5 text-xs text-status-late">
              早退
            </span>
          )}
        </span>
      </div>

      <dl className="mt-4 grid grid-cols-3 gap-4 text-sm">
        <div>
          <dt className="text-text-muted">上班時間</dt>
          <dd className="mt-1 text-text-primary">{formatTime(today.punch_in_time)}</dd>
        </div>
        <div>
          <dt className="text-text-muted">下班時間</dt>
          <dd className="mt-1 text-text-primary">{formatTime(today.punch_out_time)}</dd>
        </div>
        <div>
          <dt className="text-text-muted">工時</dt>
          <dd className="mt-1 text-text-primary">{today.work_hours ?? '—'}</dd>
        </div>
      </dl>

      {!today.has_punched_in && <p className="mt-4 text-sm text-text-secondary">今日尚未打卡</p>}
    </div>
  );
}
