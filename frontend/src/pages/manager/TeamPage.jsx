import { useEffect, useState } from 'react';
import { getUsers } from '../../api/users.api.js';
import { RoleGate } from '../../components/RoleGate.jsx';

const ROLE_LABEL = { admin: '系統管理者', manager: '部門主管', employee: '一般員工' };

// 唯讀的部門成員檢視：僅呼叫 GET /api/users，不提供建立、修改、刪除操作
// （見 spec：主管頁面唯讀，manager 的查詢範圍已在後端服務層限縮為自身部門）。
function TeamContent() {
  const [users, setUsers] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    getUsers()
      .then((data) => {
        if (!cancelled) setUsers(data.users);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>;
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">部門成員</h2>

      <div className="glass-panel overflow-x-auto rounded-xl">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-border-subtle text-text-muted">
              <th className="px-4 py-3">姓名</th>
              <th className="px-4 py-3">電子郵件</th>
              <th className="px-4 py-3">角色</th>
            </tr>
          </thead>
          <tbody>
            {users.map((user) => (
              <tr key={user.id} className="border-b border-border-subtle last:border-0">
                <td className="px-4 py-3 text-text-primary">{user.name}</td>
                <td className="px-4 py-3 text-text-secondary">{user.email}</td>
                <td className="px-4 py-3 text-text-secondary">{ROLE_LABEL[user.role] ?? user.role}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function TeamPage() {
  return (
    <RoleGate roles={['manager']}>
      <TeamContent />
    </RoleGate>
  );
}
