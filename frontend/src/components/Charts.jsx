import {
  ResponsiveContainer,
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ReferenceLine,
  LabelList,
} from 'recharts';
import { BarChart3 } from 'lucide-react';
import { formatCurrency, getCurrencySymbol } from '../utils/currency';
import { useWorkspace } from '../hooks/useWorkspace';

function useChartTheme() {
  const { activeTheme } = useWorkspace();
  const t = activeTheme?.tokens || {};
  return {
    chart1: t.chart1 || '#2563eb',
    chart2: t.chart2 || '#f59e0b',
    chart3: t.chart3 || '#10b981',
    chart4: t.chart4 || '#6366f1',
    textPrimary: t.textPrimary || '#0f172a',
    textMuted: t.textMuted || '#64748b',
    border: t.border || '#cbd5e1',
    cardBg: t.cardBg || '#ffffff',
    success: t.success || '#10b981',
    warning: t.warning || '#f59e0b',
    error: t.error || '#f43f5e',
    info: t.info || '#0ea5e9',
  };
}

function formatCompactAxis(val, currency, isCurrency) {
  const num = Number(val) || 0;
  const prefix = isCurrency ? getCurrencySymbol(currency) : '';
  if (Math.abs(num) >= 1_000_000) return `${prefix}${(num / 1_000_000).toFixed(1)}M`;
  if (Math.abs(num) >= 1_000) return `${prefix}${(num / 1_000).toFixed(1)}k`;
  return `${prefix}${num}`;
}

function truncateLabel(text, max = 16) {
  const s = String(text ?? '');
  return s.length > max ? `${s.slice(0, max - 1)}…` : s;
}

function ChartEmptyState({ message = 'No analytics records available for this selection.' }) {
  return (
    <div className="h-[260px] flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-6 text-center">
      <div className="w-10 h-10 rounded-xl bg-white border border-slate-200 text-slate-400 flex items-center justify-center mb-2.5">
        <BarChart3 className="w-5 h-5" />
      </div>
      <p className="text-sm font-medium text-slate-600">{message}</p>
      <p className="text-xs text-slate-400 mt-1">
        Add or import performance records in Marketing Intelligence to visualize real metrics.
      </p>
    </div>
  );
}

function SinglePointNotice({ date }) {
  return (
    <div className="mb-3 px-3 py-2 rounded-lg bg-blue-50/70 border border-blue-200/70 text-[12px] text-blue-800 flex items-center justify-between gap-2">
      <span>
        Showing <strong>1 reporting date ({date})</strong>. Add records for additional dates to plot multi-period trend slopes.
      </span>
    </div>
  );
}

function CustomTooltip({ active, payload, label, currency = 'INR', valueType = 'currency' }) {
  if (!active || !payload || payload.length === 0) return null;
  const raw = payload[0]?.payload || {};

  return (
    <div className="rounded-xl bg-slate-900/95 text-white px-3.5 py-2.5 shadow-xl border border-slate-700/80 text-xs space-y-1.5 min-w-[175px]">
      <div className="font-semibold text-slate-100 border-b border-slate-700/80 pb-1">
        {raw.campaign_name || raw.channel || label}
      </div>
      {payload.map((entry) => {
        let formatted = entry.value;
        if (valueType === 'currency' || entry.dataKey === 'revenue' || entry.dataKey === 'ad_spend') {
          formatted = formatCurrency(entry.value, currency, 0);
        } else if (valueType === 'percent' || String(entry.dataKey).includes('percent')) {
          formatted = `${Number(entry.value ?? 0).toFixed(2)}%`;
        } else if (valueType === 'roas' || entry.dataKey === 'roas') {
          formatted = `${Number(entry.value ?? 0).toFixed(2)}x`;
        } else {
          formatted = Number(entry.value ?? 0).toLocaleString();
        }
        return (
          <div key={entry.dataKey} className="flex items-center justify-between gap-4">
            <span className="flex items-center gap-1.5 text-slate-300">
              <span
                className="w-2 h-2 rounded-full shrink-0"
                style={{ backgroundColor: entry.color }}
              />
              {entry.name}
            </span>
            <span className="font-mono font-semibold text-white">{formatted}</span>
          </div>
        );
      })}
      {raw.roas !== undefined && raw.roas !== null && valueType === 'currency' && (
        <div className="pt-1 border-t border-slate-800 flex items-center justify-between text-[11px] text-slate-300">
          <span>ROAS / Conversions</span>
          <span className="font-mono">
            {Number(raw.roas).toFixed(2)}x · {raw.conversions ?? 0}
          </span>
        </div>
      )}
    </div>
  );
}

