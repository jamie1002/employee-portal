import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getMyRecords } from '../api/attendance.api.js';
import { getMyPunchRequests, getMyLeaveRequests, getMyOvertimeRequests } from '../api/requests.api.js';
import { useVirtualNow } from '../hooks/useVirtualNow.js';

const PUNCH_TYPE_LABEL = { in: '補上班卡', out: '補下班卡', both: '補上下班卡' };

function currentMonthRange(now) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Taipei',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  })
    .formatToParts(now)
    .reduce((acc, p) => ({ ...acc, [p.type]: p.value }), {});
  return { startDate: `${parts.year}-${parts.month}-01`, endDate: `${parts.year}-${parts.month}-${parts.day}` };
}

function formatDateTime(isoString) {
  if (!isoString) return '—';
  return new Date(isoString).toLocaleString('zh-TW', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Taipei',
  });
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

// 三種申請單各自的資料形狀不同（補打卡是單一日期＋類型，請假／加班是時段），統一
// 投影成同一組欄位供「申請中」區塊渲染，並依 created_at 由新到舊排序。
function buildPendingItems(punchRequests, leaveRequests, overtimeRequests) {
  const items = [
    ...punchRequests
      .filter((r) => r.status === 'pending')
      .map((r) => ({
        key: `punch-${r.id}`,
        label: `補打卡・${PUNCH_TYPE_LABEL[r.type] ?? r.type}`,
        detail: r.target_date,
        submittedAt: r.created_at,
      })),
    ...leaveRequests
      .filter((r) => r.status === 'pending')
      .map((r) => ({
        key: `leave-${r.id}`,
        label: `請假・${r.leave_type}`,
        detail: `${formatDateTime(r.start_time)} ~ ${formatDateTime(r.end_time)}`,
        submittedAt: r.created_at,
      })),
    ...overtimeRequests
      .filter((r) => r.status === 'pending')
      .map((r) => ({
        key: `overtime-${r.id}`,
        label: '加班申請',
        detail: `${formatDateTime(r.start_time)} ~ ${formatDateTime(r.end_time)}`,
        submittedAt: r.created_at,
      })),
  ];
  return items.sort((a, b) => new Date(b.submittedAt) - new Date(a.submittedAt));
}

export function MonthlyAttendanceSummary() {
  const virtualNow = useVirtualNow();
  const [records, setRecords] = useState(null);
  const [punchRequests, setPunchRequests] = useState([]);
  const [leaveRequests, setLeaveRequests] = useState([]);
  const [overtimeRequests, setOvertimeRequests] = useState([]);

  useEffect(() => {
    if (!virtualNow) return;
    let cancelled = false;
    const { startDate, endDate } = currentMonthRange(virtualNow);
    Promise.all([
      getMyRecords({ start_date: startDate, end_date: endDate, page: 1, page_size: 100 }),
      getMyPunchRequests(),
      getMyLeaveRequests(),
      getMyOvertimeRequests(),
    ]).then(([attendanceData, punchData, leaveData, overtimeData]) => {
      if (cancelled) return;
      setRecords(attendanceData.records);
      setPunchRequests(punchData.requests);
      setLeaveRequests(leaveData.requests);
      setOvertimeRequests(overtimeData.requests);
    });
    return () => {
      cancelled = true;
    };
  }, [virtualNow]);

  if (!records) {
    return <div className="glass-panel rounded-xl p-6 text-text-secondary">載入中...</div>;
  }

  const absentDays = records.filter((r) => r.status === 'absent');
  const lateDays = records.filter((r) => r.status === 'late');
  const pendingItems = buildPendingItems(punchRequests, leaveRequests, overtimeRequests);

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
              <p className="text-sm text-status-late">本月有 {lateDays.length} 天遲到紀錄，可視情況補送申請：</p>
              <ul className="mt-2 space-y-1">
                {lateDays.map((d) => {
                  const alreadyApplied = hasPendingRequestForDate(d.punch_date, punchRequests, leaveRequests);
                  return (
                    <li key={d.id} className="flex items-center justify-between text-sm text-text-secondary">
                      <span className="rounded-full border border-status-late px-2 py-0.5 text-xs text-status-late">
                        {d.punch_date}
                      </span>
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
        </div>
      )}

      {pendingItems.length > 0 && (
        <div className="mt-4 border-t border-border-subtle pt-4">
          <p className="text-sm font-medium text-text-primary">申請中（{pendingItems.length}）</p>
          <ul className="mt-2 space-y-1">
            {pendingItems.map((item) => (
              <li key={item.key} className="flex items-center justify-between text-sm text-text-secondary">
                <span>
                  {item.label}　{item.detail}
                </span>
                <span className="text-text-muted">送出：{formatDateTime(item.submittedAt)}</span>
              </li>
            ))}
          </ul>
          <Link to="/requests" className="mt-2 inline-block text-sm text-accent-400 hover:underline">
            查看我的申請
          </Link>
        </div>
      )}
    </div>
  );
}
