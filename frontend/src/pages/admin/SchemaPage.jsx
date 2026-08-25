import { useEffect, useState } from 'react';
import { getSchemaOverview, getTablePreview } from '../../api/schema.api.js';
import { RoleGate } from '../../components/RoleGate.jsx';

const VIEW_DATA = 'data';
const VIEW_STRUCTURE = 'structure';

function DataPreviewTable({ preview, isLoading, error }) {
  if (isLoading) {
    return <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>;
  }
  if (error) {
    return <div className="glass-panel rounded-xl p-8 text-center text-status-danger">{error}</div>;
  }
  if (!preview || preview.rows.length === 0) {
    return <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">此資料表目前沒有資料</div>;
  }

  return (
    <div className="glass-panel overflow-x-auto rounded-xl">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border-subtle text-text-muted">
            {preview.columns.map((name) => (
              <th key={name} className="whitespace-nowrap px-4 py-3">
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {preview.rows.map((row, i) => (
            <tr key={i} className="border-b border-border-subtle last:border-0">
              {row.map((cell, j) => (
                <td key={j} className="whitespace-nowrap px-4 py-3 text-text-secondary">
                  {cell === null || cell === undefined ? '—' : String(cell)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function StructureTable({ columns }) {
  return (
    <div className="glass-panel overflow-x-auto rounded-xl">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border-subtle text-text-muted">
            <th className="px-4 py-3">欄位名稱</th>
            <th className="px-4 py-3">型別</th>
            <th className="px-4 py-3">可為 NULL</th>
            <th className="px-4 py-3">主鍵</th>
            <th className="px-4 py-3">外鍵參照</th>
            <th className="px-4 py-3">預設值</th>
          </tr>
        </thead>
        <tbody>
          {columns.map((col) => (
            <tr key={col.name} className="border-b border-border-subtle last:border-0">
              <td className="px-4 py-3 text-text-primary">{col.name}</td>
              <td className="px-4 py-3 text-text-secondary">{col.type}</td>
              <td className="px-4 py-3 text-text-secondary">{col.nullable ? '是' : '否'}</td>
              <td className="px-4 py-3 text-text-secondary">
                {col.is_primary_key && <span className="text-accent-400">PK</span>}
              </td>
              <td className="px-4 py-3 text-text-secondary">
                {col.references ? `${col.references.table}.${col.references.column}` : '—'}
              </td>
              <td className="px-4 py-3 text-text-muted">{col.default ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function SchemaPageContent() {
  const [tables, setTables] = useState(null);
  const [selectedTable, setSelectedTable] = useState('');
  const [view, setView] = useState(VIEW_DATA);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState(null);

  // 依資料表名稱快取預覽結果：切回看過的表不用重新打 API（見 v1.4 需求六.1）。
  const [previewCache, setPreviewCache] = useState(new Map());
  const [isPreviewLoading, setIsPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    getSchemaOverview()
      .then((data) => {
        if (cancelled) return;
        setTables(data.tables);
        const tableNames = Object.keys(data.tables).sort();
        setSelectedTable(tableNames[0] ?? '');
      })
      .catch(() => {
        if (!cancelled) setLoadError('資料表清單載入失敗，請稍後再試');
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedTable || previewCache.has(selectedTable)) return;
    let cancelled = false;
    setIsPreviewLoading(true);
    setPreviewError(null);
    getTablePreview(selectedTable)
      .then((data) => {
        if (cancelled) return;
        setPreviewCache((prev) => new Map(prev).set(selectedTable, data));
      })
      .catch(() => {
        if (!cancelled) setPreviewError('資料內容載入失敗，請稍後再試');
      })
      .finally(() => {
        if (!cancelled) setIsPreviewLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedTable]);

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>;
  }

  if (loadError) {
    return <div className="glass-panel rounded-xl p-8 text-center text-status-danger">{loadError}</div>;
  }

  const tableNames = Object.keys(tables).sort();
  const structureColumns = tables[selectedTable] ?? [];
  const preview = previewCache.get(selectedTable);

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">資料庫管理</h2>
      <p className="text-sm text-text-secondary">
        預設顯示各資料表最新 20 筆資料內容，可切換查看欄位結構定義；資料來源為 PostgreSQL 的
        information_schema 與資料表本身，僅供技術參考。
      </p>

      <div className="flex flex-wrap items-end gap-4">
        <div>
          <label htmlFor="tableSelect" className="mb-1 block text-xs text-text-muted">
            選擇資料表
          </label>
          <select
            id="tableSelect"
            value={selectedTable}
            onChange={(e) => setSelectedTable(e.target.value)}
            className="rounded-lg border border-border-subtle bg-surface-900 px-3 py-2 text-sm text-text-primary"
          >
            {tableNames.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
        </div>

        <div className="flex overflow-hidden rounded-lg border border-border-subtle text-sm">
          <button
            type="button"
            onClick={() => setView(VIEW_DATA)}
            className={`px-4 py-2 ${
              view === VIEW_DATA
                ? 'bg-accent-500 text-surface-950'
                : 'text-text-secondary hover:bg-surface-800 hover:text-text-primary'
            }`}
          >
            資料內容
          </button>
          <button
            type="button"
            onClick={() => setView(VIEW_STRUCTURE)}
            className={`px-4 py-2 ${
              view === VIEW_STRUCTURE
                ? 'bg-accent-500 text-surface-950'
                : 'text-text-secondary hover:bg-surface-800 hover:text-text-primary'
            }`}
          >
            結構定義
          </button>
        </div>
      </div>

      {view === VIEW_DATA ? (
        <DataPreviewTable preview={preview} isLoading={isPreviewLoading && !preview} error={previewError} />
      ) : (
        <StructureTable columns={structureColumns} />
      )}
    </div>
  );
}

export function SchemaPage() {
  return (
    <RoleGate roles={['admin']}>
      <SchemaPageContent />
    </RoleGate>
  );
}
