import { useAttendance } from '../hooks/useAttendance.js';
import { TodayStatusCard } from './TodayStatusCard.jsx';

export function PunchPanel() {
  const { today, isLoading, isSubmitting, error, punchIn, punchOut } = useAttendance();

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-6 text-text-secondary">載入中...</div>;
  }

  const canPunchIn = !today?.has_punched_in;
  const canPunchOut = today?.has_punched_in && !today?.has_punched_out;

  return (
    <div className="space-y-4">
      <TodayStatusCard today={today} />

      <div className="glass-panel rounded-xl p-6">
        {error && <p className="mb-3 text-sm text-status-danger">{error}</p>}
        <div className="flex gap-3">
          <button
            type="button"
            onClick={punchIn}
            disabled={!canPunchIn || isSubmitting}
            className="flex-1 rounded-lg bg-accent-500 py-2 font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50"
          >
            {isSubmitting ? '處理中...' : '上班打卡'}
          </button>
          <button
            type="button"
            onClick={punchOut}
            disabled={!canPunchOut || isSubmitting}
            className="flex-1 rounded-lg border border-accent-500 py-2 font-medium text-accent-400 hover:bg-surface-800 disabled:opacity-50"
          >
            {isSubmitting ? '處理中...' : '下班打卡'}
          </button>
        </div>
      </div>
    </div>
  );
}
