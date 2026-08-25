// v1.5：集中的日期時間格式化工具，統一原本散落在 AttendanceTable.jsx／
// TodayStatusCard.jsx／MyRequestsPage.jsx／RequestStatusCell.jsx／
// MonthlyAttendanceSummary.jsx 五處、彼此不完全一致的 formatDateTime()／
// formatTime() 重複定義（其中 RequestStatusCell.jsx 帶年份、其餘四處不帶年份，
// 是導致同一份「申請中」清單裡日期格式不統一的根因之一）。

const TIMEZONE = 'Asia/Taipei';

export function formatTime(isoString) {
  if (!isoString) return '—';
  return new Date(isoString).toLocaleTimeString('zh-TW', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: TIMEZONE,
  });
}

// withYear：預設不帶年份（沿用多數既有呼叫端的簡潔呈現）；
// RequestStatusCell.jsx 的審核明細需要完整年份時傳 { withYear: true }。
export function formatDateTime(isoString, { withYear = false } = {}) {
  if (!isoString) return '—';
  return new Date(isoString).toLocaleString('zh-TW', {
    ...(withYear ? { year: 'numeric' } : {}),
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: TIMEZONE,
  });
}

export function taipeiDateKey(isoString) {
  return new Date(isoString).toLocaleDateString('en-CA', { timeZone: TIMEZONE });
}
