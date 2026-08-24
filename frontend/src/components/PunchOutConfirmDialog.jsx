// 下班打卡時間超過 19:00 時彈出（見 PunchPanel.jsx），請員工說明理由：
// 純 UX 提示，不落地儲存原因文字，也不影響 work_hours 計算（work_hours 一律由
// 正常工時上限公式決定，超過的部分本就不計入，見 attendance.service.js）。
export function PunchOutConfirmDialog({ onPersonalReason, onApplyOvertime, onClose, isSubmitting }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div className="glass-panel w-full max-w-sm space-y-4 rounded-xl p-6">
        <h3 className="text-lg font-semibold text-text-primary">下班時間較晚</h3>
        <p className="text-sm text-text-secondary">
          現在已超過晚上 19:00，這段時間是要處理私人事務，還是要申請加班？
        </p>

        <div className="flex flex-col gap-2">
          <button
            type="button"
            disabled={isSubmitting}
            onClick={onPersonalReason}
            className="rounded-lg border border-border-subtle px-4 py-2 text-sm text-text-secondary hover:border-accent-500 hover:text-text-primary disabled:opacity-50"
          >
            處理私人事務，正常下班打卡
          </button>
          <button
            type="button"
            disabled={isSubmitting}
            onClick={onApplyOvertime}
            className="rounded-lg bg-accent-500 px-4 py-2 text-sm font-medium text-surface-950 hover:bg-accent-600 disabled:opacity-50"
          >
            下班打卡並申請加班
          </button>
          <button
            type="button"
            disabled={isSubmitting}
            onClick={onClose}
            className="text-xs text-text-muted hover:text-text-secondary disabled:opacity-50"
          >
            取消，先不打卡
          </button>
        </div>
      </div>
    </div>
  );
}
