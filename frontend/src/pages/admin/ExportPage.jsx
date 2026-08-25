import { useEffect, useState } from 'react';
import { useAuth } from '../../context/AuthContext.jsx';
import { RoleGate } from '../../components/RoleGate.jsx';
import { getExportPreview, downloadExportXlsx } from '../../api/export.api.js';
import { getDepartments, getUsers } from '../../api/users.api.js';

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
    ['employee_no', '員工編號'],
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
    ['department_name', '部門'],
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
  const isManager = user.role === 'manager';

  const [kind, setKind] = useState('employees');
  const [selectedColumns, setSelectedColumns] = useState(() => COLUMNS_BY_KIND.employees.map(([key]) => key));
  const [departmentId, setDepartmentId] = useState('');
  const [userId, setUserId] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [rawAttendance, setRawAttendance] = useState(false);
  const [departments, setDepartments] = useState([]);
  const [users, setUsers] = useState([]);
  const [preview, setPreview] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [error, setError] = useState(null);

  // v1.4 需求二.1：manager 匯出場地借用不受部門限制，可自由選擇部門篩選，
  // 所以 manager 也需要部門清單（GET /departments 對 admin／manager 皆開放）。
  useEffect(() => {
    if (!isAdmin && !isManager) return;
    getDepartments().then((data) => setDepartments(data.departments));
  }, [isAdmin, isManager]);

  // v1.4 需求一.2：出勤紀錄篩選細化至單一員工，需要員工清單供下拉選擇。
  // GET /users 對任何已登入角色開放（見 §4.7 員工資訊為全公司通訊錄用途）；
  // manager 的下拉選項在渲染時再限縮為同部門成員，不需要另外呼叫受限的 API。
  useEffect(() => {
    if (kind !== 'attendance' || users.length > 0) return;
    getUsers().then((data) => setUsers(data.users));
  }, [kind, users.length]);

  useEffect(() => {
    setSelectedColumns(COLUMNS_BY_KIND[kind].map(([key]) => key));
    setPreview(null);
    setUserId('');
    setRawAttendance(false);
  }, [kind]);

  // manager 匯出出勤／員工資訊時範圍由後端強制限定為所屬部門，不提供部門下拉；
  // 匯出場地借用則不受限，比照 admin 提供完整部門下拉。
  const showDepartmentFilter = isAdmin || (isManager && kind === 'room-bookings');
  const isManagerRestricted = isManager && kind !== 'room-bookings';
  const employeeOptions = isManager ? users.filter((u) => u.department_id === user.department_id) : users;

  function buildFilters() {
    const filters = {};
    if (showDepartmentFilter && departmentId) filters.department_id = Number(departmentId);
    if (kind !== 'employees') {
      if (startDate) filters.start_date = startDate;
      if (endDate) filters.end_date = endDate;
    }
    if (kind === 'attendance') {
      if (userId) filters.user_id = Number(userId);
      if (rawAttendance) filters.raw = true;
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
        <div className="flex flex-wrap items-end gap-4">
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

          {showDepartmentFilter && (
            <label className="flex flex-col gap-1 text-xs text-text-muted">
              部門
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
          {isManagerRestricted && (
            <p className="self-end text-xs text-text-muted">
              主管身分僅能匯出所屬部門資料，範圍由後端強制限定。
            </p>
          )}

          {kind === 'attendance' && (
            <label className="flex flex-col gap-1 text-xs text-text-muted">
              員工（留空＝{isManager ? '所屬部門全部' : '全公司'}）
              <select
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
              >
                <option value="">{isManager ? '所屬部門全部' : '全公司'}</option>
                {employeeOptions.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name}
                  </option>
                ))}
              </select>
            </label>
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

        {kind === 'attendance' && (
          <div>
            <label className="flex items-center gap-1.5 text-sm text-text-secondary">
              <input
                type="checkbox"
                checked={rawAttendance}
                onChange={(e) => setRawAttendance(e.target.checked)}
              />
              匯出原始出勤資料（上／下班時間改為補打卡覆蓋前的原始打卡時間）
            </label>
            <p className="mt-1 text-xs text-text-muted">
              勾選後僅「上班時間」「下班時間」兩欄改為原始值；「狀態」「工時」欄位一律為修正後結果
              （系統未落地保存補打卡覆蓋前的狀態與工時）。
            </p>
          </div>
        )}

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
