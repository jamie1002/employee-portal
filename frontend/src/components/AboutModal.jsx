import readmeSource from '../../../README.md?raw';
import { SimpleMarkdown } from './SimpleMarkdown.jsx';

export function AboutModal({ onClose }) {
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div className="glass-panel flex max-h-[85vh] w-full max-w-2xl flex-col rounded-xl p-6">
        <div className="flex items-center justify-between border-b border-border-subtle pb-3">
          <h3 className="text-lg font-semibold text-text-primary">專案說明</h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-border-subtle px-3 py-1 text-xs text-text-secondary hover:text-text-primary"
          >
            關閉
          </button>
        </div>
        <div className="mt-4 overflow-y-auto pr-2">
          <SimpleMarkdown source={readmeSource} />
        </div>
      </div>
    </div>
  );
}
