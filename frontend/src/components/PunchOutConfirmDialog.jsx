// 下班打卡時間超過 19:00 時彈出（見 PunchPanel.jsx）——v1.4 需求五.1 起，下班打卡本身
// 已經先完成（出勤紀錄已反映真實下班時間），這個彈窗純粹是事後詢問「這段時間要不要
// 順便去申請加班」，不再有「取消，先不打卡」的選項（打卡已成事實，沒有可取消的動作）。
//
// canApplyOvertime 為 false 時（距離加班起算點的可加班時間 < 30 分鐘，見批次二 #15
// 加班最短時數門檻）不顯示「申請加班」選項——顯示了使用者也只會在下一步被後端
// OVERTIME_TOO_SHORT 擋下，不如直接不呈現這個路徑。
export function PunchOutConfirmDialog({ onDismiss, onApplyOvertime, canApplyOvertime = true }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div className="glass-panel w-full max-w-sm space-y-4 rounded-xl p-6">
        <h3 className="text-lg font-semibold text-text-primary">下班時間較晚</h3>
        <p className="text-sm text-text-secondary">
          {canApplyOvertime
            ? '下班打卡已完成（現在已超過晚上 19:00）。這段時間要算作處理私人事務，還是接著申請加班？'
            : '下班打卡已完成（現在已超過晚上 19:00），但可加班認列的時間不足 30 分鐘，這段時間僅能算作私人事務。'}
        </p>

        <div className="flex flex-col gap-2">
          <button
            type="button"
            onClick={onDismiss}
            className="rounded-lg border border-border-subtle px-4 py-2 text-sm text-text-secondary hover:border-accent-500 hover:text-text-primary"
          >
            算作處理私人事務
          </button>
          {canApplyOvertime && (
            <button
              type="button"
              onClick={onApplyOvertime}
              className="rounded-lg bg-accent-500 px-4 py-2 text-sm font-medium text-surface-950 hover:bg-accent-600"
            >
              前往申請加班
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
