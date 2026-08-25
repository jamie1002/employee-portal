import { Fragment, useEffect, useState } from 'react';
import { getAttendanceChanges } from '../api/attendanceChanges.api.js';

const STATUS_LABEL = { normal: '正常', late: '遲到', absent: '缺勤', holiday_work: '假日出勤', on_leave: '請假' };
const STATUS_CLASS = {
  normal: 'text-accent-400 border-accent-400',
  late: 'text-status-late border-status-late',
  absent: 'text-status-danger border-status-danger',
  holiday_work: 'text-purple-400 border-purple-400',
  on_leave: 'text-blue-400 border-blue-400',
};

const REQUEST_STATUS_LABEL = { pending: '待審', approved: '已核准', rejected: '已駁回' };
const PUNCH_TYPE_LABEL = { in: '補上班卡', out: '補下班卡', both: '補上下班卡' };

function formatTime(isoString) {
  if (!isoString) return '—';
  return new Date(isoString).toLocaleTimeString('zh-TW', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Taipei',
  });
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

// 依 (user_id, punch_date) 分組：補打卡精確比對日期；請假只要落在 [start_date, end_date] 內即算命中
// （見批次三 #18：出勤異動顯示，決策 A 的 join 查詢方式，不新增稽核表）。
function groupChangesByUserAndDate(changes) {
  const map = new Map();
  for (const change of changes) {
    const dates =
      change.source === 'punch_request'
        ? [change.start_date]
        : datesBetween(change.start_date, change.end_date);
    for (const date of dates) {
      const key = `${change.user_id}_${date}`;
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(change);
    }
  }
  return map;
}

function datesBetween(start, end) {
  const dates = [];
  const cursor = new Date(`${start}T00:00:00Z`);
  const last = new Date(`${end}T00:00:00Z`);
  while (cursor.getTime() <= last.getTime()) {
    dates.push(cursor.toISOString().slice(0, 10));
    cursor.setUTCDate(cursor.getUTCDate() + 1);
  }
  return dates;
}

// 同一 Taipei 當地日期內的請假，時間區間顯示為「09:00 - 12:00（共 3 小時）」；
// 跨日則顯示為「08/10 09:00 ~ 08/12 18:00（共 24 小時）」——v1.4 需求三.3：
// 舊版只顯示 start_date ~ end_date 的日期字串（如 2026/08/10 到 2026/08/10 這種
// 同日卻看不出實際請假時段的無意義呈現），改用 find_changes() 新增回傳的
// leave_start_time／leave_end_time 原始時間戳直接呈現實際時段。
function taipeiDateKey(isoString) {
  return new Date(isoString).toLocaleDateString('en-CA', { timeZone: 'Asia/Taipei' });
}

function formatLeavePeriod(change) {
  const sameDay = taipeiDateKey(change.leave_start_time) === taipeiDateKey(change.leave_end_time);
  const period = sameDay
    ? `${formatTime(change.leave_start_time)} - ${formatTime(change.leave_end_time)}`
    : `${formatDateTime(change.leave_start_time)} ~ ${formatDateTime(change.leave_end_time)}`;
  return `${period}（共 ${change.hours} 小時）`;
}

function ChangeEntry({ change }) {
  const detail =
    change.source === 'punch_request'
      ? `${PUNCH_TYPE_LABEL[change.punch_type] ?? change.punch_type}${
          change.requested_in_time ? `　上班：${formatDateTime(change.requested_in_time)}` : ''
        }${change.requested_out_time ? `　下班：${formatDateTime(change.requested_out_time)}` : ''}`
      : `${change.leave_type}　${formatLeavePeriod(change)}`;

  return (
    <div className="rounded-lg border border-border-subtle bg-surface-900/50 p-2 text-xs text-text-secondary">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded-full border px-2 py-0.5 ${STATUS_CLASS[change.status] ? '' : 'border-border-subtle'}`}>
          {REQUEST_STATUS_LABEL[change.status] ?? change.status}
        </span>
        <span>{change.source === 'punch_request' ? '補打卡申請' : '請假申請'}</span>
        <span>送出：{formatDateTime(change.submitted_at)}</span>
        {change.status !== 'pending' && (
          <>
            <span>審核者：{change.reviewer_name ?? '—'}</span>
            <span>審核時間：{formatDateTime(change.reviewed_at)}</span>
          </>
        )}
      </div>
      <p className="mt-1 text-text-muted">{detail}</p>
      {change.status === 'rejected' && change.review_note && (
        <p className="mt-1 text-status-danger">駁回備註：{change.review_note}</p>
      )}
    </div>
  );
}

export function AttendanceTable({ records, showUser = false, filters }) {
  const [showChanges, setShowChanges] = useState(false);
  const [changesMap, setChangesMap] = useState(new Map());
  const [isLoadingChanges, setIsLoadingChanges] = useState(false);

  useEffect(() => {
    if (!showChanges || !records || records.length === 0) return;
    let cancelled = false;
    const dates = records.map((r) => r.punch_date).sort();
    setIsLoadingChanges(true);
    getAttendanceChanges({ start_date: dates[0], end_date: dates[dates.length - 1], ...filters })
      .then((data) => {
        if (!cancelled) setChangesMap(groupChangesByUserAndDate(data.changes));
      })
      .finally(() => {
        if (!cancelled) setIsLoadingChanges(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showChanges, records, filters?.user_id, filters?.department_id]);

  if (!records || records.length === 0) {
    return (
      <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">尚無出勤紀錄</div>
    );
  }

  return (
    <div className="space-y-2">
      <label className="flex items-center gap-2 text-sm text-text-secondary">
        <input
          type="checkbox"
          checked={showChanges}
          onChange={(e) => setShowChanges(e.target.checked)}
          className="rounded border-border-subtle"
        />
        顯示異動{isLoadingChanges && '（載入中...）'}
      </label>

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
            {records.map((record) => {
              const relatedChanges = showChanges ? changesMap.get(`${record.user_id}_${record.punch_date}`) : null;
              return (
                <Fragment key={record.id}>
                  <tr className="border-b border-border-subtle last:border-0">
                    {showUser && <td className="px-4 py-3 text-text-primary">{record.user_name}</td>}
                    {showUser && (
                      <td className="px-4 py-3 text-text-secondary">{record.department_name ?? '—'}</td>
                    )}
                    <td className="px-4 py-3 text-text-primary">{record.punch_date}</td>
                    <td className="px-4 py-3 text-text-secondary">{formatTime(record.punch_in_time)}</td>
                    <td className="px-4 py-3 text-text-secondary">{formatTime(record.punch_out_time)}</td>
                    <td className="px-4 py-3">
                      <span className="flex flex-wrap gap-1">
                        <span
                          className={`rounded-full border px-2 py-0.5 text-xs ${STATUS_CLASS[record.status] ?? ''}`}
                        >
                          {STATUS_LABEL[record.status] ?? record.status ?? '—'}
                        </span>
                        {record.is_early_leave && (
                          <span className="rounded-full border border-status-late px-2 py-0.5 text-xs text-status-late">
                            早退
                          </span>
                        )}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-text-primary">{record.work_hours ?? '—'}</td>
                  </tr>
                  {relatedChanges && relatedChanges.length > 0 && (
                    <tr className="border-b border-border-subtle last:border-0 bg-surface-800/30">
                      <td colSpan={showUser ? 7 : 5} className="space-y-1 px-4 py-2">
                        {relatedChanges.map((change) => (
                          <ChangeEntry key={`${change.source}-${change.request_id}`} change={change} />
                        ))}
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
