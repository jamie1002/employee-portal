import { useEffect, useState } from 'react';

function App() {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const base = import.meta.env.VITE_API_BASE_URL || '/api';
    fetch(`${base}/health`)
      .then((res) => res.json())
      .then(setHealth)
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div className="min-h-screen flex items-center justify-center p-8">
      <div className="glass-panel rounded-xl p-8 max-w-md w-full">
        <h1 className="text-2xl font-semibold text-accent-400">Employee Portal</h1>
        <p className="mt-1 text-text-secondary">企業員工管理與出勤系統</p>

        <div className="mt-6 border-t border-border-subtle pt-4">
          <p className="text-sm text-text-muted mb-2">後端健康檢查狀態</p>
          {error && <p className="text-status-danger">連線失敗：{error}</p>}
          {!error && !health && <p className="text-text-secondary">檢查中...</p>}
          {health && (
            <div className="text-sm space-y-1">
              <p>
                狀態：<span className="text-status-normal">{health.status}</span>
              </p>
              <p>
                資料庫：<span className="text-status-normal">{health.database}</span>
              </p>
              <p className="text-text-muted">{health.serverTime}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default App;
