import { useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { changePassword as changePasswordApi } from '../api/auth.api.js';
import { useAuth } from '../context/AuthContext.jsx';

// 與後端 backend/src/validators/auth.schema.js 的 PASSWORD_RULE_MESSAGE 完全一致，
// 兩處不同步會讓使用者收到矛盾提示（見 design 決策 6 附帶說明）。
const PASSWORD_RULE_MESSAGE = '新密碼至少需 8 碼，且需同時包含英文字母與數字';
const DEFAULT_ERROR_MESSAGE = '修改密碼失敗，請稍後再試';

export function ChangePasswordPage() {
  const location = useLocation();
  const [oldPassword, setOldPassword] = useState(location.state?.prefillOldPassword ?? '');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const isSubmittingRef = useRef(false);
  const { refreshUser, logout } = useAuth();
  const navigate = useNavigate();

  async function handleSubmit(event) {
    event.preventDefault();
    if (isSubmittingRef.current) return;

    setError(null);

    if (newPassword !== confirmPassword) {
      setError('兩次輸入的新密碼不一致');
      return;
    }

    isSubmittingRef.current = true;
    setIsSubmitting(true);
    try {
      await changePasswordApi(oldPassword, newPassword);
      await refreshUser();
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-8">
      <div className="glass-panel rounded-xl p-8 max-w-md w-full">
        <h1 className="text-xl font-semibold text-accent-400">修改密碼</h1>
        <p className="mt-1 text-sm text-text-secondary">首次登入須先設定新密碼才能繼續使用系統。</p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="oldPassword" className="mb-1 block text-sm text-text-secondary">
              舊密碼
            </label>
            <input
              id="oldPassword"
              type="password"
              autoComplete="current-password"
              value={oldPassword}
              onChange={(event) => setOldPassword(event.target.value)}
              disabled={isSubmitting}
              required
              className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-text-primary focus:border-accent-500 focus:outline-none disabled:opacity-50"
            />
          </div>

          <div>
            <label htmlFor="newPassword" className="mb-1 block text-sm text-text-secondary">
              新密碼
            </label>
            <input
              id="newPassword"
              type="password"
              autoComplete="new-password"
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              disabled={isSubmitting}
              required
              className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-text-primary focus:border-accent-500 focus:outline-none disabled:opacity-50"
            />
            <p className="mt-1 text-xs text-text-muted">{PASSWORD_RULE_MESSAGE}</p>
          </div>

          <div>
            <label htmlFor="confirmPassword" className="mb-1 block text-sm text-text-secondary">
              確認新密碼
            </label>
            <input
              id="confirmPassword"
              type="password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              disabled={isSubmitting}
              required
              className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-text-primary focus:border-accent-500 focus:outline-none disabled:opacity-50"
            />
          </div>

          {error && <p className="text-sm text-status-danger">{error}</p>}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-lg bg-accent-500 py-2 font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50"
          >
            {isSubmitting ? '送出中...' : '確認修改'}
          </button>
        </form>

        <button
          type="button"
          onClick={logout}
          disabled={isSubmitting}
          className="mt-4 w-full text-center text-sm text-text-muted hover:text-text-secondary disabled:opacity-50"
        >
          不想修改密碼？登出並換其他帳號
        </button>
      </div>
    </div>
  );
}
