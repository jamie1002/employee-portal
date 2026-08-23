import { useEffect, useRef, useState } from 'react';
import { getDepartments, createDepartment, updateDepartment, deleteDepartment, getUsers } from '../../api/users.api.js';
import { RoleGate } from '../../components/RoleGate.jsx';

const DEFAULT_ERROR_MESSAGE = '操作失敗，請稍後再試';
const EMPTY_FORM = { name: '', manager_id: '' };

function eligibleManagers(users) {
  return users.filter((u) => u.role === 'manager' || u.role === 'admin');
}

function CreateDepartmentForm({ managers, onCreated }) {
  const [form, setForm] = useState(EMPTY_FORM);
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
      const { department } = await createDepartment({
        name: form.name,
        manager_id: form.manager_id ? Number(form.manager_id) : null,
      });
      setForm(EMPTY_FORM);
      onCreated(department);
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="glass-panel grid gap-3 rounded-xl p-4 sm:grid-cols-3">
      <input
        placeholder="部門名稱"
        value={form.name}
        onChange={(e) => setForm({ ...form, name: e.target.value })}
        disabled={isSubmitting}
        required
        className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
      />
      <select
        value={form.manager_id}
        onChange={(e) => setForm({ ...form, manager_id: e.target.value })}
        disabled={isSubmitting}
        className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary disabled:opacity-50"
      >
        <option value="">未指定主管</option>
        {managers.map((m) => (
          <option key={m.id} value={m.id}>
            {m.name}
          </option>
        ))}
      </select>
      <button
        type="submit"
        disabled={isSubmitting}
        className="rounded-lg bg-accent-500 px-4 py-2 text-sm font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50"
      >
        {isSubmitting ? '建立中...' : '建立部門'}
      </button>

      {error && <p className="text-sm text-status-danger sm:col-span-3">{error}</p>}
    </form>
  );
}

function DepartmentRow({ department, managers, onUpdated, onDeleted }) {
  const [isEditing, setIsEditing] = useState(false);
  const [form, setForm] = useState({ name: department.name, manager_id: department.manager_id ?? '' });
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSave() {
    setIsSubmitting(true);
    setError(null);
    try {
      const { department: updated } = await updateDepartment(department.id, {
        name: form.name,
        manager_id: form.manager_id ? Number(form.manager_id) : null,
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
      await deleteDepartment(department.id);
      onDeleted(department.id);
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
        <td className="px-4 py-2">
          <input
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="w-full rounded-lg border border-border-subtle bg-surface-900 px-2 py-1 text-sm text-text-primary"
          />
        </td>
        <td className="px-4 py-2">
          <select
            value={form.manager_id}
            onChange={(e) => setForm({ ...form, manager_id: e.target.value })}
            className="rounded-lg border border-border-subtle bg-surface-900 px-2 py-1 text-sm text-text-primary"
          >
            <option value="">未指定</option>
            {managers.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name}
              </option>
            ))}
          </select>
        </td>
        <td className="px-4 py-2 text-text-secondary">{department.member_count}</td>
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
      <td className="px-4 py-3 text-text-primary">{department.name}</td>
      <td className="px-4 py-3 text-text-secondary">{department.manager_name ?? '—'}</td>
      <td className="px-4 py-3 text-text-secondary">{department.member_count}</td>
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
    </tr>
  );
}

function DepartmentContent() {
  const [departments, setDepartments] = useState([]);
  const [users, setUsers] = useState([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getDepartments(), getUsers()])
      .then(([departmentsData, usersData]) => {
        if (cancelled) return;
        setDepartments(departmentsData.departments);
        setUsers(usersData.users);
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const managers = eligibleManagers(users);

  function handleCreated(department) {
    setDepartments((prev) => [...prev, { ...department, manager_name: null, member_count: 0 }]);
  }

  function handleUpdated(updated) {
    setDepartments((prev) => prev.map((d) => (d.id === updated.id ? { ...d, ...updated } : d)));
  }

  function handleDeleted(id) {
    setDepartments((prev) => prev.filter((d) => d.id !== id));
  }

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>;
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">部門管理</h2>

      <CreateDepartmentForm managers={managers} onCreated={handleCreated} />

      <div className="glass-panel overflow-x-auto rounded-xl">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-border-subtle text-text-muted">
              <th className="px-4 py-3">部門名稱</th>
              <th className="px-4 py-3">主管</th>
              <th className="px-4 py-3">成員人數</th>
              <th className="px-4 py-3">操作</th>
            </tr>
          </thead>
          <tbody>
            {departments.map((department) => (
              <DepartmentRow
                key={department.id}
                department={department}
                managers={managers}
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

export function DepartmentPage() {
  return (
    <RoleGate roles={['admin']}>
      <DepartmentContent />
    </RoleGate>
  );
}
