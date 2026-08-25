export const STATUS_LABEL = {
  normal: '正常',
  late: '遲到',
  absent: '缺勤',
  holiday_work: '假日出勤',
  on_leave: '請假',
};

export const STATUS_CLASS = {
  normal: 'text-accent-400 border-accent-400',
  late: 'text-status-late border-status-late',
  absent: 'text-status-danger border-status-danger',
  holiday_work: 'text-purple-400 border-purple-400',
  on_leave: 'text-blue-400 border-blue-400',
};

// v1.5：出勤狀態徽章的共用呈現規則，供 TodayStatusCard／AttendanceTable 共用，
// 避免各自實作出現不一致的顯示邏輯。
//
// - status === 'normal' 且同時有早退／未打下班卡時，不再顯示「正常」徽章——
//   「正常」與「早退」同時出現會讓使用者無法判斷這天到底算不算異常
//   （這正是使用者回報的原始 bug：正常跟早退同時顯示）。
// - 其餘狀態（遲到、缺勤等）不受影響，可以跟早退／未打下班卡並列顯示
//   （例如「遲到」＋「早退」）。
export function AttendanceStatusBadges({ status, isEarlyLeave = false, isMissingPunchOut = false }) {
  const showStatusBadge = status && !(status === 'normal' && (isEarlyLeave || isMissingPunchOut));

  return (
    <span className="flex flex-wrap gap-1">
      {showStatusBadge && (
        <span className={`rounded-full border px-2 py-0.5 text-xs ${STATUS_CLASS[status] ?? ''}`}>
          {STATUS_LABEL[status] ?? status}
        </span>
      )}
      {isEarlyLeave && (
        <span className="rounded-full border border-status-late px-2 py-0.5 text-xs text-status-late">
          早退
        </span>
      )}
      {isMissingPunchOut && (
        <span className="rounded-full border border-status-danger px-2 py-0.5 text-xs text-status-danger">
          未打下班卡
        </span>
      )}
    </span>
  );
}
