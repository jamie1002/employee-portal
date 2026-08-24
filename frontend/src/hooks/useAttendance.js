import { useEffect, useRef, useState } from 'react';
import * as attendanceApi from '../api/attendance.api.js';

const DEFAULT_ERROR_MESSAGE = '操作失敗，請稍後再試';

export function useAttendance() {
  const [today, setToday] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const isSubmittingRef = useRef(false);

  async function refresh() {
    const { attendance } = await attendanceApi.getToday();
    setToday(attendance);
  }

  useEffect(() => {
    let cancelled = false;
    refresh().finally(() => {
      if (!cancelled) setIsLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  // 打卡成功後直接以回應內容更新狀態卡，不重新整理頁面；
  // 失敗（如 409）時重新取得今日狀態，使畫面與後端保持一致（見 design 決策 5）。
  // 回傳 attendance 物件（含 is_workday／overtime_eligible_start）供呼叫端（PunchPanel 的
  // 下班打卡彈窗）判斷後續要不要導向加班申請頁，失敗時回傳 undefined。
  async function performPunch(action) {
    if (isSubmittingRef.current) return undefined;

    isSubmittingRef.current = true;
    setIsSubmitting(true);
    setError(null);
    try {
      const { attendance } = await action();
      setToday(attendance);
      return attendance;
    } catch (err) {
      setError(err.response?.data?.error?.message || DEFAULT_ERROR_MESSAGE);
      await refresh();
      return undefined;
    } finally {
      isSubmittingRef.current = false;
      setIsSubmitting(false);
    }
  }

  return {
    today,
    isLoading,
    isSubmitting,
    error,
    punchIn: () => performPunch(attendanceApi.punchIn),
    punchOut: () => performPunch(attendanceApi.punchOut),
  };
}
