import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getMyRecords } from '../api/attendance.api.js';

function currentMonthRange() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Taipei',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  })
    .formatToParts(new Date())
    .reduce((acc, p) => ({ ...acc, [p.type]: p.value }), {});
  return { startDate: `${parts.year}-${parts.month}-01`, endDate: `${parts.year}-${parts.month}-${parts.day}` };
}

export function MonthlyAttendanceSummary() {
  const [records, setRecords] = useState(null);

  useEffect(() => {
    let cancelled = false;
    const { startDate, endDate } = currentMonthRange();
    getMyRecords({ start_date: startDate, end_date: endDate, page: 1, page_size: 100 }).then((data) => {
      if (!cancelled) setRecords(data.records);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  if (!records) {
    return <div className="glass-panel rounded-xl p-6 text-text-secondary">載入中...</div>;
  }

  const absentDays = records.filter((r) => r.status === 'absent');
  const lateDays = records.filter((r) => r.status === 'late');

  return (
    <div className="glass-panel rounded-xl p-6">
      <h3 className="text-lg font-semibold text-text-primary">本月出勤總覽</h3>

      {absentDays.length === 0 && lateDays.length === 0 ? (
        <p className="mt-3 text-sm text-text-secondary">本月尚無曠職或遲到紀錄。</p>
      ) : (
        <div className="mt-3 space-y-3">
          {absentDays.length > 0 && (
            <div>
              <p className="text-sm font-medium text-status-danger">
                有 {absentDays.length} 天曠職尚未處理，可補送申請覆蓋：
              </p>
              <ul className="mt-2 space-y-1">
                {absentDays.map((d) => (
                  <li key={d.id} className="flex items-center justify-between text-sm text-text-secondary">
                    <span>{d.punch_date}</span>
                    <span className="flex gap-2">
                      <Link to="/requests/punch/new" className="text-accent-400 hover:underline">
                        補打卡
                      </Link>
                      <Link to="/requests/leave/new" className="text-accent-400 hover:underline">
                        請假
                      </Link>
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {lateDays.length > 0 && (
            <p className="text-sm text-status-late">本月有 {lateDays.length} 天遲到紀錄。</p>
          )}
        </div>
      )}
    </div>
  );
}
