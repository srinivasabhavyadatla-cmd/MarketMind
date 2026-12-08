import { formatCurrency, normalizeCurrency } from './currency';

function cleanMarkdownForPdf(str) {
  return String(str ?? '')
    .replace(/^#{1,6}\s+/gm, '')
    .replace(/\*\*(.*?)\*\*/g, '$1')
    .replace(/__(.*?)__/g, '$1')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/^\s*[-*•]\s+/gm, '  * ');
}

function sanitizePdfText(str) {
  return cleanMarkdownForPdf(str)
    .replace(/₹/g, 'INR ')
    .replace(/€/g, 'EUR ')
    .replace(/£/g, 'GBP ')
    .replace(/[^\x20-\x7E\n]/g, ' ')
    .replace(/\\/g, '\\\\')
    .replace(/\(/g, '\\(')
    .replace(/\)/g, '\\)');
}

function wrapLines(text, maxChars = 88) {
  const out = [];
  for (const rawLine of String(text ?? '').split('\n')) {
    const trimmed = rawLine.trimEnd();
    if (!trimmed) {
      out.push('');
      continue;
    }
    let remaining = trimmed;
    while (remaining.length > maxChars) {
      let splitAt = remaining.lastIndexOf(' ', maxChars);
      if (splitAt <= 0) splitAt = maxChars;
      out.push(remaining.slice(0, splitAt));
      remaining = remaining.slice(splitAt).trimStart();
    }
    if (remaining) out.push(remaining);
  }
  return out;
}

function formatPayloadForPdf(payload, currency) {
  if (payload === null || payload === undefined) return [];
  if (typeof payload !== 'object') return [String(payload)];

  const lines = [];
  for (const [key, val] of Object.entries(payload)) {
    lines.push(`${key.replace(/_/g, ' ').toUpperCase()}:`);
    if (key === 'overview' && val && typeof val === 'object') {
      lines.push(`  Records: ${val.records_count ?? 0}`);
      lines.push(`  Revenue: ${formatCurrency(val.revenue, currency)}`);
      lines.push(`  Ad Spend: ${formatCurrency(val.ad_spend, currency)}`);
      lines.push(`  ROAS: ${val.roas !== null && val.roas !== undefined ? `${val.roas}x` : 'N/A'}`);
      lines.push(`  CPL: ${val.cost_per_lead !== null ? formatCurrency(val.cost_per_lead, currency) : 'N/A'}`);
      lines.push(`  CAC: ${val.cac !== null ? formatCurrency(val.cac, currency) : 'N/A'}`);
      lines.push(`  Leads: ${val.leads_generated ?? 0} | Conversions: ${val.conversions ?? 0}`);
    } else if (Array.isArray(val)) {
      val.forEach((item, idx) => {
        if (typeof item === 'object' && item !== null) {
          lines.push(
            `  ${idx + 1}. ` +
              Object.entries(item)
                .map(([ik, iv]) => `${ik}: ${iv}`)
                .join(' | '),
          );
        } else {
          lines.push(`  ${idx + 1}. ${item}`);
        }
      });
    } else if (typeof val === 'object' && val !== null) {
      for (const [sk, sv] of Object.entries(val)) {
        lines.push(`  ${sk.replace(/_/g, ' ')}: ${typeof sv === 'object' ? JSON.stringify(sv) : sv}`);
      }
    } else {
      lines.push(`  ${val}`);
    }
    lines.push('');
  }
  return lines;
}

/**
 * Generate and download a real multi-page PDF 1.4 binary document for a saved report.
 */
export function downloadReportAsPdf(report, { businessName = '', currency = 'INR' } = {}) {
  const normCurrency = normalizeCurrency(currency);
  const rawLines = [
    `MARKETMIND SAVED REPORT`,
    `Title: ${report.title}`,
    `Type: ${String(report.report_type || '').replace(/_/g, ' ').toUpperCase()}`,
    businessName ? `Business: ${businessName}` : '',
    `Display Currency: ${normCurrency}`,
    `Saved At: ${report.created_at}`,
    report.summary ? `Summary: ${report.summary}` : '',
    '--------------------------------------------------------------------------------',
    '',
    ...formatPayloadForPdf(report.payload, normCurrency),
  ].filter((l, i, arr) => !(l === '' && arr[i - 1] === ''));

  const wrapped = rawLines.flatMap((line) => wrapLines(sanitizePdfText(line), 88));
  const linesPerPage = 46;
  const pages = [];
  for (let i = 0; i < wrapped.length; i += linesPerPage) {
    pages.push(wrapped.slice(i, i + linesPerPage));
  }
  if (pages.length === 0) pages.push(['Empty Report']);

  const objects = [];
  const addObj = (body) => {
    objects.push(body);
    return objects.length;
  };

  const fontObjId = addObj('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>');
  const pageIds = [];
  const pagesObjPlaceholderIndex = addObj(''); // reserved for /Pages

  for (const pageLines of pages) {
    const streamCommands = ['BT', '/F1 10 Tf', '50 760 Td', '14 TL'];
    pageLines.forEach((line, idx) => {
      if (idx === 0) {
        streamCommands.push(`(${line}) Tj`);
      } else {
        streamCommands.push(`T* (${line}) Tj`);
      }
    });
    streamCommands.push('ET');
    const streamText = streamCommands.join('\n');
    const contentId = addObj(
      `<< /Length ${streamText.length} >>\nstream\n${streamText}\nendstream`,
    );
    const pageId = addObj(
      `<< /Type /Page /Parent ${pagesObjPlaceholderIndex} 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 ${fontObjId} 0 R >> >> /Contents ${contentId} 0 R >>`,
    );
    pageIds.push(pageId);
  }

  objects[pagesObjPlaceholderIndex - 1] =
    `<< /Type /Pages /Kids [${pageIds.map((id) => `${id} 0 R`).join(' ')}] /Count ${pageIds.length} >>`;
  const catalogId = addObj(`<< /Type /Catalog /Pages ${pagesObjPlaceholderIndex} 0 R >>`);

  let pdf = '%PDF-1.4\n';
  const offsets = [0];
  objects.forEach((objBody, i) => {
    offsets.push(pdf.length);
    pdf += `${i + 1} 0 obj\n${objBody}\nendobj\n`;
  });
  const xrefOffset = pdf.length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (let i = 1; i <= objects.length; i++) {
    pdf += `${String(offsets[i]).padStart(10, '0')} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root ${catalogId} 0 R >>\nstartxref\n${xrefOffset}\n%%EOF`;

  const blob = new Blob([pdf], { type: 'application/pdf' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${report.report_type || 'report'}-${report.id}.pdf`;
  a.click();
  URL.revokeObjectURL(url);
}