/**
 * Dual-series Revenue vs Advertising Spend Line Chart.
 */
export function RevenueSpendLineChart({
  data = [],
  currency = 'INR',
  revenueKey = 'revenue',
  spendKey = 'ad_spend',
}) {
  const ct = useChartTheme();
  if (!Array.isArray(data) || data.length === 0) {
    return <ChartEmptyState message="No Revenue or Ad Spend trend records yet." />;
  }

  return (
    <div className="w-full min-w-0">
      {data.length === 1 && <SinglePointNotice date={data[0].date} />}
      <div className="w-full h-[270px] min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 10, right: 16, left: 4, bottom: 4 }}>
            <CartesianGrid strokeDasharray="3 3" stroke={ct.border} vertical={false} />
            <XAxis
              dataKey="date"
              tick={{ fill: ct.textMuted, fontSize: 11 }}
              axisLine={{ stroke: ct.border }}
              tickLine={false}
            />
            <YAxis
              tickFormatter={(v) => formatCompactAxis(v, currency, true)}
              tick={{ fill: ct.textMuted, fontSize: 11 }}
              axisLine={false}
              tickLine={false}
              width={66}
            />
            <Tooltip content={<CustomTooltip currency={currency} valueType="currency" />} />
            <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8, color: ct.textMuted }} />
            <Line
              type="monotone"
              dataKey={revenueKey}
              name={`Revenue (${getCurrencySymbol(currency)})`}
              stroke={ct.chart1}
              strokeWidth={2.5}
              dot={{ r: 5, fill: ct.chart1, stroke: ct.cardBg, strokeWidth: 2 }}
              activeDot={{ r: 7 }}
              isAnimationActive={false}
            />
            <Line
              type="monotone"
              dataKey={spendKey}
              name={`Ad Spend (${getCurrencySymbol(currency)})`}
              stroke={ct.chart2}
              strokeWidth={2.5}
              dot={{ r: 5, fill: ct.chart2, stroke: ct.cardBg, strokeWidth: 2 }}
              activeDot={{ r: 7 }}
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/**
 * Single-series Trend Chart (Line for currency trends, Bar for discrete conversions).
 */
