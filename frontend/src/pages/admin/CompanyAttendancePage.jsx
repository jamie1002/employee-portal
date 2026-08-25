import { useEffect, useState } from 'react';
import { getCompanyRecords } from '../../api/attendance.api.js';
import { getUsers, getDepartments } from '../../api/users.api.js';
import { AttendanceTable } from '../../components/AttendanceTable.jsx';
import { RoleGate } from '../../components/RoleGate.jsx';

function CompanyAttendanceContent() {
  const [records, setRecords] = useState([]);
  const [userId, setUserId] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [users, setUsers] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  // v1.4 需求三.1：篩選改用下拉選單，資料來源與員工資訊頁／匯出報表頁共用同一組 API，
  // 避免使用者手動輸入不存在的 ID 導致篩選結果誤判為「查無資料」。
  useEffect(() => {
    getUsers().then((data) => setUsers(data.users));
    getDepartments().then((data) => setDepartments(data.departments));
  }, []);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    getCompanyRecords({
      user_id: userId || undefined,
      department_id: departmentId || undefined,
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
  }, [userId, departmentId]);

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">全公司出勤</h2>

      <div className="glass-panel flex flex-wrap items-end gap-4 rounded-xl p-4">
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
            {users.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="departmentId" className="mb-1 block text-xs text-text-muted">
            部門
          </label>
          <select
            id="departmentId"
            value={departmentId}
            onChange={(event) => setDepartmentId(event.target.value)}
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
