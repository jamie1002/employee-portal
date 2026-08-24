import { PunchPanel } from '../components/PunchPanel.jsx';
import { MonthlyAttendanceSummary } from '../components/MonthlyAttendanceSummary.jsx';
import { LeaveQuotaSummary } from '../components/LeaveQuotaSummary.jsx';
import { useAuth } from '../context/AuthContext.jsx';

export function DashboardPage() {
  const { user } = useAuth();

  return (
    <div className="space-y-6">
      <div className="glass-panel rounded-xl p-8">
        <h2 className="text-xl font-semibold text-text-primary">歡迎回來，{user.name}</h2>
      </div>

      <PunchPanel />
      <MonthlyAttendanceSummary />
      <LeaveQuotaSummary />
    </div>
  );
}
