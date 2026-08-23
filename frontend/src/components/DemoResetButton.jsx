import { useRef, useState } from 'react';
import { resetDemoData } from '../api/demo.api.js';
import { useAuth } from '../context/AuthContext.jsx';

const DEFAULT_ERROR_MESSAGE = '重置失敗，請稍後再試';

function formatSummary(counts) {
  return Object.entries(counts)
    .map(([table, count]) => `${table}：${count}`)
    .join('、');
}

/**
 * 二次確認 → 執行中停用並顯示進度 → 成功後顯示筆數摘要並強制登出導向登入頁
 * （見 design 決策 2：重置後 is_first_login 回到 true，但當前 token 與 user 物件仍是舊值，
 * 直接登出比等待下一次 /me 才導向改密碼頁更乾淨）。
 */
export function DemoResetButton() {
  const [isConfirming, setIsConfirming] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [summary, setSummary] = useState(null);
  const isSubmittingRef = useRef(false);
  const { logout } = useAuth();

  async function handleConfirm() {
    if (isSubmittingRef.current) return;

    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setError(null);
    try {
      const { counts } = await resetDemoData();
      setSummary(formatSummary(counts));
      logout();
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
      setIsSubmitting(false);
      setIsConfirming(false);
      isSubmittingRef.current = false;
    }
  }

  if (summary) {
    return (
      <p className="rounded-lg border border-accent-500 px-3 py-2 text-xs text-accent-400">
        展示資料已重置：{summary}
      </p>
    );
  }

  if (isConfirming) {
    return (
      <div className="space-y-2 rounded-lg border border-status-danger p-3">
        <p className="text-xs text-text-secondary">
          確定要重置展示資料嗎？此操作將清除所有非種子資料，且無法復原。
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            disabled={isSubmitting}
            onClick={handleConfirm}
            className="rounded-lg bg-status-danger px-3 py-1 text-xs font-medium text-surface-950 disabled:opacity-50"
          >
            {isSubmitting ? '重置中...' : '確認重置'}
          </button>
          <button
            type="button"
            disabled={isSubmitting}
            onClick={() => setIsConfirming(false)}
            className="rounded-lg border border-border-subtle px-3 py-1 text-xs text-text-secondary disabled:opacity-50"
          >
            取消
          </button>
        </div>
        {error && <p className="text-xs text-status-danger">{error}</p>}
      </div>
    );
  }

  return (
    <button
      type="button"
      onClick={() => setIsConfirming(true)}
      className="rounded-lg border border-status-danger px-3 py-2 text-xs text-status-danger hover:bg-surface-800"
    >
      重置展示資料
    </button>
  );
}
