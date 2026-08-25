import { useEffect, useRef, useState } from 'react';
import { getDemoClock, setDemoClock } from '../api/demoClock.api.js';

const TAIPEI_OFFSET_MS = 8 * 60 * 60 * 1000; // 台灣全年無日光節約時間，固定 UTC+8。
const MIN_LOCAL = '2026-08-24T00:00';
const MAX_LOCAL = '2026-08-31T23:59';

// datetime-local 的 value 沒有時區概念，這裡刻意把它當成「台北當地時間」而非瀏覽器本地時區，
// 因為整個 App 的營業邏輯（打卡、請假、假日判定）都是以 Asia/Taipei 為準（見 SPEC 時區決策）。
function utcIsoToTaipeiLocalInput(isoString) {
  const utcMs = new Date(isoString).getTime();
  const taipei = new Date(utcMs + TAIPEI_OFFSET_MS);
  return taipei.toISOString().slice(0, 16);
}

function taipeiLocalInputToUtcIso(localValue) {
  const asIfUtc = new Date(`${localValue}:00.000Z`);
  return new Date(asIfUtc.getTime() - TAIPEI_OFFSET_MS).toISOString();
}

function formatDisplay(isoString) {
  const taipeiLocal = utcIsoToTaipeiLocalInput(isoString);
  return taipeiLocal.replace('T', ' ');
}

/**
 * 展示用虛擬時鐘控制元件（批次三 #19）：任何已登入角色皆可調整，僅限展示視窗
 * 2026-08-24～08-31，超出範圍的值後端會自動 clamp，不會回傳錯誤。
 */
export function DemoClockControl() {
  const [virtualNowIso, setVirtualNowIso] = useState(null);
  const [draft, setDraft] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState(null);
  const isMountedRef = useRef(true);

  useEffect(() => {
    isMountedRef.current = true;
    getDemoClock()
      .then(({ virtual_now }) => {
        if (!isMountedRef.current) return;
        setVirtualNowIso(virtual_now);
        setDraft(utcIsoToTaipeiLocalInput(virtual_now));
      })
      .catch(() => {
        if (isMountedRef.current) setError('無法讀取展示時鐘');
      });
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  async function handleApply() {
    if (!draft) return;
    setIsSaving(true);
    setError(null);
    try {
      await setDemoClock(taipeiLocalInputToUtcIso(draft));
      // v1.4 需求五.2：套用後整頁重新載入。畫面上幾乎每個元件（今日打卡狀態、
      // 本月出勤總覽等）都只在掛載時抓一次資料，時鐘一經調整就會跟展示虛擬時鐘
      // 的新值脫節（例如切到隔日後 has_punched_in 仍是舊值，導致無法再打卡）；
      // 逐一幫每個元件加訂閱、重新整理的成本遠高於直接重新整理整頁。
      window.location.reload();
    } catch (err) {
      setError(err.response?.data?.error?.message || '設定失敗，請稍後再試');
      setIsSaving(false);
    }
  }

  if (virtualNowIso === null && !error) {
    return null;
  }

  return (
    <div className="flex items-center gap-2 rounded-lg border border-accent-500/40 bg-surface-900 px-3 py-1.5 text-xs">
      <span aria-hidden="true" className="text-base leading-none text-accent-400">
        🕐
      </span>
      <span className="text-text-secondary">展示時鐘</span>
      {virtualNowIso && <span className="font-mono text-accent-400">{formatDisplay(virtualNowIso)}</span>}
      <input
        type="datetime-local"
        value={draft}
        min={MIN_LOCAL}
        max={MAX_LOCAL}
        onChange={(e) => setDraft(e.target.value)}
        className="[color-scheme:dark] rounded border border-border-strong bg-surface-950 px-1.5 py-0.5 text-text-primary"
      />
      <button
        type="button"
        disabled={isSaving}
        onClick={handleApply}
        className="rounded bg-accent-500 px-3 py-1 font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50"
      >
        {isSaving ? '設定中...' : '套用'}
      </button>
      {error && <span className="text-status-danger">{error}</span>}
    </div>
  );
}
