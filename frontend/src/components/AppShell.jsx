import { NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import { RoleGate } from './RoleGate.jsx';
import { DemoResetButton } from './DemoResetButton.jsx';
import { DemoClockControl } from './DemoClockControl.jsx';

const ROLE_LABEL = {
  admin: '系統管理者',
  manager: '部門主管',
  employee: '一般員工',
};

// 後續模組（requests-workflow、venue-booking、demo-and-deploy）
// 會補上對應路由；此處先依 SPEC.md §3 RBAC 矩陣建立導覽項目與角色可見性。
const NAV_ITEMS = [
  { to: '/dashboard', label: '首頁', roles: ['admin', 'manager', 'employee'] },
  { to: '/attendance', label: '出勤紀錄', roles: ['admin', 'manager', 'employee'] },
  { to: '/leave-balance', label: '假別', roles: ['admin', 'manager', 'employee'] },
  { to: '/requests', label: '我的申請', roles: ['admin', 'manager', 'employee'] },
  { to: '/venue', label: '場地借用', roles: ['admin', 'manager', 'employee'] },
  { to: '/approvals', label: '審核中心', roles: ['admin', 'manager'] },
  { to: '/admin/employees', label: '員工資訊', roles: ['admin', 'manager', 'employee'] },
  { to: '/admin/departments', label: '部門管理', roles: ['admin'] },
  { to: '/admin/holidays', label: '國定假日', roles: ['admin'] },
  { to: '/admin/attendance', label: '全公司出勤', roles: ['admin'] },
  { to: '/admin/settings', label: '系統設定', roles: ['admin'] },
  { to: '/admin/schema', label: '資料庫結構', roles: ['admin'] },
  { to: '/admin/exports', label: '匯出報表', roles: ['admin', 'manager'] },
];

export function AppShell() {
  const { user, logout } = useAuth();
  const visibleNavItems = NAV_ITEMS.filter((item) => item.roles.includes(user.role));

  return (
    <div className="min-h-screen flex">
      <aside className="w-56 shrink-0 border-r border-border-subtle bg-surface-900 p-4">
        <p className="mb-6 text-lg font-semibold text-accent-400">Employee Portal</p>
        <nav className="space-y-1">
          {visibleNavItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `block rounded-lg px-3 py-2 text-sm ${
                  isActive
                    ? 'bg-surface-700 text-accent-400'
                    : 'text-text-secondary hover:bg-surface-800 hover:text-text-primary'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <div className="flex flex-1 flex-col">
        <header className="flex items-center justify-between gap-3 border-b border-border-subtle bg-surface-900 px-6 py-3">
          <DemoClockControl />
          <div className="flex items-center gap-3">
            <RoleGate roles={['admin']}>
              <DemoResetButton />
            </RoleGate>
            <span className="text-sm text-text-primary">{user.name}</span>
            <span className="rounded-full border border-accent-500 px-2 py-0.5 text-xs text-accent-400">
              {ROLE_LABEL[user.role]}
            </span>
            <button
              type="button"
              onClick={logout}
              className="text-sm text-text-secondary hover:text-status-danger"
            >
              登出
            </button>
          </div>
        </header>

        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
