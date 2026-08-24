import { useEffect, useState } from 'react';
import { getSchemaOverview } from '../../api/schema.api.js';
import { RoleGate } from '../../components/RoleGate.jsx';

function SchemaPageContent() {
  const [tables, setTables] = useState(null);
  const [selectedTable, setSelectedTable] = useState('');
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    getSchemaOverview().then((data) => {
      if (cancelled) return;
      setTables(data.tables);
      const tableNames = Object.keys(data.tables).sort();
      setSelectedTable(tableNames[0] ?? '');
      setIsLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  if (isLoading) {
    return <div className="glass-panel rounded-xl p-8 text-center text-text-secondary">載入中...</div>;
  }

  const tableNames = Object.keys(tables).sort();
  const columns = tables[selectedTable] ?? [];

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold text-text-primary">資料庫結構</h2>
      <p className="text-sm text-text-secondary">
        唯讀展示各資料表的欄位設計，資料來源為 PostgreSQL 的 information_schema，僅供技術參考。
      </p>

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
