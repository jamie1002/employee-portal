import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getMyRecords } from '../api/attendance.api.js';
import { getMyPunchRequests, getMyLeaveRequests } from '../api/requests.api.js';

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

// 判斷該日是否已有「待審核」的補打卡或請假申請涵蓋——已核准的申請會直接反映在出勤紀錄的
// status 上（見後端 §4.2/§4.2 UPSERT 覆蓋邏輯），該日屆時已不會是 absent，故這裡只需比對
// pending 狀態即可，不需額外處理 approved（避免與後端的覆蓋結果重複判斷）。
function hasPendingRequestForDate(date, punchRequests, leaveRequests) {
  const pendingPunch = punchRequests.some((r) => r.target_date === date && r.status === 'pending');
  if (pendingPunch) return true;

  return leaveRequests.some((r) => {
    if (r.status !== 'pending') return false;
    const start = r.start_time.slice(0, 10);
    const end = r.end_time.slice(0, 10);
    return date >= start && date <= end;
  });
}

export function MonthlyAttendanceSummary() {
  const [records, setRecords] = useState(null);
  const [punchRequests, setPunchRequests] = useState([]);
  const [leaveRequests, setLeaveRequests] = useState([]);

  useEffect(() => {
    let cancelled = false;
    const { startDate, endDate } = currentMonthRange();
    Promise.all([
      getMyRecords({ start_date: startDate, end_date: endDate, page: 1, page_size: 100 }),
      getMyPunchRequests(),
      getMyLeaveRequests(),
    ]).then(([attendanceData, punchData, leaveData]) => {
      if (cancelled) return;
      setRecords(attendanceData.records);
      setPunchRequests(punchData.requests);
      setLeaveRequests(leaveData.requests);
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
                {absentDays.map((d) => {
                  const alreadyApplied = hasPendingRequestForDate(d.punch_date, punchRequests, leaveRequests);
                  return (
                    <li key={d.id} className="flex items-center justify-between text-sm text-text-secondary">
                      <span>{d.punch_date}</span>
                      {alreadyApplied ? (
                        <span className="text-text-muted">已申請，待審核</span>
                      ) : (
                        <span className="flex gap-2">
                          <Link to={`/requests/punch/new?date=${d.punch_date}`} className="text-accent-400 hover:underline">
                            補打卡
                          </Link>
                          <Link to={`/requests/leave/new?date=${d.punch_date}`} className="text-accent-400 hover:underline">
                            請假
                          </Link>
                        </span>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          )}

          {lateDays.length > 0 && (
            <div>
              <p className="text-sm text-status-late">本月有 {lateDays.length} 天遲到紀錄：</p>
              <ul className="mt-1 flex flex-wrap gap-2">
                {lateDays.map((d) => (
                  <li
                    key={d.id}
                    className="rounded-full border border-status-late px-2 py-0.5 text-xs text-status-late"
                  >
                    {d.punch_date}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
