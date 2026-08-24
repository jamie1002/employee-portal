import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAttendance } from '../hooks/useAttendance.js';
import { TodayStatusCard } from './TodayStatusCard.jsx';
import { PunchOutConfirmDialog } from './PunchOutConfirmDialog.jsx';

const LATE_PUNCH_OUT_HOUR = 19;

// hour12:false 在午夜會回傳 "24" 而非 "0"（見 backend/src/utils/datetime.js 的同款陷阱），
// 這裡只用來判斷「是否 >= 19 點」，24 一律視為 0 點才正確。
function isPastLatePunchOutHour() {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Taipei',
    hour: '2-digit',
    hour12: false,
  }).formatToParts(new Date());
  const raw = parts.find((p) => p.type === 'hour')?.value ?? '0';
  const hour = raw === '24' ? 0 : Number(raw);
  return hour >= LATE_PUNCH_OUT_HOUR;
}

export function PunchPanel() {
  const { today, isLoading, isSubmitting, error, punchIn, punchOut } = useAttendance();
  const navigate = useNavigate();
  const [showConfirm, setShowConfirm] = useState(false);
  const [holidayNotice, setHolidayNotice] = useState(false);

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-6 text-text-secondary">載入中...</div>;
  }

  const canPunchIn = !today?.has_punched_in;
  const canPunchOut = today?.has_punched_in && !today?.has_punched_out;

  // 兩種選擇都會實際完成下班打卡（出勤紀錄要反映真實下班時間），差別只在於
  // 是否接著導向加班申請頁——不能為了「等使用者選完才打卡」而讓當天出勤停留在
  // 「有上班沒下班」的不完整狀態。
  async function completePunchOut() {
    const attendance = await punchOut();
    setShowConfirm(false);
    if (attendance?.is_workday === false) {
      setHolidayNotice(true);
    }
    return attendance;
  }

  function handlePunchOutClick() {
    if (isPastLatePunchOutHour()) {
      setShowConfirm(true);
      return;
    }
    completePunchOut();
  }

  async function handleApplyOvertime() {
    const attendance = await completePunchOut();
    if (attendance) {
      navigate('/requests/overtime/new', {
        state: {
          prefillStartTime: attendance.overtime_eligible_start,
          prefillEndTime: attendance.punch_out_time,
          prefillReason: '延遲下班加班申請',
        },
      });
    }
  }

  return (
    <div className="space-y-4">
      {holidayNotice && (
        <div className="glass-panel rounded-xl border border-purple-400/40 p-4 text-sm text-purple-300">
          今天是非上班日，這段時間若要認列加班，記得另外送出加班申請。
          <button
            type="button"
            onClick={() => navigate('/requests/overtime/new')}
            className="ml-2 underline hover:text-purple-200"
          >
            立即申請
          </button>
        </div>
      )}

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
            onClick={handlePunchOutClick}
            disabled={!canPunchOut || isSubmitting}
            className="flex-1 rounded-lg border border-accent-500 py-2 font-medium text-accent-400 hover:bg-surface-800 disabled:opacity-50"
          >
            {isSubmitting ? '處理中...' : '下班打卡'}
          </button>
        </div>
      </div>

      <TodayStatusCard today={today} />

      {showConfirm && (
        <PunchOutConfirmDialog
          isSubmitting={isSubmitting}
          onPersonalReason={completePunchOut}
          onApplyOvertime={handleApplyOvertime}
          onClose={() => setShowConfirm(false)}
        />
      )}
    </div>
  );
}
