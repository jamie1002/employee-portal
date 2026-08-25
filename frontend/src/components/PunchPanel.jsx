import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAttendance } from '../hooks/useAttendance.js';
import { TodayStatusCard } from './TodayStatusCard.jsx';
import { PunchOutConfirmDialog } from './PunchOutConfirmDialog.jsx';

const LATE_PUNCH_OUT_HOUR = 19;
const MIN_OVERTIME_MS = 30 * 60 * 1000;

// hour12:false 在午夜會回傳 "24" 而非 "0"（見 backend/src/utils/datetime.js 的同款陷阱），
// 這裡只用來判斷「是否 >= 19 點」，24 一律視為 0 點才正確。傳入的是後端回應的
// punch_out_time（展示虛擬時鐘的值），不是瀏覽器真實時間——這是 v1.4 需求五.1 的修正：
// 舊版用 new Date() 讀真實時間判斷是否要跳彈窗，虛擬時鐘撥到 21:00 時瀏覽器真實時間
// 通常還沒到 19 點，彈窗永遠不會跳出來。
function taipeiHour(isoString) {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Taipei',
    hour: '2-digit',
    hour12: false,
  }).formatToParts(new Date(isoString));
  const raw = parts.find((p) => p.type === 'hour')?.value ?? '0';
  return raw === '24' ? 0 : Number(raw);
}

// 加班是否值得顯示「前往申請」選項：後端下班打卡回應已直接帶 overtime_eligible_start
// （见 attendance.py 的 compute_overtime_eligible_start()，已涵蓋浮動午休與請假交互影響），
// 不需要再由前端重算一次午休、正常工時等邏輯——舊版的客戶端複刻本就容易與後端規則
// 脫節（見 v1.3 遺留的固定 12:00–13:00 午休估算，批次三 #16 改浮動後就已經錯誤）。
function hasEnoughOvertime(attendance) {
  if (!attendance?.overtime_eligible_start || !attendance?.punch_out_time) return true;
  const diffMs = new Date(attendance.punch_out_time).getTime() - new Date(attendance.overtime_eligible_start).getTime();
  return diffMs >= MIN_OVERTIME_MS;
}

export function PunchPanel() {
  const { today, isLoading, isSubmitting, error, punchIn, punchOut } = useAttendance();
  const navigate = useNavigate();
  const [lateAttendance, setLateAttendance] = useState(null);
  const [holidayNotice, setHolidayNotice] = useState(false);

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-6 text-text-secondary">載入中...</div>;
  }

  const canPunchIn = !today?.has_punched_in;
  const canPunchOut = today?.has_punched_in && !today?.has_punched_out;

  // v1.4 需求五.1：改為「先完成下班打卡、再詢問這段時間的歸屬」——SPEC §4.1 本來就規定
  // 兩種選擇都會完成下班打卡（出勤紀錄須反映真實下班時間），不該為了等使用者選完
  // 才打卡，讓當天出勤停留在「有上班沒下班」的不完整狀態；同時徹底移除依賴瀏覽器
  // 真實時間的判斷，一律以打卡完成後、後端回傳的 punch_out_time（虛擬時鐘）為準。
  async function handlePunchOutClick() {
    const attendance = await punchOut();
    if (!attendance) return;

    if (attendance.is_workday === false) {
      setHolidayNotice(true);
    }
    if (taipeiHour(attendance.punch_out_time) >= LATE_PUNCH_OUT_HOUR) {
      setLateAttendance(attendance);
    }
  }

  function handleApplyOvertime() {
    if (!lateAttendance) return;
    navigate('/requests/overtime/new', {
      state: {
        prefillStartTime: lateAttendance.overtime_eligible_start,
        prefillEndTime: lateAttendance.punch_out_time,
        prefillReason: '延遲下班加班申請',
      },
    });
    setLateAttendance(null);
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

      {lateAttendance && (
        <PunchOutConfirmDialog
          onDismiss={() => setLateAttendance(null)}
          onApplyOvertime={handleApplyOvertime}
          canApplyOvertime={hasEnoughOvertime(lateAttendance)}
        />
      )}
    </div>
  );
}
