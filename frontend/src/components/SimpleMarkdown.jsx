// 極簡、安全的 Markdown 渲染：僅支援標題／清單／粗體／段落，一律經 React 輸出轉義，
// 刻意不用 dangerouslySetInnerHTML（見 SPEC.md §2.4 的禁止事項）與第三方 markdown 套件。
function renderInline(text, keyPrefix) {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).filter(Boolean);
  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return (
        <strong key={`${keyPrefix}-${index}`} className="font-semibold text-text-primary">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code key={`${keyPrefix}-${index}`} className="rounded bg-surface-800 px-1 py-0.5 text-xs">
          {part.slice(1, -1)}
        </code>
      );
    }
    return <span key={`${keyPrefix}-${index}`}>{part}</span>;
  });
}

export function SimpleMarkdown({ source }) {
  const lines = source.split('\n');
  const blocks = [];
  let listBuffer = [];

  function flushList(key) {
    if (listBuffer.length > 0) {
      blocks.push(
        <ul key={`list-${key}`} className="ml-5 list-disc space-y-1 text-sm text-text-secondary">
          {listBuffer.map((item, i) => (
            <li key={i}>{renderInline(item, `li-${key}-${i}`)}</li>
          ))}
        </ul>
      );
      listBuffer = [];
    }
  }

  lines.forEach((line, index) => {
    const trimmed = line.trim();

    if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
      listBuffer.push(trimmed.slice(2));
      return;
    }
    flushList(index);

    if (trimmed.startsWith('### ')) {
      blocks.push(
        <h4 key={index} className="mt-3 text-sm font-semibold text-text-primary">
          {renderInline(trimmed.slice(4), index)}
        </h4>
      );
    } else if (trimmed.startsWith('## ')) {
      blocks.push(
        <h3 key={index} className="mt-4 text-base font-semibold text-accent-400">
          {renderInline(trimmed.slice(3), index)}
        </h3>
      );
    } else if (trimmed.startsWith('# ')) {
      blocks.push(
        <h2 key={index} className="mt-2 text-lg font-semibold text-text-primary">
          {renderInline(trimmed.slice(2), index)}
        </h2>
      );
    } else if (trimmed === '' || trimmed === '---') {
      // 空行與分隔線不產生節點，避免大量空白段落。
    } else if (trimmed.startsWith('>')) {
      blocks.push(
        <p key={index} className="border-l-2 border-border-subtle pl-3 text-sm italic text-text-muted">
          {renderInline(trimmed.replace(/^>\s*/, ''), index)}
        </p>
      );
    } else {
      blocks.push(
        <p key={index} className="text-sm text-text-secondary">
          {renderInline(trimmed, index)}
        </p>
      );
    }
  });
  flushList('end');

  return <div className="space-y-2">{blocks}</div>;
}
