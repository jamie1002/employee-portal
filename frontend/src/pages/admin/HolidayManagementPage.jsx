import { useEffect, useRef, useState } from 'react';
import { getHolidays, createHoliday, deleteHoliday } from '../../api/holidays.api.js';
import { RoleGate } from '../../components/RoleGate.jsx';

const DEFAULT_ERROR_MESSAGE = '操作失敗，請稍後再試';
const EMPTY_FORM = { holiday_date: '', name: '' };

function HolidayManagementContent() {
  const [holidays, setHolidays] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const isSubmittingRef = useRef(false);

  useEffect(() => {
    let cancelled = false;
    getHolidays()
      .then((data) => {
        if (!cancelled) setHolidays(data.holidays);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSubmit(event) {
    event.preventDefault();
    if (isSubmittingRef.current) return;

    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setError(null);
    try {
      const { holiday } = await createHoliday(form);
      setHolidays((prev) => [...prev, holiday].sort((a, b) => a.holiday_date.localeCompare(b.holiday_date)));
      setForm(EMPTY_FORM);
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  }

  async function handleDelete(date) {
    try {
      await deleteHoliday(date);
      setHolidays((prev) => prev.filter((h) => h.holiday_date !== date));
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
    }
  }

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>;
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">國定假日管理</h2>
      <p className="text-sm text-text-secondary">
        政府年度行事曆需每年公告，本系統不自動抓取，請於年初手動維護當年度國定假日。
      </p>

      <form onSubmit={handleSubmit} className="glass-panel grid gap-3 rounded-xl p-4 sm:grid-cols-3">
        <input
          type="date"
          value={form.holiday_date}
          onChange={(e) => setForm({ ...form, holiday_date: e.target.value })}
          disabled={isSubmitting}
          required
          className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
        />
        <input
          placeholder="假日名稱"
          value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })}
          disabled={isSubmitting}
          required
          className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={isSubmitting}
          className="rounded-lg bg-accent-500 px-4 py-2 text-sm font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50"
        >
          {isSubmitting ? '新增中...' : '新增假日'}
        </button>
        {error && <p className="text-sm text-status-danger sm:col-span-3">{error}</p>}
      </form>

      <div className="glass-panel overflow-x-auto rounded-xl">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-border-subtle text-text-muted">
              <th className="px-4 py-3">日期</th>
              <th className="px-4 py-3">名稱</th>
              <th className="px-4 py-3">操作</th>
            </tr>
          </thead>
          <tbody>
            {holidays.map((h) => (
              <tr key={h.holiday_date} className="border-b border-border-subtle last:border-0">
                <td className="px-4 py-3 text-text-primary">{h.holiday_date}</td>
                <td className="px-4 py-3 text-text-secondary">{h.name}</td>
                <td className="px-4 py-3">
                  <button
                    type="button"
                    onClick={() => handleDelete(h.holiday_date)}
                    className="rounded-lg border border-status-danger px-3 py-1 text-xs text-status-danger hover:bg-surface-800"
                  >
                    刪除
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function HolidayManagementPage() {
  return (
    <RoleGate roles={['admin']}>
      <HolidayManagementContent />
    </RoleGate>
  );
}
