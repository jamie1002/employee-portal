const STATUS_LABEL = { normal: '正常', late: '遲到', absent: '缺勤', holiday_work: '假日出勤' };
const STATUS_CLASS = {
  normal: 'text-accent-400 border-accent-400',
  late: 'text-status-late border-status-late',
  absent: 'text-status-danger border-status-danger',
  holiday_work: 'text-purple-400 border-purple-400',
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

export function AttendanceTable({ records, showUser = false }) {
  if (!records || records.length === 0) {
    return (
      <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">尚無出勤紀錄</div>
    );
  }

  return (
    <div className="glass-panel overflow-x-auto rounded-xl">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border-subtle text-text-muted">
            {showUser && <th className="px-4 py-3">姓名</th>}
            {showUser && <th className="px-4 py-3">部門</th>}
            <th className="px-4 py-3">日期</th>
            <th className="px-4 py-3">上班時間</th>
            <th className="px-4 py-3">下班時間</th>
            <th className="px-4 py-3">狀態</th>
            <th className="px-4 py-3">工時</th>
          </tr>
        </thead>
        <tbody>
          {records.map((record) => (
            <tr key={record.id} className="border-b border-border-subtle last:border-0">
              {showUser && <td className="px-4 py-3 text-text-primary">{record.user_name}</td>}
              {showUser && (
                <td className="px-4 py-3 text-text-secondary">{record.department_name ?? '—'}</td>
              )}
              <td className="px-4 py-3 text-text-primary">{record.punch_date}</td>
              <td className="px-4 py-3 text-text-secondary">{formatTime(record.punch_in_time)}</td>
              <td className="px-4 py-3 text-text-secondary">{formatTime(record.punch_out_time)}</td>
              <td className="px-4 py-3">
                <span
                  className={`rounded-full border px-2 py-0.5 text-xs ${STATUS_CLASS[record.status] ?? ''}`}
                >
                  {STATUS_LABEL[record.status] ?? record.status ?? '—'}
                </span>
              </td>
              <td className="px-4 py-3 text-text-primary">{record.work_hours ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
