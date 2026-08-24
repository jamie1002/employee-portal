import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext.jsx';
import { AboutModal } from '../components/AboutModal.jsx';

const DEMO_ACCOUNTS = [
  { icon: '👑', label: '管理者 Admin', email: 'admin@demo.com', password: 'Admin123!' },
  { icon: '👔', label: '部門主管 Manager', email: 'manager@demo.com', password: 'Manager123!' },
  { icon: '💻', label: '一般員工 Employee', email: 'employee@demo.com', password: 'Employee123!' },
];

const DEFAULT_ERROR_MESSAGE = '登入失敗，請稍後再試';

export function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showAbout, setShowAbout] = useState(false);
  // React 的 setState 是否已提交無法在同一個事件迴圈內同步觀察到，
  // 用 ref 做「檢查並設定」才能保證連續兩次點擊不會同時通過guard（state 只負責畫面上的 disabled 呈現）。
  const isSubmittingRef = useRef(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  async function performLogin(loginEmail, loginPassword) {
    if (isSubmittingRef.current) return;

    isSubmittingRef.current = true;
    setError(null);
    setIsSubmitting(true);
    try {
      const loggedInUser = await login(loginEmail, loginPassword);
      if (loggedInUser.is_first_login) {
        // 剛才登入成功用的密碼必然就是「舊密碼」，直接帶入改密碼頁，
        // 訪客（尤其透過一鍵代入按鈕進來的）不必回頭查文件才知道要填什麼。
        navigate('/change-password', { replace: true, state: { prefillOldPassword: loginPassword } });
      } else {
        navigate('/dashboard', { replace: true });
      }
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    performLogin(email, password);
  }

  function handleQuickLogin(account) {
    setEmail(account.email);
    setPassword(account.password);
    performLogin(account.email, account.password);
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-8">
      <div className="glass-panel rounded-xl p-8 max-w-md w-full">
        <div className="flex items-start justify-between">
          <div>
            <h1 className="text-2xl font-semibold text-accent-400">Employee Portal</h1>
            <p className="mt-1 text-text-secondary">企業員工管理與出勤系統</p>
          </div>
          <button
            type="button"
            onClick={() => setShowAbout(true)}
            className="whitespace-nowrap rounded-lg border border-border-subtle px-3 py-1.5 text-xs text-text-secondary hover:border-accent-500 hover:text-text-primary"
          >
            查看專案說明
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="email" className="mb-1 block text-sm text-text-secondary">
              電子郵件
            </label>
            <input
              id="email"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              disabled={isSubmitting}
              required
              className="w-full rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-text-primary focus:border-accent-500 focus:outline-none disabled:opacity-50"
            />
          </div>

          <div>
            <label htmlFor="password" className="mb-1 block text-sm text-text-secondary">
              密碼
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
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
            {isSubmitting ? '登入中...' : '登入'}
          </button>
        </form>

        <div className="mt-6 space-y-2 border-t border-border-subtle pt-4">
          <p className="mb-2 text-xs text-text-muted">
            一鍵代入測試帳號（展示環境資料為所有訪客共用，會定期自動重置）
          </p>
          {DEMO_ACCOUNTS.map((account) => (
            <button
              key={account.email}
              type="button"
              disabled={isSubmitting}
              onClick={() => handleQuickLogin(account)}
              className="flex w-full items-center gap-2 rounded-lg border border-border-subtle px-3 py-2 text-sm text-text-secondary hover:border-accent-500 hover:text-text-primary disabled:opacity-50"
            >
              <span aria-hidden="true">{account.icon}</span>
              <span>{account.label}</span>
            </button>
          ))}
        </div>
      </div>

      {showAbout && <AboutModal onClose={() => setShowAbout(false)} />}
    </div>
  );
}
