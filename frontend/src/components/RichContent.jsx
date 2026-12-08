import { useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';

/**
 * Strip leading redundant Markdown list/heading markers inside array items or copied lines.
 */
function stripLeadingListMarker(text) {
  return String(text ?? '')
    .trim()
    .replace(/^[-*•+]\s+/, '')
    .replace(/^\d+[.)]\s+/, '');
}

/**
 * Convert snake_case / camelCase / API keys into readable UI labels.
 */
export function humanizeKey(key) {
  const raw = String(key ?? '').trim();
  if (!raw) return '';
  return raw
    .replace(/_/g, ' ')
    .replace(/([a-z])([A-Z])/g, '$1 $2')
    .replace(/\b(USD|INR|EUR|GBP|CTR|CAC|ROAS|KPI|CTA|DM|AI|FAQ|SEO)\b/gi, (m) => m.toUpperCase())
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

/**
 * Split inline numbered lists inside a single paragraph (e.g. "1. First step 2. Second step")
 * onto separate lines so they parse cleanly into an ordered list.
 */
function normalizeTextBlocks(input) {
  let text = String(input ?? '').replace(/\r\n/g, '\n').trim();
  if (!text) return '';

  // Avoid splitting decimals or timestamps; look for " 2. Capital..." patterns when multiple numbers exist
  const matches = text.match(/(?:^|\s)(\d{1,2})\.\s+[A-Z"']/g);
  if (matches && matches.length >= 2) {
    text = text
      .replace(/^(\d{1,2})\.\s+/g, '$1. ')
      .replace(/\s+(\d{1,2})\.\s+(?=[A-Z"'\[(])/g, '\n$1. ');
  }

  // Split inline Day/Week/Step follow-up cadences (e.g. "Day 1: ... Day 3: ... Day 7: ...") into numbered steps
  const dayMatches = text.match(/(?:^|\s)(?:Day|Week|Step)\s+\d+(?:–\d+|-\d+)?\s*:/gi);
  if (dayMatches && dayMatches.length >= 2 && !text.includes('\n')) {
    const parts = text
      .split(/\s+(?=(?:Day|Week|Step)\s+\d+(?:–\d+|-\d+)?\s*:|If\s+no\s+(?:reply|response|purchase))/gi)
      .map((s) => s.trim())
      .filter(Boolean);
    if (parts.length >= 2) {
      text = parts
        .map((p, idx) => `${idx + 1}. ${p.replace(/^((?:Day|Week|Step)\s+\d+(?:–\d+|-\d+)?\s*:)/i, '**$1**')}`)
        .join('\n');
    }
  }

  return text;
}

/**
 * Try parsing stringified JSON objects/arrays from legacy stored payloads.
 */
function tryParseJsonString(val) {
  if (typeof val !== 'string') return null;
  const trimmed = val.trim();
  if (
    (trimmed.startsWith('{') && trimmed.endsWith('}')) ||
    (trimmed.startsWith('[') && trimmed.endsWith(']'))
  ) {
    try {
      const parsed = JSON.parse(trimmed);
      if (parsed && typeof parsed === 'object') return parsed;
    } catch {
      return null;
    }
  }
  return null;
}

/**
 * Convert any string, array, or object payload cleanly into plain text for copy/export.
 */
export function toReadablePlainText(val, indent = 0) {
  if (val === null || val === undefined) return '';
  const pad = '  '.repeat(indent);

  if (typeof val === 'string') {
    const parsed = tryParseJsonString(val);
    if (parsed) return toReadablePlainText(parsed, indent);
    return val
      .replace(/\r\n/g, '\n')
      .replace(/^#{1,6}\s+/gm, '')
      .replace(/\*\*(.*?)\*\*/g, '$1')
      .replace(/__(.*?)__/g, '$1')
      .replace(/`([^`]+)`/g, '$1')
      .trim();
  }

  if (typeof val === 'number' || typeof val === 'boolean') {
    return String(val);
  }

  if (Array.isArray(val)) {
    return val
      .map((item, idx) => {
        if (typeof item === 'object' && item !== null) {
          return `${pad}${idx + 1}. ${toReadablePlainText(item, indent + 1)}`;
        }
        return `${pad}${idx + 1}. ${stripLeadingListMarker(toReadablePlainText(item, 0))}`;
      })
      .join('\n');
  }

  if (typeof val === 'object') {
    return Object.entries(val)
      .map(([k, v]) => {
        if (typeof v === 'object' && v !== null) {
          return `${pad}${humanizeKey(k)}:\n${toReadablePlainText(v, indent + 1)}`;
        }
        return `${pad}${humanizeKey(k)}: ${toReadablePlainText(v, 0)}`;
      })
      .join('\n');
  }

  return String(val);
}

/**
 * Safe inline Markdown renderer (**bold**, *italic*, `code`, [link](https://...)) — pure React elements.
 */
export function renderInline(text) {
  const source = String(text ?? '');
  if (!source) return null;

  // Tokenize bold (** or __), inline code (`), markdown link ([label](url)), and italic (*text*)
  const tokenRegex =
    /(\*\*[^*]+?\*\*|__[^_]+?__|`[^`]+?`|\[[^\]]+?\]\(https?:\/\/[^\s)]+\)|\*[^*\n]+?\*)/g;
  const parts = source.split(tokenRegex);

  return parts.map((part, idx) => {
    if (!part) return null;
    if (
      (part.startsWith('**') && part.endsWith('**') && part.length > 4) ||
      (part.startsWith('__') && part.endsWith('__') && part.length > 4)
    ) {
      return (
        <strong key={idx} className="font-semibold text-slate-900">
          {renderInline(part.slice(2, -2))}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded bg-slate-100 border border-slate-200/80 text-slate-800 font-mono text-[0.85em]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    const linkMatch = part.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (linkMatch) {
      return (
        <a
          key={idx}
          href={linkMatch[2]}
          target="_blank"
          rel="noopener noreferrer"
          className="text-blue-600 underline decoration-blue-300 underline-offset-2 hover:text-blue-700 font-medium"
        >
          {linkMatch[1]}
        </a>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={idx} className="italic text-slate-700">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

function isTableSeparatorRow(line) {
  return /^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?$/.test(line.trim());
}

function parseTableCells(line) {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((c) => c.trim());
}

/**
 * Block-level Markdown parser supporting headings, code fences, tables, blockquotes,
 * bullet & nested lists, numbered lists, dividers, and well-spaced paragraphs.
 */
export function MarkdownBlocks({ text, className = '' }) {
  const normalized = normalizeTextBlocks(text);
  if (!normalized) return null;

  const lines = normalized.split('\n');
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const raw = lines[i];
    const trimmed = raw.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // Fenced code block
    if (trimmed.startsWith('```')) {
      const lang = trimmed.slice(3).trim();
      const codeLines = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1; // skip closing fence
      blocks.push({ type: 'code', lang, content: codeLines.join('\n') });
      continue;
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      blocks.push({ type: 'hr' });
      i += 1;
      continue;
    }

    // Markdown headings
    const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      blocks.push({
        type: 'heading',
        level: headingMatch[1].length,
        text: headingMatch[2].trim(),
      });
      i += 1;
      continue;
    }

    // Markdown table
    if (
      trimmed.includes('|') &&
      i + 1 < lines.length &&
      isTableSeparatorRow(lines[i + 1])
    ) {
      const headers = parseTableCells(trimmed);
      i += 2; // skip header & separator
      const rows = [];
      while (i < lines.length && lines[i].trim().includes('|')) {
        rows.push(parseTableCells(lines[i]));
        i += 1;
      }
      blocks.push({ type: 'table', headers, rows });
      continue;
    }

    // Blockquote
    if (trimmed.startsWith('>')) {
      const quoteLines = [];
      while (i < lines.length && lines[i].trim().startsWith('>')) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ''));
        i += 1;
      }
      blocks.push({ type: 'blockquote', content: quoteLines.join('\n') });
      continue;
    }

    // Bullet list (supports indented nested items too)
    if (/^\s*[-*•+]\s+/.test(raw)) {
      const items = [];
      while (i < lines.length && /^\s*[-*•+]\s+/.test(lines[i])) {
        const leadingSpaces = lines[i].match(/^(\s*)/)[1].length;
        items.push({
          nested: leadingSpaces >= 2,
          text: lines[i].replace(/^\s*[-*•+]\s+/, '').trim(),
        });
        i += 1;
      }
      blocks.push({ type: 'ul', items });
      continue;
    }

    // Ordered list
    if (/^\s*\d+[.)]\s+/.test(raw)) {
      const items = [];
      while (i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i])) {
        const m = lines[i].trim().match(/^(\d+)[.)]\s+(.+)$/);
        if (m) {
          items.push({ num: m[1], text: m[2].trim() });
        }
        i += 1;
      }
      blocks.push({ type: 'ol', items });
      continue;
    }

    // Paragraph (stop at blank line, fence, heading, quote, list, hr, or table)
    const paraLines = [];
    while (i < lines.length) {
      const curr = lines[i];
      const currTrim = curr.trim();
      if (
        !currTrim ||
        currTrim.startsWith('```') ||
        /^#{1,4}\s+/.test(currTrim) ||
        currTrim.startsWith('>') ||
        /^(-{3,}|\*{3,}|_{3,})$/.test(currTrim) ||
        /^\s*[-*•+]\s+/.test(curr) ||
        /^\s*\d+[.)]\s+/.test(curr) ||
        (currTrim.includes('|') && i + 1 < lines.length && isTableSeparatorRow(lines[i + 1]))
      ) {
        break;
      }
      paraLines.push(currTrim);
      i += 1;
    }
    if (paraLines.length > 0) {
      blocks.push({ type: 'p', text: paraLines.join(' ') });
    }
  }

  return (
    <div className={`space-y-3 text-[14.5px] leading-[1.7] text-slate-700 ${className}`}>
      {blocks.map((block, idx) => {
        if (block.type === 'hr') {
          return <hr key={idx} className="my-3 border-slate-200/80" />;
        }

        if (block.type === 'code') {
          return (
            <div
              key={idx}
              className="rounded-xl bg-slate-900 text-slate-100 border border-slate-800 overflow-hidden my-2"
            >
              {block.lang && (
                <div className="px-3.5 py-1.5 bg-slate-800/80 border-b border-slate-700/80 text-[10px] font-mono uppercase tracking-wider text-slate-400">
                  {block.lang}
                </div>
              )}
              <pre className="p-3.5 text-xs font-mono leading-relaxed overflow-x-auto whitespace-pre-wrap break-words">
                {block.content}
              </pre>
            </div>
          );
        }

        if (block.type === 'heading') {
          const styles = {
            1: 'text-base font-bold text-slate-900 pt-2 pb-1 border-b border-slate-100',
            2: 'text-[15px] font-semibold text-slate-900 pt-2',
            3: 'text-sm font-semibold text-slate-800 pt-1.5',
            4: 'text-xs font-semibold uppercase tracking-wider text-slate-600 pt-1',
          };
          return (
            <h4 key={idx} className={styles[block.level] || styles[2]}>
              {renderInline(block.text)}
            </h4>
          );
        }

        if (block.type === 'blockquote') {
          return (
            <blockquote
              key={idx}
              className="border-l-3 border-blue-500 bg-blue-50/50 rounded-r-xl px-4 py-3 text-[14px] text-slate-700 leading-[1.65]"
            >
              <MarkdownBlocks text={block.content} />
            </blockquote>
          );
        }

        if (block.type === 'table') {
          return (
            <div
              key={idx}
              className="overflow-x-auto rounded-xl border border-slate-200 bg-white my-2"
            >
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 font-semibold uppercase tracking-wider text-[11px]">
                  <tr>
                    {block.headers.map((h, hIdx) => (
                      <th key={hIdx} className="px-3.5 py-2.5 whitespace-nowrap">
                        {renderInline(h)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {block.rows.map((row, rIdx) => (
                    <tr key={rIdx} className="hover:bg-slate-50/70">
                      {block.headers.map((_, cIdx) => (
                        <td key={cIdx} className="px-3.5 py-2.5 text-slate-700 align-top">
                          {renderInline(row[cIdx] ?? '')}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }

        if (block.type === 'ul') {
          return (
            <ul key={idx} className="space-y-2 my-1">
              {block.items.map((item, liIdx) => (
                <li
                  key={liIdx}
                  className={`flex items-start gap-2.5 ${item.nested ? 'pl-5' : ''}`}
                >
                  <span
                    className={`mt-[9px] rounded-full shrink-0 ${
                      item.nested
                        ? 'w-1.5 h-1.5 border border-blue-400 bg-white'
                        : 'w-1.5 h-1.5 bg-blue-500'
                    }`}
                  />
                  <span className="min-w-0 flex-1 break-words">{renderInline(item.text)}</span>
                </li>
              ))}
            </ul>
          );
        }

        if (block.type === 'ol') {
          return (
            <ol key={idx} className="space-y-2.5 my-1">
              {block.items.map((item, liIdx) => (
                <li key={liIdx} className="flex items-start gap-2.5">
                  <span className="inline-flex items-center justify-center min-w-[22px] h-[22px] px-1.5 rounded-md bg-blue-50 border border-blue-200/80 text-blue-700 font-mono text-[11px] font-semibold shrink-0 mt-0.5">
                    {item.num}
                  </span>
                  <span className="min-w-0 flex-1 break-words">{renderInline(item.text)}</span>
                </li>
              ))}
            </ol>
          );
        }

        return (
          <p key={idx} className="break-words">
            {renderInline(block.text)}
          </p>
        );
      })}
    </div>
  );
}

/**
 * Detect whether an object represents a multi-day / week-by-week schedule (like content_calendar).
 */
function isScheduleObject(obj) {
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return false;
  const keys = Object.keys(obj);
  if (keys.length === 0) return false;
  return keys.some((k) => /^(week|day|mon|tue|wed|thu|fri|sat|sun|phase)\b/i.test(k.trim()));
}

/**
 * RichContent safely renders plain text, Markdown, arrays, schedules, and structured AI JSON.
 */
export function RichContent({
  value,
  collapsible = false,
  collapseThreshold = 6,
  emptyFallback = 'No content generated.',
  className = '',
}) {
  const [expanded, setExpanded] = useState(false);

  if (value === null || value === undefined || value === '') {
    return <p className="text-sm text-slate-400 italic">{emptyFallback}</p>;
  }

  // Handle JSON-stringified objects/arrays seamlessly
  if (typeof value === 'string') {
    const parsed = tryParseJsonString(value);
    if (parsed) {
      return (
        <RichContent
          value={parsed}
          collapsible={collapsible}
          collapseThreshold={collapseThreshold}
          emptyFallback={emptyFallback}
          className={className}
        />
      );
    }
    return <MarkdownBlocks text={value} className={className} />;
  }

  if (typeof value === 'number' || typeof value === 'boolean') {
    return <span className={`text-sm font-medium text-slate-800 ${className}`}>{String(value)}</span>;
  }

  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <p className="text-sm text-slate-400 italic">{emptyFallback}</p>;
    }

    // Check if array of uniform objects -> render clean structured cards
    const allObjects = value.every((item) => typeof item === 'object' && item !== null && !Array.isArray(item));
    if (allObjects) {
      const visible = collapsible && !expanded && value.length > collapseThreshold
        ? value.slice(0, collapseThreshold)
        : value;
      return (
        <div className={`space-y-3 ${className}`}>
          {visible.map((item, idx) => (
            <div
              key={idx}
              className="rounded-xl border border-slate-200/90 bg-slate-50/70 p-4 space-y-2.5"
            >
              {Object.entries(item).map(([k, v]) => (
                <div key={k} className="grid grid-cols-1 sm:grid-cols-12 gap-1 sm:gap-3 items-start">
                  <span className="sm:col-span-4 text-[11px] font-semibold uppercase tracking-wider text-slate-500 pt-0.5">
                    {humanizeKey(k)}
                  </span>
                  <div className="sm:col-span-8 text-[14px] text-slate-800 min-w-0">
                    <RichContent value={v} />
                  </div>
                </div>
              ))}
            </div>
          ))}
          {collapsible && value.length > collapseThreshold && (
            <button
              type="button"
              onClick={() => setExpanded((p) => !p)}
              className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-700 cursor-pointer"
            >
              {expanded ? (
                <>
                  <ChevronUp className="w-3.5 h-3.5" /> Show fewer items
                </>
              ) : (
                <>
                  <ChevronDown className="w-3.5 h-3.5" /> Show all {value.length} items
                </>
              )}
            </button>
          )}
        </div>
      );
    }

    const visibleItems =
      collapsible && !expanded && value.length > collapseThreshold
        ? value.slice(0, collapseThreshold)
        : value;

    return (
      <div className={`space-y-2.5 ${className}`}>
        {visibleItems.map((item, idx) => {
          if (typeof item === 'object' && item !== null) {
            return (
              <div
                key={idx}
                className="rounded-xl border border-slate-200/80 bg-slate-50/60 p-3.5"
              >
                <RichContent value={item} />
              </div>
            );
          }

          const cleanItem = stripLeadingListMarker(item);
          // Support "Label: explanation" emphasis inside array items cleanly
          const colonIdx = cleanItem.indexOf(':');
          const hasLabelPrefix =
            colonIdx > 2 && colonIdx <= 36 && !cleanItem.slice(0, colonIdx).includes('http');

          return (
            <div
              key={idx}
              className="flex items-start gap-3 text-[14.5px] text-slate-700 leading-[1.65]"
            >
              <span className="inline-flex items-center justify-center min-w-[22px] h-[22px] px-1.5 rounded-md bg-blue-50 border border-blue-200/80 text-blue-700 font-mono text-[11px] font-semibold shrink-0 mt-0.5">
                {idx + 1}
              </span>
              <div className="min-w-0 flex-1 break-words">
                {hasLabelPrefix && !cleanItem.startsWith('**') ? (
                  <>
                    <strong className="font-semibold text-slate-900">
                      {cleanItem.slice(0, colonIdx)}:
                    </strong>{' '}
                    {renderInline(cleanItem.slice(colonIdx + 1).trimStart())}
                  </>
                ) : (
                  renderInline(cleanItem)
                )}
              </div>
            </div>
          );
        })}

        {collapsible && value.length > collapseThreshold && (
          <button
            type="button"
            onClick={() => setExpanded((p) => !p)}
            className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-700 pt-1 cursor-pointer"
          >
            {expanded ? (
              <>
                <ChevronUp className="w-3.5 h-3.5" /> Show fewer items
              </>
            ) : (
              <>
                <ChevronDown className="w-3.5 h-3.5" /> Show all {value.length} items
              </>
            )}
          </button>
        )}
      </div>
    );
  }

  if (typeof value === 'object') {
    const entries = Object.entries(value);
    if (entries.length === 0) {
      return <p className="text-sm text-slate-400 italic">{emptyFallback}</p>;
    }

    // Weekly / daily schedule card grid
    if (isScheduleObject(value)) {
      return (
        <div className={`space-y-3 ${className}`}>
          {entries.map(([periodKey, periodVal]) => (
            <div
              key={periodKey}
              className="rounded-xl border border-slate-200/90 bg-slate-50/70 overflow-hidden"
            >
              <div className="px-4 py-2 bg-slate-100/80 border-b border-slate-200/80 flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  {humanizeKey(periodKey)}
                </span>
              </div>
              <div className="p-4">
                {typeof periodVal === 'object' && periodVal !== null && !Array.isArray(periodVal) ? (
                  <div className="space-y-2.5">
                    {Object.entries(periodVal).map(([subKey, subVal]) => (
                      <div
                        key={subKey}
                        className="flex flex-col sm:flex-row sm:items-start gap-1 sm:gap-3 pb-2.5 last:pb-0 border-b border-slate-200/50 last:border-b-0"
                      >
                        <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-white border border-slate-200 text-[11px] font-semibold text-slate-700 shrink-0 w-fit">
                          {humanizeKey(subKey)}
                        </span>
                        <div className="text-[14px] text-slate-700 leading-[1.6] min-w-0 flex-1">
                          <RichContent value={subVal} />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <RichContent value={periodVal} />
                )}
              </div>
            </div>
          ))}
        </div>
      );
    }

    // Standard structured object -> clean spacious key-value list
    return (
      <div className={`space-y-2.5 ${className}`}>
        {entries.map(([k, v]) => {
          const isNested = typeof v === 'object' && v !== null;
          return (
            <div
              key={k}
              className="rounded-xl border border-slate-200/80 bg-slate-50/60 px-4 py-3"
            >
              <div className="flex flex-col gap-1.5">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  {humanizeKey(k)}
                </div>
                <div className={isNested ? 'pt-1' : 'text-[14.5px] text-slate-800 leading-[1.65]'}>
                  <RichContent value={v} />
                </div>
              </div>
            </div>
          );
        })}
      </div>
    );
  }

  return <span className="text-sm text-slate-700">{String(value)}</span>;
}