export function SingleMetricTrendChart({
  data = [],
  dataKey,
  label,
  currency = 'INR',
  isCurrency = false,
  color,
  variant = 'line',
}) {
  const ct = useChartTheme();
  const resolvedColor =
    color || (dataKey === 'ad_spend' ? ct.chart2 : dataKey === 'conversions' ? ct.chart3 : ct.chart1);
  if (!Array.isArray(data) || data.length === 0) {
    return <ChartEmptyState message={`No ${label.toLowerCase()} records yet.`} />;
  }

  return (
    <div className="w-full min-w-0">
      {data.length === 1 && variant === 'line' && <SinglePointNotice date={data[0].date} />}
      <div className="w-full h-[250px] min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          {variant === 'bar' ? (
            <BarChart data={data} margin={{ top: 10, right: 14, left: 4, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={ct.border} vertical={false} />
              <XAxis
                dataKey="date"
                tick={{ fill: ct.textMuted, fontSize: 11 }}
                axisLine={{ stroke: ct.border }}
                tickLine={false}
              />
              <YAxis
                tickFormatter={(v) => formatCompactAxis(v, currency, isCurrency)}
                tick={{ fill: ct.textMuted, fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                width={52}
                allowDecimals={false}
              />
              <Tooltip
                content={
                  <CustomTooltip
                    currency={currency}
                    valueType={isCurrency ? 'currency' : 'number'}
                  />
                }
              />
              <Bar
                dataKey={dataKey}
                name={label}
                fill={resolvedColor}
                radius={[6, 6, 0, 0]}
                maxBarSize={56}
                isAnimationActive={false}
              />
            </BarChart>
          ) : (
            <LineChart data={data} margin={{ top: 10, right: 14, left: 4, bottom: 4 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={ct.border} vertical={false} />
              <XAxis
                dataKey="date"
                tick={{ fill: ct.textMuted, fontSize: 11 }}
                axisLine={{ stroke: ct.border }}
                tickLine={false}
              />
              <YAxis
                tickFormatter={(v) => formatCompactAxis(v, currency, isCurrency)}
                tick={{ fill: ct.textMuted, fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                width={64}
              />
              <Tooltip
                content={
                  <CustomTooltip
                    currency={currency}
                    valueType={isCurrency ? 'currency' : 'number'}
                  />
                }
              />
              <Line
                type="monotone"
                dataKey={dataKey}
                name={label}
                stroke={resolvedColor}
                strokeWidth={2.5}
                dot={{ r: 5.5, fill: resolvedColor, stroke: ct.cardBg, strokeWidth: 2 }}
                activeDot={{ r: 7.5 }}
                isAnimationActive={false}
              />
            </LineChart>
          )}
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/**
 * Lead Quality Distribution Donut Chart (Hot, Warm, Cold) with explicit counts and percentages.
 */
export function LeadDonutChart({ distribution = [] }) {
  const ct = useChartTheme();
  const counts = {
    Hot: distribution.find((d) => d.category === 'Hot')?.count ?? 0,
    Warm: distribution.find((d) => d.category === 'Warm')?.count ?? 0,
    Cold: distribution.find((d) => d.category === 'Cold')?.count ?? 0,
  };
  const total = counts.Hot + counts.Warm + counts.Cold;

  if (total === 0) {
    return (
      <div className="h-[250px] flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 px-5 text-center">
        <p className="text-sm font-medium text-slate-600">No leads scored yet</p>
        <p className="text-xs text-slate-400 mt-1">
          Add leads in Lead Intelligence to see Hot / Warm / Cold quality tiers.
        </p>
      </div>
    );
  }

  const segments = [
    { name: 'Hot Leads', key: 'Hot', value: counts.Hot, color: ct.error },
    { name: 'Warm Leads', key: 'Warm', value: counts.Warm, color: ct.warning },
    { name: 'Cold Leads', key: 'Cold', value: counts.Cold, color: ct.info },
  ];
  const nonZero = segments.filter((s) => s.value > 0);

  return (
    <div className="space-y-4">
      <div className="relative w-full h-[210px] min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={nonZero}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              innerRadius={56}
              outerRadius={84}
              paddingAngle={nonZero.length > 1 ? 3 : 0}
              stroke={ct.cardBg}
              strokeWidth={2}
              isAnimationActive={false}
            >
              {nonZero.map((seg) => (
                <Cell key={seg.key} fill={seg.color} />
              ))}
            </Pie>
            <Tooltip
              formatter={(value, name) => {
                const pct = total > 0 ? ((Number(value) / total) * 100).toFixed(1) : '0.0';
                return [`${value} (${pct}%)`, name];
              }}
              contentStyle={{
                borderRadius: '0.75rem',
                border: '1px solid #334155',
                backgroundColor: '#0f172a',
                color: '#f8fafc',
                fontSize: '12px',
              }}
              itemStyle={{ color: '#f8fafc' }}
            />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold font-mono text-slate-900">{total}</span>
          <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
            Total Leads
          </span>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2">
        {segments.map((seg) => {
          const pct = Math.round((seg.value / total) * 100);
          return (
            <div
              key={seg.key}
              className="rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2 text-center"
            >
              <div className="flex items-center justify-center gap-1.5 text-xs font-medium text-slate-600">
                <span className="w-2 h-2 rounded-full" style={{ backgroundColor: seg.color }} />
                {seg.key}
              </div>
              <div className="mt-1 text-base font-bold font-mono text-slate-900">{seg.value}</div>
              <div className="text-[11px] text-slate-500">{pct}%</div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/**
 * Grouped Bar Chart comparing Revenue vs Ad Spend across Campaigns or Channels.
 */
export function GroupedComparisonBarChart({
  data = [],
  labelKey = 'channel',
  currency = 'INR',
  onItemClick,
}) {
  const ct = useChartTheme();
  if (!Array.isArray(data) || data.length === 0) {
    return <ChartEmptyState message="No comparison data recorded yet." />;
  }

  return (
    <div className="w-full h-[270px] min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 14, left: 4, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={ct.border} vertical={false} />
          <XAxis
            dataKey={labelKey}
            tickFormatter={(v) => truncateLabel(v, 18)}
            tick={{ fill: ct.textMuted, fontSize: 11 }}
            axisLine={{ stroke: ct.border }}
            tickLine={false}
          />
          <YAxis
            tickFormatter={(v) => formatCompactAxis(v, currency, true)}
            tick={{ fill: ct.textMuted, fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            width={64}
          />
          <Tooltip content={<CustomTooltip currency={currency} valueType="currency" />} />
          <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8, color: ct.textMuted }} />
          <Bar
            dataKey="revenue"
            name={`Revenue (${getCurrencySymbol(currency)})`}
            fill={ct.chart1}
            radius={[6, 6, 0, 0]}
            maxBarSize={48}
            isAnimationActive={false}
            className={onItemClick ? 'cursor-pointer' : ''}
            onClick={(barData) => onItemClick && onItemClick(barData)}
          />
          <Bar
            dataKey="ad_spend"
            name={`Ad Spend (${getCurrencySymbol(currency)})`}
            fill={ct.chart2}
            radius={[6, 6, 0, 0]}
            maxBarSize={48}
            isAnimationActive={false}
            className={onItemClick ? 'cursor-pointer' : ''}
            onClick={(barData) => onItemClick && onItemClick(barData)}
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/**
 * ROAS Comparison Bar Chart with 1.0x break-even reference threshold.
 */
export function RoasBarChart({ data = [], labelKey = 'channel' }) {
  const ct = useChartTheme();
  if (!Array.isArray(data) || data.length === 0) {
    return <ChartEmptyState message="No ROAS records yet." />;
  }

  const normalized = data.map((d) => ({
    ...d,
    roas: Number(d.roas ?? 0),
  }));

  return (
    <div className="w-full h-[250px] min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={normalized} margin={{ top: 18, right: 14, left: 0, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={ct.border} vertical={false} />
          <XAxis
            dataKey={labelKey}
            tickFormatter={(v) => truncateLabel(v, 18)}
            tick={{ fill: ct.textMuted, fontSize: 11 }}
            axisLine={{ stroke: ct.border }}
            tickLine={false}
          />
          <YAxis
            domain={[0, (max) => Math.max(2, Math.ceil((Number(max) || 0) * 1.2))]}
            tickFormatter={(v) => `${Number(v).toFixed(1)}x`}
            tick={{ fill: ct.textMuted, fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            width={48}
          />
          <Tooltip content={<CustomTooltip valueType="roas" />} />
          <ReferenceLine
            y={1}
            stroke={ct.warning}
            strokeDasharray="4 4"
            label={{
              value: '1.0x Break-even',
              position: 'insideTopRight',
              fill: ct.warning,
              fontSize: 11,
            }}
          />
          <Bar
            dataKey="roas"
            name="ROAS (x)"
            fill={ct.chart3}
            radius={[6, 6, 0, 0]}
            maxBarSize={52}
            isAnimationActive={false}
          >
            <LabelList
              dataKey="roas"
              position="top"
              formatter={(v) => `${Number(v ?? 0).toFixed(2)}x`}
              style={{ fill: ct.textPrimary, fontSize: 11, fontWeight: 600 }}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

/**
 * CTR (%) and Lead Conversion Rate (%) Grouped Bar Comparison Chart.
 */
export function RatesComparisonChart({ data = [], labelKey = 'channel' }) {
  const ct = useChartTheme();
  if (!Array.isArray(data) || data.length === 0) {
    return <ChartEmptyState message="No CTR or conversion rate records yet." />;
  }

  const normalized = data.map((d) => ({
    ...d,
    ctr_percent: Number(d.ctr_percent ?? 0),
    lead_conversion_rate_percent: Number(d.lead_conversion_rate_percent ?? 0),
  }));

  return (
    <div className="w-full h-[250px] min-w-0">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={normalized} margin={{ top: 18, right: 14, left: 0, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={ct.border} vertical={false} />
          <XAxis
            dataKey={labelKey}
            tickFormatter={(v) => truncateLabel(v, 18)}
            tick={{ fill: ct.textMuted, fontSize: 11 }}
            axisLine={{ stroke: ct.border }}
            tickLine={false}
          />
          <YAxis
            domain={[0, (max) => Math.max(5, Math.ceil((Number(max) || 0) * 1.2))]}
            tickFormatter={(v) => `${Number(v).toFixed(1)}%`}
            tick={{ fill: ct.textMuted, fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            width={48}
          />
          <Tooltip content={<CustomTooltip valueType="percent" />} />
          <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8, color: ct.textMuted }} />
          <Bar
            dataKey="ctr_percent"
            name="CTR (%)"
            fill={ct.chart4}
            radius={[6, 6, 0, 0]}
            maxBarSize={44}
            isAnimationActive={false}
          >
            <LabelList
              dataKey="ctr_percent"
              position="top"
              formatter={(v) => `${Number(v ?? 0).toFixed(1)}%`}
              style={{ fill: ct.textPrimary, fontSize: 11, fontWeight: 600 }}
            />
          </Bar>
          <Bar
            dataKey="lead_conversion_rate_percent"
            name="Lead Conv. Rate (%)"
            fill={ct.chart1}
            radius={[6, 6, 0, 0]}
            maxBarSize={44}
            isAnimationActive={false}
          >
            <LabelList
              dataKey="lead_conversion_rate_percent"
              position="top"
              formatter={(v) => `${Number(v ?? 0).toFixed(1)}%`}
              style={{ fill: ct.textPrimary, fontSize: 11, fontWeight: 600 }}
            />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
