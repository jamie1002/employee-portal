import { useState } from 'react';
import { RequestStatusBadge } from './RequestStatusBadge.jsx';

function formatDateTime(isoString) {
  if (!isoString) return '—';
  return new Date(isoString).toLocaleString('zh-TW', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Taipei',
  });
}

// 狀態欄位可點擊展開，顯示送出時間、審核者姓名、審核時間、駁回備註（欄位皆已存在於
// punch_requests/leave_requests/overtime_requests，這裡純粹是前端呈現，不需新增後端邏輯）。
export function RequestStatusCell({ request }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div>
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="flex items-center gap-1 text-left"
      >
        <RequestStatusBadge status={request.status} />
        <span className="text-xs text-text-muted">{expanded ? '收合 ▲' : '詳情 ▼'}</span>
      </button>

      {expanded && (
        <dl className="mt-2 space-y-1 text-xs text-text-secondary">
          <div className="flex gap-2">
            <dt className="text-text-muted">送出時間：</dt>
            <dd>{formatDateTime(request.created_at)}</dd>
          </div>
          {request.status !== 'pending' && (
            <>
              <div className="flex gap-2">
                <dt className="text-text-muted">審核者：</dt>
                <dd>{request.reviewer_name ?? '—'}</dd>
              </div>
              <div className="flex gap-2">
                <dt className="text-text-muted">審核時間：</dt>
                <dd>{formatDateTime(request.reviewed_at)}</dd>
              </div>
              {request.status === 'rejected' && (
                <div className="flex gap-2">
                  <dt className="text-text-muted">駁回備註：</dt>
                  <dd>{request.review_note ?? '—'}</dd>
                </div>
              )}
            </>
          )}
        </dl>
      )}
    </div>
  );
}
