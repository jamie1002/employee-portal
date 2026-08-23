import { useEffect, useState } from 'react';
import { getMyRecords } from '../api/attendance.api.js';
import { AttendanceTable } from '../components/AttendanceTable.jsx';

const PAGE_SIZE = 10;

export function AttendancePage() {
  const [records, setRecords] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    getMyRecords({
      start_date: startDate || undefined,
      end_date: endDate || undefined,
      page,
      page_size: PAGE_SIZE,
    })
      .then((data) => {
        if (cancelled) return;
        setRecords(data.records);
        setTotal(data.total);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [startDate, endDate, page]);

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">出勤紀錄</h2>

      <div className="glass-panel flex flex-wrap items-end gap-4 rounded-xl p-4">
        <div>
          <label htmlFor="startDate" className="mb-1 block text-xs text-text-muted">
            起始日期
          </label>
          <input
            id="startDate"
            type="date"
            value={startDate}
            onChange={(event) => {
              setPage(1);
              setStartDate(event.target.value);
            }}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          />
        </div>
        <div>
          <label htmlFor="endDate" className="mb-1 block text-xs text-text-muted">
            結束日期
          </label>
          <input
            id="endDate"
            type="date"
            value={endDate}
            onChange={(event) => {
              setPage(1);
              setEndDate(event.target.value);
            }}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          />
        </div>
      </div>

      {isLoading ? (
        <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>
      ) : (
        <AttendanceTable records={records} />
      )}

      <div className="flex items-center justify-between text-sm text-text-secondary">
        <span>共 {total} 筆</span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => p - 1)}
            className="rounded-lg border border-border-subtle px-3 py-1 disabled:opacity-50"
          >
            上一頁
          </button>
          <span>
            {page} / {totalPages}
          </span>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => setPage((p) => p + 1)}
            className="rounded-lg border border-border-subtle px-3 py-1 disabled:opacity-50"
          >
            下一頁
          </button>
        </div>
      </div>
    </div>
  );
}
