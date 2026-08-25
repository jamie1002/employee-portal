import { useEffect, useMemo, useRef, useState } from 'react';
import { getUsers, createUser, updateUser, deleteUser, getDepartments } from '../../api/users.api.js';
import { RoleGate } from '../../components/RoleGate.jsx';
import { useAuth } from '../../context/AuthContext.jsx';

const ROLE_LABEL = { admin: '系統管理者', manager: '部門主管', employee: '一般員工' };
const ROLES = ['admin', 'manager', 'employee'];
// 建立／編輯表單不提供 admin 選項：系統為唯一管理者設計，後端 SINGLE_ADMIN_ONLY／
// LAST_ADMIN_PROTECTED 仍是最後防線，前端僅是不讓使用者走進一條必然被拒絕的路徑。
const SELECTABLE_ROLES = ['manager', 'employee'];
const DEFAULT_ERROR_MESSAGE = '操作失敗，請稍後再試';

const EMPTY_CREATE_FORM = { name: '', email: '', role: 'employee', department_id: '', password: '' };

function CreateUserForm({ departments, onCreated }) {
  const [form, setForm] = useState(EMPTY_CREATE_FORM);
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const isSubmittingRef = useRef(false);

  async function handleSubmit(event) {
    event.preventDefault();
    if (isSubmittingRef.current) return;

    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setError(null);
    try {
      const { user } = await createUser({
        ...form,
        department_id: form.department_id ? Number(form.department_id) : null,
      });
      setForm(EMPTY_CREATE_FORM);
      onCreated(user);
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="glass-panel grid gap-3 rounded-xl p-4 sm:grid-cols-2 lg:grid-cols-5">
      <input
        placeholder="姓名"
        value={form.name}
        onChange={(e) => setForm({ ...form, name: e.target.value })}
        disabled={isSubmitting}
        required
        className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
      />
      <input
        placeholder="電子郵件"
        type="email"
        value={form.email}
        onChange={(e) => setForm({ ...form, email: e.target.value })}
        disabled={isSubmitting}
        required
        className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
      />
      <select
        value={form.role}
        onChange={(e) => setForm({ ...form, role: e.target.value })}
        disabled={isSubmitting}
        className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
      >
        {SELECTABLE_ROLES.map((role) => (
          <option key={role} value={role}>
            {ROLE_LABEL[role]}
          </option>
        ))}
      </select>
      <select
        value={form.department_id}
        onChange={(e) => setForm({ ...form, department_id: e.target.value })}
        disabled={isSubmitting}
        className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
      >
        <option value="">未指定部門</option>
        {departments.map((dept) => (
          <option key={dept.id} value={dept.id}>
            {dept.name}
          </option>
        ))}
      </select>
      <input
        placeholder="初始密碼（至少 8 碼）"
        type="text"
        value={form.password}
        onChange={(e) => setForm({ ...form, password: e.target.value })}
        disabled={isSubmitting}
        required
        minLength={8}
        className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
      />

      {error && <p className="text-sm text-status-danger sm:col-span-2 lg:col-span-5">{error}</p>}

      <button
        type="submit"
        disabled={isSubmitting}
        className="rounded-lg bg-accent-500 px-4 py-2 text-sm font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50 sm:col-span-2 lg:col-span-5"
      >
        {isSubmitting ? '建立中...' : '建立員工帳號'}
      </button>
    </form>
  );
}

function UserRow({ user, departments, canManage, onUpdated, onDeleted }) {
  const [isEditing, setIsEditing] = useState(false);
  const [form, setForm] = useState({
    name: user.name,
    email: user.email,
    role: user.role,
    department_id: user.department_id ?? '',
    extension_number: user.extension_number ?? '',
    hire_date: user.hire_date ?? '',
  });
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSave() {
    setIsSubmitting(true);
    setError(null);
    try {
      const { user: updated } = await updateUser(user.id, {
        ...form,
        department_id: form.department_id ? Number(form.department_id) : null,
      });
      onUpdated(updated);
      setIsEditing(false);
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleDelete() {
    setIsSubmitting(true);
    setError(null);
    try {
      await deleteUser(user.id);
      onDeleted(user.id);
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
      setConfirmingDelete(false);
    } finally {
      setIsSubmitting(false);
    }
  }

  if (isEditing) {
    return (
      <tr className="border-b border-border-subtle">
        <td className="px-4 py-2 text-text-secondary">{user.employee_no ?? '—'}</td>
        <td className="px-4 py-2">
          <input
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-2 py-1 text-sm text-text-primary"
          />
        </td>
        <td className="px-4 py-2">
          <input
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-2 py-1 text-sm text-text-primary"
          />
        </td>
        <td className="px-4 py-2">
          <select
            value={form.role}
            onChange={(e) => setForm({ ...form, role: e.target.value })}
            className="rounded-lg border border-border-subtle bg-surface-900 px-2 py-1 text-sm text-text-primary"
          >
            {SELECTABLE_ROLES.map((role) => (
              <option key={role} value={role}>
                {ROLE_LABEL[role]}
              </option>
            ))}
          </select>
        </td>
        <td className="px-4 py-2">
          <select
            value={form.department_id}
            onChange={(e) => setForm({ ...form, department_id: e.target.value })}
            className="rounded-lg border border-border-subtle bg-surface-900 px-2 py-1 text-sm text-text-primary"
          >
            <option value="">未指定</option>
            {departments.map((dept) => (
              <option key={dept.id} value={dept.id}>
                {dept.name}
              </option>
            ))}
          </select>
        </td>
        <td className="px-4 py-2">
          <input
            placeholder="分機"
            value={form.extension_number}
            onChange={(e) => setForm({ ...form, extension_number: e.target.value })}
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-2 py-1 text-sm text-text-primary"
          />
        </td>
        <td className="px-4 py-2">
          <input
            type="date"
            value={form.hire_date}
            onChange={(e) => setForm({ ...form, hire_date: e.target.value })}
            className="rounded-lg border border-border-subtle bg-surface-900 px-2 py-1 text-sm text-text-primary"
          />
        </td>
        <td className="space-x-2 px-4 py-2">
          <button
            type="button"
            disabled={isSubmitting}
            onClick={handleSave}
            className="rounded-lg bg-accent-500 px-3 py-1 text-xs font-medium text-surface-950 disabled:opacity-50"
          >
            儲存
          </button>
          <button
            type="button"
            onClick={() => setIsEditing(false)}
            className="rounded-lg border border-border-subtle px-3 py-1 text-xs text-text-secondary"
          >
            取消
          </button>
          {error && <span className="block text-xs text-status-danger">{error}</span>}
        </td>
      </tr>
    );
  }

  return (
    <tr className="border-b border-border-subtle last:border-0">
      <td className="px-4 py-3 text-text-secondary">{user.employee_no ?? '—'}</td>
      <td className="px-4 py-3 text-text-primary">{user.name}</td>
      <td className="px-4 py-3 text-text-secondary">{user.email}</td>
      <td className="px-4 py-3 text-text-secondary">{ROLE_LABEL[user.role] ?? user.role}</td>
      <td className="px-4 py-3 text-text-secondary">{user.department_name ?? '—'}</td>
      <td className="px-4 py-3 text-text-secondary">{user.extension_number ?? '—'}</td>
      <td className="px-4 py-3 text-text-secondary">{user.hire_date ?? '—'}</td>
      {canManage && user.role === 'admin' && (
        <td className="px-4 py-3 text-xs text-text-muted">系統管理者帳號不提供編輯入口</td>
      )}
      {canManage && user.role !== 'admin' && (
        <td className="space-x-2 px-4 py-3">
          <button
            type="button"
            onClick={() => setIsEditing(true)}
            className="rounded-lg border border-border-subtle px-3 py-1 text-xs text-text-secondary hover:text-text-primary"
          >
            編輯
          </button>
          {confirmingDelete ? (
            <>
              <button
                type="button"
                disabled={isSubmitting}
                onClick={handleDelete}
                className="rounded-lg bg-status-danger px-3 py-1 text-xs font-medium text-surface-950 disabled:opacity-50"
              >
                確認刪除
              </button>
              <button
                type="button"
                onClick={() => setConfirmingDelete(false)}
                className="rounded-lg border border-border-subtle px-3 py-1 text-xs text-text-secondary"
              >
                取消
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => setConfirmingDelete(true)}
              className="rounded-lg border border-status-danger px-3 py-1 text-xs text-status-danger hover:bg-surface-800"
            >
              刪除
            </button>
          )}
          {error && <span className="block text-xs text-status-danger">{error}</span>}
        </td>
      )}
    </tr>
  );
}

function UserManagementContent() {
  const { user: currentUser } = useAuth();
  const isAdmin = currentUser.role === 'admin';
  // GET /api/departments 對 employee 回 403（見 SPEC §3 RBAC 矩陣，部門管理僅 admin／manager
  // 可查）。員工資訊頁的員工資訊本身對所有角色開放，部門篩選器只是輔助功能，故只在
  // admin／manager 才嘗試查詢與顯示，避免 employee 打這支 API 必然得到的 403。
  const canViewDepartments = currentUser.role === 'admin' || currentUser.role === 'manager';
  const [users, setUsers] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);
  const [departmentFilter, setDepartmentFilter] = useState('');
  const [roleFilter, setRoleFilter] = useState('');

  useEffect(() => {
    let cancelled = false;

    // 用 allSettled 而非 all：department 查詢對 employee 必然 403，不該讓它拖垮 users 的載入
    // （見 design 決策：員工資訊頁員工看不到的成因排查）。
    Promise.allSettled([getUsers(), canViewDepartments ? getDepartments() : Promise.resolve(null)])
      .then(([usersResult, departmentsResult]) => {
        if (cancelled) return;

        if (usersResult.status === 'fulfilled') {
          setUsers(usersResult.value.users);
        } else {
          setLoadError(usersResult.reason?.response?.data?.error?.message || '員工資訊載入失敗，請稍後再試');
        }

        if (departmentsResult.status === 'fulfilled' && departmentsResult.value) {
          setDepartments(departmentsResult.value.departments);
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [canViewDepartments]);

  function handleCreated(user) {
    setUsers((prev) => [...prev, user]);
  }

  function handleUpdated(updated) {
    setUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
  }

  function handleDeleted(id) {
    setUsers((prev) => prev.filter((u) => u.id !== id));
  }

  const filteredUsers = useMemo(() => {
    return users.filter((u) => {
      if (departmentFilter && String(u.department_id ?? '') !== departmentFilter) return false;
      if (roleFilter && u.role !== roleFilter) return false;
      return true;
    });
  }, [users, departmentFilter, roleFilter]);

  // v1.4 需求二.2：employee 角色沒有 GET /departments 的權限，改從已載入的 users
  // 陣列推導部門篩選選項（department_id + department_name 去重）——資料本來就在
  // users 清單裡（每筆 user 已透過後端 join 帶回所屬部門名稱），不需要因此多放寬
  // 一支僅供輔助篩選使用的 API 權限。
  const departmentOptions = useMemo(() => {
    if (canViewDepartments) return departments;
    const seen = new Map();
    for (const u of users) {
      if (u.department_id != null && !seen.has(u.department_id)) {
        seen.set(u.department_id, u.department_name);
      }
    }
    return Array.from(seen, ([id, name]) => ({ id, name }));
  }, [canViewDepartments, departments, users]);

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>;
  }

  if (loadError) {
    return <div className="glass-panel rounded-xl p-8 text-center text-status-danger">{loadError}</div>;
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">員工資訊</h2>

      <RoleGate roles={['admin']}>
        <CreateUserForm departments={departments} onCreated={handleCreated} />
      </RoleGate>

      <div className="flex flex-wrap gap-3">
        <select
          value={departmentFilter}
          onChange={(e) => setDepartmentFilter(e.target.value)}
          className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
        >
          <option value="">全部部門</option>
          {departmentOptions.map((dept) => (
            <option key={dept.id} value={String(dept.id)}>
              {dept.name}
            </option>
          ))}
        </select>
        <select
          value={roleFilter}
          onChange={(e) => setRoleFilter(e.target.value)}
          className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
        >
          <option value="">全部職位</option>
          {ROLES.map((role) => (
            <option key={role} value={role}>
              {ROLE_LABEL[role]}
            </option>
          ))}
        </select>
      </div>

      <div className="glass-panel overflow-x-auto rounded-xl">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-border-subtle text-text-muted">
              <th className="px-4 py-3">員工編號</th>
              <th className="px-4 py-3">姓名</th>
              <th className="px-4 py-3">電子郵件</th>
              <th className="px-4 py-3">職位</th>
              <th className="px-4 py-3">部門</th>
              <th className="px-4 py-3">分機</th>
              <th className="px-4 py-3">到職日</th>
              {isAdmin && <th className="px-4 py-3">操作</th>}
            </tr>
          </thead>
          <tbody>
            {filteredUsers.map((user) => (
              <UserRow
                key={user.id}
                user={user}
                departments={departments}
                canManage={isAdmin}
                onUpdated={handleUpdated}
                onDeleted={handleDeleted}
              />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function UserManagementPage() {
  return <UserManagementContent />;
}
