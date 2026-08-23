import { PunchPanel } from '../components/PunchPanel.jsx';
import { useAuth } from '../context/AuthContext.jsx';

export function DashboardPage() {
  const { user } = useAuth();

  return (
    <div className="space-y-6">
      <div className="glass-panel rounded-xl p-8">
        <h2 className="text-xl font-semibold text-text-primary">歡迎回來，{user.name}</h2>
        <p className="mt-2 text-text-secondary">在下方直接進行今日打卡，其餘功能請由左側選單進入。</p>
      </div>

      <PunchPanel />
    </div>
  );
}
