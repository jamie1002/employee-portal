import { useEffect, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { RoleGate } from '../../components/RoleGate.jsx';
import { getExportPreview, downloadExportXlsx } from '../../api/export.api.js';
import { getDepartments } from '../../api/users.api.js';

// 與後端 app/schemas/export.py 的 EXPORT_COLUMNS 一致：欄位鍵與中文表頭固定對應，
// 展示用途不另建「查詢可選欄位」的專屬 API，維護時兩邊一起改即可。
const KIND_OPTIONS = [
  { value: 'employees', label: '員工資訊' },
  { value: 'attendance', label: '出勤紀錄' },
  { value: 'room-bookings', label: '場地借用' },
];

const COLUMNS_BY_KIND = {
  employees: [
    ['employee_no', '員工編號'],
    ['name', '姓名'],
    ['email', '電子郵件'],
    ['role', '角色'],
    ['department_name', '部門'],
    ['hire_date', '到職日'],
    ['extension_number', '分機'],
  ],
  attendance: [
    ['user_name', '姓名'],
    ['department_name', '部門'],
    ['punch_date', '日期'],
    ['punch_in_time', '上班時間'],
    ['punch_out_time', '下班時間'],
    ['status', '狀態'],
    ['work_hours', '工時'],
  ],
  'room-bookings': [
    ['room_name', '場地'],
    ['booked_by_name', '借用人'],
    ['title', '用途'],
    ['start_time', '開始時間'],
    ['end_time', '結束時間'],
    ['status', '狀態'],
  ],
};

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

function ExportPageContent() {
  const { user } = useAuth();
  const isAdmin = user.role === 'admin';

  const [kind, setKind] = useState('employees');
  const [selectedColumns, setSelectedColumns] = useState(() => COLUMNS_BY_KIND.employees.map(([key]) => key));
  const [departmentId, setDepartmentId] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [departments, setDepartments] = useState([]);
  const [preview, setPreview] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!isAdmin) return;
    getDepartments().then((data) => setDepartments(data.departments));
  }, [isAdmin]);

  useEffect(() => {
    setSelectedColumns(COLUMNS_BY_KIND[kind].map(([key]) => key));
    setPreview(null);
  }, [kind]);

  function buildFilters() {
    const filters = {};
    if (isAdmin && departmentId) filters.department_id = Number(departmentId);
    if (kind !== 'employees') {
      if (startDate) filters.start_date = startDate;
      if (endDate) filters.end_date = endDate;
    }
    return filters;
  }

  function toggleColumn(key) {
    setSelectedColumns((prev) =>
      prev.includes(key) ? prev.filter((c) => c !== key) : [...prev, key]
    );
  }

  async function handlePreview() {
    setIsLoading(true);
    setError(null);
    try {
      const data = await getExportPreview(kind, buildFilters(), selectedColumns);
      setPreview(data);
    } catch (err) {
      setError(err.response?.data?.error?.message || '預覽失敗，請稍後再試');
    } finally {
      setIsLoading(false);
    }
  }

  async function handleDownload() {
    setIsDownloading(true);
    setError(null);
    try {
      const blob = await downloadExportXlsx(kind, buildFilters(), selectedColumns);
      downloadBlob(blob, `${kind}.xlsx`);
    } catch (err) {
      setError(err.response?.data?.error?.message || '下載失敗，請稍後再試');
    } finally {
      setIsDownloading(false);
    }
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">匯出報表</h2>
      <p className="text-sm text-text-secondary">
        選擇欲匯出的資料類型與欄位，先預覽再下載 .xlsx（僅提供 .xlsx 單一格式，見 README 技術決策）。
      </p>

      <div className="glass-panel space-y-4 rounded-xl p-4">
        <div className="flex flex-wrap gap-4">
          <label className="flex flex-col gap-1 text-xs text-text-muted">
            資料類型
            <select
              value={kind}
              onChange={(e) => setKind(e.target.value)}
              className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
            >
              {KIND_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>

          {isAdmin && (
            <label className="flex flex-col gap-1 text-xs text-text-muted">
              部門（留空＝全公司）
              <select
                value={departmentId}
                onChange={(e) => setDepartmentId(e.target.value)}
                className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
              >
                <option value="">全公司</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          {!isAdmin && (
            <p className="self-end text-xs text-text-muted">
              主管身分僅能匯出所屬部門資料，範圍由後端強制限定。
            </p>
          )}

          {kind !== 'employees' && (
            <>
              <label className="flex flex-col gap-1 text-xs text-text-muted">
                起始日期
                <input
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
                />
              </label>
              <label className="flex flex-col gap-1 text-xs text-text-muted">
                結束日期
                <input
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
                />
              </label>
            </>
          )}
        </div>

        <div>
          <p className="mb-1 text-xs text-text-muted">欄位</p>
          <div className="flex flex-wrap gap-3">
            {COLUMNS_BY_KIND[kind].map(([key, label]) => (
              <label key={key} className="flex items-center gap-1.5 text-sm text-text-secondary">
                <input
                  type="checkbox"
                  checked={selectedColumns.includes(key)}
                  onChange={() => toggleColumn(key)}
                />
                {label}
              </label>
            ))}
          </div>
        </div>

        <div className="flex gap-2">
          <button
            type="button"
            disabled={isLoading || selectedColumns.length === 0}
            onClick={handlePreview}
            className="rounded-lg border border-accent-500 px-4 py-2 text-sm text-accent-400 hover:bg-surface-800 disabled:opacity-50"
          >
            {isLoading ? '預覽中...' : '預覽'}
          </button>
          <button
            type="button"
            disabled={isDownloading || selectedColumns.length === 0}
            onClick={handleDownload}
            className="rounded-lg bg-accent-500 px-4 py-2 text-sm font-medium text-surface-950 disabled:opacity-50"
          >
            {isDownloading ? '下載中...' : '下載 .xlsx'}
          </button>
        </div>

        {error && <p className="text-sm text-status-danger">{error}</p>}
      </div>

      {preview && (
        <div className="glass-panel overflow-x-auto rounded-xl">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-border-subtle text-text-muted">
                {preview.columns.map((c) => (
                  <th key={c.key} className="px-4 py-3">
                    {c.label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {preview.rows.map((row, i) => (
                <tr key={i} className="border-b border-border-subtle last:border-0">
                  {row.map((cell, j) => (
                    <td key={j} className="px-4 py-3 text-text-secondary">
                      {cell ?? '—'}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          {preview.rows.length === 0 && (
            <p className="p-4 text-center text-text-muted">查無資料</p>
          )}
        </div>
      )}
    </div>
  );
}

export function ExportPage() {
  return (
    <RoleGate roles={['admin', 'manager']}>
      <ExportPageContent />
    </RoleGate>
  );
}
