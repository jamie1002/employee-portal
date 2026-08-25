import { useEffect, useRef, useState } from 'react';
import { getDemoClock } from '../api/demoClock.api.js';

const RESYNC_INTERVAL_MS = 60_000;
const TICK_INTERVAL_MS = 1_000;

/**
 * 展示用虛擬時鐘的「現在」（v1.6 取代原本的 useVirtualNow）：後端的虛擬時鐘是
 * 「虛擬錨點 + 真實流逝時間」，一旦設定後會持續走動（見 backend/app/utils/clock.py），
 * 但舊版 hook 只在掛載時 fetch 一次就再也不更新，畫面顯示的時間會逐漸落後於實際
 * 打卡時使用的伺服器時間——實測回報：登入時展示時鐘顯示 09:08，停留幾分鐘後
 * 打卡卻記錄成 09:12，兩者對不上。
 *
 * 改為本地每秒依「上次校正時的偏移量」推算＋每 60 秒重新呼叫一次 API 校正
 * （涵蓋另一個分頁／使用者把展示時鐘調整到別的時間點的情況）。回傳 Date 物件，
 * 尚未載入完成時為 null，呼叫端應自行處理載入中的情況。
 */
export function useVirtualClock() {
  const [virtualNow, setVirtualNow] = useState(null);
  const offsetRef = useRef(0); // virtual_now(ms) - Date.now()(ms)，取自最近一次成功校正

  useEffect(() => {
    let cancelled = false;

    async function sync() {
      try {
        const { virtual_now } = await getDemoClock();
        if (cancelled) return;
        offsetRef.current = new Date(virtual_now).getTime() - Date.now();
        setVirtualNow(new Date(Date.now() + offsetRef.current));
      } catch {
        // 校正失敗維持既有值；下一次計時器觸發時等同重試，不特別處理錯誤狀態。
      }
    }

    sync();
    const resyncId = setInterval(sync, RESYNC_INTERVAL_MS);
    const tickId = setInterval(() => {
      setVirtualNow((prev) => (prev === null ? prev : new Date(Date.now() + offsetRef.current)));
    }, TICK_INTERVAL_MS);

    return () => {
      cancelled = true;
      clearInterval(resyncId);
      clearInterval(tickId);
    };
  }, []);

  return virtualNow;
}
