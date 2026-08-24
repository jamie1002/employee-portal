import { useEffect, useState } from 'react';
import { getCompanyRecords } from '../../api/attendance.api.js';
import { AttendanceTable } from '../../components/AttendanceTable.jsx';
import { RoleGate } from '../../components/RoleGate.jsx';

function CompanyAttendanceContent() {
  const [records, setRecords] = useState([]);
  const [userId, setUserId] = useState('');
  const [departmentId, setDepartmentId] = useState('');
  const [isLoading, setIsLoading] = useState(true);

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
            使用者 ID
          </label>
          <input
            id="userId"
            type="number"
            value={userId}
            onChange={(event) => setUserId(event.target.value)}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          />
        </div>
        <div>
          <label htmlFor="departmentId" className="mb-1 block text-xs text-text-muted">
            部門 ID
          </label>
          <input
            id="departmentId"
            type="number"
            value={departmentId}
            onChange={(event) => setDepartmentId(event.target.value)}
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
