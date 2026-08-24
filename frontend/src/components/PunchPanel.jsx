import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAttendance } from '../hooks/useAttendance.js';
import { TodayStatusCard } from './TodayStatusCard.jsx';
import { PunchOutConfirmDialog } from './PunchOutConfirmDialog.jsx';
import { getSettings } from '../api/settings.api.js';

const LATE_PUNCH_OUT_HOUR = 19;
const LUNCH_BREAK_MS = 60 * 60 * 1000;
const OVERTIME_REST_MS = 30 * 60 * 1000;
const MIN_OVERTIME_MS = 30 * 60 * 1000;

function timeStringToMs(timeString) {
  const [h, m, s = '0'] = timeString.split(':').map(Number);
  return (h * 3600 + m * 60 + Number(s)) * 1000;
}

// 與後端 attendance.py 的 compute_normal_work_end()／compute_overtime_eligible_start()
// 採同一套邏輯（固定 12:00–13:00 午休；批次三 #16 才改浮動，此處刻意維持與目前後端
// 行為一致），純粹是「下班打卡前」用來預估是否還值得顯示加班選項的客戶端估算——
// 正式的加班時數與門檻判斷仍以後端為準，這裡算錯了頂多是多顯示/少顯示一顆按鈕。
function estimateOvertimeEligibleMs(punchInTime, settings) {
  const punchIn = new Date(punchInTime);
  const targetMs = Math.max(
    timeStringToMs(settings.work_end_time) - timeStringToMs(settings.work_start_time) - LUNCH_BREAK_MS,
    0
  );
  const punchDate = punchIn.toLocaleDateString('en-CA', { timeZone: 'Asia/Taipei' });
  const lunchStart = new Date(`${punchDate}T12:00:00+08:00`);
  const lunchEnd = new Date(`${punchDate}T13:00:00+08:00`);

  let normalEnd;
  if (punchIn >= lunchEnd) {
    normalEnd = new Date(punchIn.getTime() + targetMs);
  } else if (punchIn >= lunchStart) {
    normalEnd = new Date(lunchEnd.getTime() + targetMs);
  } else {
    const beforeLunchMs = lunchStart.getTime() - punchIn.getTime();
    normalEnd = beforeLunchMs >= targetMs ? new Date(punchIn.getTime() + targetMs) : new Date(lunchEnd.getTime() + (targetMs - beforeLunchMs));
  }

  return normalEnd.getTime() + OVERTIME_REST_MS;
}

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
  const [settings, setSettings] = useState(null);

  useEffect(() => {
    let cancelled = false;
    // 讀取失敗時保持 settings 為 null：canApplyOvertime 的計算已對此保守地預設為
    // true（顯示按鈕），不影響下班打卡本身的主要流程。
    getSettings()
      .then((data) => {
        if (!cancelled) setSettings(data.settings);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-6 text-text-secondary">載入中...</div>;
  }

  const canPunchIn = !today?.has_punched_in;
  const canPunchOut = today?.has_punched_in && !today?.has_punched_out;

  // 距離加班起算點的可加班時間是否 ≥ 30 分鐘（見批次二 #15）：非工作日沒有「正常工時」，
  // 起算點就是上班時間本身；設定尚未載入時保守顯示（避免載入瞬間的假陰性）。
  const canApplyOvertime = (() => {
    if (!today?.punch_in_time) return true;
    if (!settings) return true;
    const eligibleStartMs =
      today.is_workday === false ? new Date(today.punch_in_time).getTime() : estimateOvertimeEligibleMs(today.punch_in_time, settings);
    return Date.now() - eligibleStartMs >= MIN_OVERTIME_MS;
  })();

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
          canApplyOvertime={canApplyOvertime}
        />
      )}
    </div>
  );
}
