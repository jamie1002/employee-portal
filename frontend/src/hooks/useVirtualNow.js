import { useEffect, useState } from 'react';
import { getDemoClock } from '../api/demoClock.api.js';

// 薄封裝 getDemoClock()：回傳展示用虛擬時鐘的「現在」，取代元件內散落的 new Date()——
// 後者讀的是瀏覽器真實時間，一旦展示時鐘被撥到別的日期／月份，任何用 new Date() 算
// 「今天」「本月」的元件都會跟畫面上其餘已打卡資料的日期兜不起來（見 v1.4 需求五.2）。
// 回傳 null 代表尚未載入完成，呼叫端應自行處理載入中的情況。
export function useVirtualNow() {
  const [virtualNow, setVirtualNow] = useState(null);

  useEffect(() => {
    let cancelled = false;
    getDemoClock()
      .then(({ virtual_now }) => {
        if (!cancelled) setVirtualNow(new Date(virtual_now));
      })
      .catch(() => {
        // 讀取失敗時保持 null，呼叫端應自行決定 fallback（如維持載入中或改用瀏覽器時間）。
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return virtualNow;
}
