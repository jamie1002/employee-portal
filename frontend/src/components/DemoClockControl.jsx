import { useEffect, useRef, useState } from 'react';
import { setDemoClock } from '../api/demoClock.api.js';
import { useVirtualClock } from '../hooks/useVirtualClock.js';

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
 *
 * v1.6：顯示值改接 useVirtualClock()，每秒隨真實時間走動——舊版只在掛載時
 * fetch 一次就凍結，展示時鐘顯示的時間會逐漸落後於伺服器實際使用的虛擬時間
 * （實測回報：登入時顯示 09:08，停留數分鐘後打卡卻記錄成 09:12）。
 */
export function DemoClockControl() {
  const virtualNow = useVirtualClock();
  const [draft, setDraft] = useState('');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState(null);
  // 輸入框的草稿值只在第一次取得虛擬時鐘時帶入預設值，之後不隨每秒的走動覆寫
  // ——否則使用者正要調整時間時，草稿會被每秒的新值打斷。
  const draftInitializedRef = useRef(false);

  useEffect(() => {
    if (!virtualNow || draftInitializedRef.current) return;
    draftInitializedRef.current = true;
    setDraft(utcIsoToTaipeiLocalInput(virtualNow.toISOString()));
  }, [virtualNow]);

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

  if (virtualNow === null && !error) {
    return null;
  }

  return (
    <div className="flex items-center gap-2 rounded-lg border border-accent-500/40 bg-surface-900 px-3 py-1.5 text-xs">
      <span aria-hidden="true" className="text-base leading-none text-accent-400">
        🕐
      </span>
      <span className="text-text-secondary">展示時鐘</span>
      {virtualNow && <span className="font-mono text-accent-400">{formatDisplay(virtualNow.toISOString())}</span>}
      {/* v1.6：拿掉原本的 [color-scheme:dark]——那會讓瀏覽器把日曆／時鐘圖示預設畫成
          淺色，疊上 index.css 新增的全域 filter: invert(1) 會被反轉回深色、
          在深色底板上又變得看不清楚。現在跟其餘所有 date/time 輸入框一樣，
          只靠那條全域規則統一處理圖示顏色，不再需要這裡的特例。 */}
      <input
        type="datetime-local"
        value={draft}
        min={MIN_LOCAL}
        max={MAX_LOCAL}
        onChange={(e) => setDraft(e.target.value)}
        className="rounded border border-border-strong bg-surface-950 px-1.5 py-0.5 text-text-primary"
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
