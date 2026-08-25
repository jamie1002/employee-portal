import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getMyRecords } from '../api/attendance.api.js';
import { getMyPunchRequests, getMyLeaveRequests, getMyOvertimeRequests } from '../api/requests.api.js';
import { useVirtualClock } from '../hooks/useVirtualClock.js';
import { AttendanceStatusBadges } from './AttendanceStatusBadges.jsx';
import { formatTime, formatDateTime } from '../utils/datetime.js';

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

function formatDateOnly(dateStr) {
  const [, month, day] = dateStr.split('-');
  return `${month}/${day}`;
}

// v1.5：異常出勤（曠職／遲到／早退／未打下班卡）比對「生效值」，而不是原始
// status——已核准的補打卡／請假會改變生效狀態，這裡才不會把已修正的日子誤列為異常。
function isAbnormal(record) {
  return (
    record.effective_status === 'absent' ||
    record.effective_status === 'late' ||
    record.effective_is_early_leave ||
    record.is_missing_punch_out
  );
}

// 判斷該日是否已有「待審核」的補打卡或請假申請涵蓋——已核准的申請會直接反映在
// 生效狀態上，該日屆時已不會是異常，故這裡只需比對 pending 狀態即可。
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

// v1.5：統一「申請中」清單的顯示格式——先日期時間、後標示申請類型，修正原本
// 補打卡走 target_date 原始 ISO 字串（含年份、"-" 分隔）、請假／加班走不含年份的
// formatDateTime()（"/" 分隔），同一份清單三種格式並存的問題。
function buildPendingItems(punchRequests, leaveRequests, overtimeRequests) {
  const items = [
    ...punchRequests
      .filter((r) => r.status === 'pending')
      .map((r) => {
        let period;
        if (r.requested_in_time && r.requested_out_time) {
          period = `${formatDateTime(r.requested_in_time)} ~ ${formatTime(r.requested_out_time)}`;
        } else if (r.requested_in_time) {
          period = formatDateTime(r.requested_in_time);
        } else if (r.requested_out_time) {
          period = formatDateTime(r.requested_out_time);
        } else {
          period = formatDateOnly(r.target_date);
        }
        return {
          key: `punch-${r.id}`,
          detail: `${period}　${PUNCH_TYPE_LABEL[r.type] ?? '補打卡'}申請`,
          submittedAt: r.created_at,
        };
      }),
    ...leaveRequests
      .filter((r) => r.status === 'pending')
      .map((r) => ({
        key: `leave-${r.id}`,
        detail: `${formatDateTime(r.start_time)} ~ ${formatTime(r.end_time)}　請假申請（${r.leave_type}）`,
        submittedAt: r.created_at,
      })),
    ...overtimeRequests
      .filter((r) => r.status === 'pending')
      .map((r) => ({
        key: `overtime-${r.id}`,
        detail: `${formatDateTime(r.start_time)} ~ ${formatTime(r.end_time)}　加班申請`,
        submittedAt: r.created_at,
      })),
  ];
  return items.sort((a, b) => new Date(b.submittedAt) - new Date(a.submittedAt));
}

export function MonthlyAttendanceSummary() {
  const virtualNow = useVirtualClock();
  const [records, setRecords] = useState(null);
  const [punchRequests, setPunchRequests] = useState([]);
  const [leaveRequests, setLeaveRequests] = useState([]);
  const [overtimeRequests, setOvertimeRequests] = useState([]);

  // v1.6：useVirtualClock 每秒推算一次新的 Date 物件，若直接把 virtualNow 當
  // effect 依賴，會變成每秒重新打 4 支 API。實際上這裡只在意「本月範圍」，
  // 改成只依賴算出來的日期字串，一天最多變動一次（月份切換那一刻）。
  const { startDate, endDate } = virtualNow ? currentMonthRange(virtualNow) : { startDate: null, endDate: null };

  useEffect(() => {
    if (!startDate || !endDate) return;
    let cancelled = false;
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
  }, [startDate, endDate]);

  if (!records) {
    return <div className="glass-panel rounded-xl p-6 text-text-secondary">載入中...</div>;
  }

  const abnormalDays = records.filter(isAbnormal);
  const pendingItems = buildPendingItems(punchRequests, leaveRequests, overtimeRequests);

  return (
    <div className="glass-panel rounded-xl p-6">
      <h3 className="text-lg font-semibold text-text-primary">本月出勤總覽</h3>

      {abnormalDays.length === 0 ? (
        <p className="mt-3 text-sm text-text-secondary">本月尚無異常出勤紀錄。</p>
      ) : (
        <div className="mt-3">
          <p className="text-sm font-medium text-status-danger">
            本月有 {abnormalDays.length} 天異常狀態未處理：
          </p>
          <ul className="mt-2 space-y-1">
            {abnormalDays.map((d) => {
              const alreadyApplied = hasPendingRequestForDate(d.punch_date, punchRequests, leaveRequests);
              return (
                <li key={d.id} className="flex items-center justify-between text-sm text-text-secondary">
                  <span className="flex items-center gap-2">
                    <span>{d.punch_date}</span>
                    <AttendanceStatusBadges
                      status={d.effective_status}
                      isEarlyLeave={d.effective_is_early_leave}
                      isMissingPunchOut={d.is_missing_punch_out}
                    />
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

      {pendingItems.length > 0 && (
        <div className="mt-4 border-t border-border-subtle pt-4">
          <p className="text-sm font-medium text-text-primary">申請中（{pendingItems.length}）</p>
          <ul className="mt-2 space-y-1">
            {pendingItems.map((item) => (
              <li key={item.key} className="flex items-center justify-between text-sm text-text-secondary">
                <span>{item.detail}</span>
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
