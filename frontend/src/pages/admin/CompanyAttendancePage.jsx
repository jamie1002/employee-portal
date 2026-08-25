import { useEffect, useState } from 'react';
import { getCompanyRecords } from '../../api/attendance.api.js';
import { getUsers, getDepartments } from '../../api/users.api.js';
import { AttendanceTable } from '../../components/AttendanceTable.jsx';
import { RoleGate } from '../../components/RoleGate.jsx';

// v1.5：狀態篩選比對的是「生效值」（見後端 attendance_effective.py），
// early_leave／missing_punch_out 是衍生判定，不是 status 欄位本身的列舉值。
const STATUS_OPTIONS = [
  { value: '', label: '全部狀態' },
  { value: 'normal', label: '正常' },
  { value: 'late', label: '遲到' },
  { value: 'absent', label: '缺勤' },
  { value: 'holiday_work', label: '假日出勤' },
  { value: 'on_leave', label: '請假' },
  { value: 'early_leave', label: '早退' },
  { value: 'missing_punch_out', label: '未打下班卡' },
];

function CompanyAttendanceContent() {
  const [records, setRecords] = useState([]);
  const [userId, setUserId] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [status, setStatus] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [users, setUsers] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  // v1.4 需求三.1：篩選改用下拉選單，資料來源與員工資訊頁／匯出報表頁共用同一組 API，
  // 避免使用者手動輸入不存在的 ID 導致篩選結果誤判為「查無資料」。
  useEffect(() => {
    getUsers().then((data) => setUsers(data.users));
    getDepartments().then((data) => setDepartments(data.departments));
  }, []);

  // v1.6：使用者下拉改為隨已選部門連動——選了部門就只列該部門員工，選「全公司」
  // 才列出全部人（實測回報：目前選了部門後，員工下拉仍列出全公司所有人）。
  const employeeOptions = departmentId
    ? users.filter((u) => String(u.department_id) === String(departmentId))
    : users;

  function handleDepartmentChange(nextDepartmentId) {
    setDepartmentId(nextDepartmentId);
    const stillValid =
      !nextDepartmentId || users.some((u) => String(u.id) === String(userId) && String(u.department_id) === String(nextDepartmentId));
    if (!stillValid) setUserId('');
  }

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    getCompanyRecords({
      user_id: userId || undefined,
      department_id: departmentId || undefined,
      status: status || undefined,
      start_date: startDate || undefined,
      end_date: endDate || undefined,
    })
      .then((data) => {
        if (!cancelled) setRecords(data.records);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [userId, departmentId, status, startDate, endDate]);

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">全公司出勤</h2>

      <div className="glass-panel flex flex-wrap items-end gap-4 rounded-xl p-4">
        <div>
          <label htmlFor="departmentId" className="mb-1 block text-xs text-text-muted">
            部門
          </label>
          <select
            id="departmentId"
            value={departmentId}
            onChange={(event) => handleDepartmentChange(event.target.value)}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          >
            <option value="">全公司</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="userId" className="mb-1 block text-xs text-text-muted">
            使用者
          </label>
          <select
            id="userId"
            value={userId}
            onChange={(event) => setUserId(event.target.value)}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          >
            <option value="">全部使用者</option>
            {employeeOptions.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="status" className="mb-1 block text-xs text-text-muted">
            狀態
          </label>
          <select
            id="status"
            value={status}
            onChange={(event) => setStatus(event.target.value)}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="startDate" className="mb-1 block text-xs text-text-muted">
            起始日期
          </label>
          <input
            id="startDate"
            type="date"
            value={startDate}
            onChange={(event) => setStartDate(event.target.value)}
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
            onChange={(event) => setEndDate(event.target.value)}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          />
        </div>
      </div>

      {isLoading ? (
        <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>
      ) : (
        <AttendanceTable
          records={records}
          showUser
          filters={{ user_id: userId || undefined, department_id: departmentId || undefined }}
        />
      )}
    </div>
  );
}

export function CompanyAttendancePage() {
  return (
    <RoleGate roles={['admin']}>
      <CompanyAttendanceContent />
    </RoleGate>
  );
}
