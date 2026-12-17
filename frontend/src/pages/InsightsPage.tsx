import { useEffect, useState } from 'react';
import { Activity, Brain, CheckCircle2, Info, XCircle } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import { CardSkeleton, HindsightStatusBadge } from '../components/StatusBadges';

interface InsightsData {
  hindsight_connected: boolean;
  hindsight_configured: boolean;
  total_hindsight_records: number | null;
  hindsight_bank_counts: Array<{
    customer_id: string;
    customer_name: string;
    bank_id: string;
    memory_count: number;
  }>;
  total_logged_operations: number;
  successful_operations: number;
  failed_operations: number;
  operation_breakdown: Array<{ operation: string; count: number }>;
  recent_memory_updates: Array<{
    id: number;
    customer_id: string;
    operation: string;
    status: string;
    summary: string;
    category: string;
    created_at: string;
  }>;
  recurring_issues: Array<{ category: string; count: number }>;
  preferences_discovered: Array<{
    customer_id: string;
    customer_name: string;
    preferred_channel: string;
    technical_env: string;
  }>;
  successful_resolutions: Array<{ customer_id: string; type: string; note: string; created_at: string }>;
  failed_resolution_patterns: Array<{ customer_id: string; type: string; note: string; created_at: string }>;
  learning_note: string;
}

export default function InsightsPage() {
  const [data, setData] = useState<InsightsData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get<InsightsData>('/api/analytics/insights')
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <CardSkeleton rows={6} />;
  if (!data) return <div className="p-6 text-rose-500">Failed to load Memory Intelligence.</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Memory Intelligence</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Insights computed strictly from real Hindsight memory banks and application records.
          </p>
        </div>
        <HindsightStatusBadge status={data.hindsight_connected ? 'connected' : data.hindsight_configured ? 'error' : 'not_configured'} />
      </div>

      {/* Transparent Learning Architecture Notice */}
      <div className="p-4 rounded-xl bg-blue-500/10 border border-blue-500/20 flex items-start gap-3 text-xs text-slate-700 dark:text-slate-200">
        <Info className="w-4 h-4 text-blue-500 shrink-0 mt-0.5" />
        <span>{data.learning_note}</span>
      </div>

      {/* KPIs */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="card-surface p-5">
          <div className="text-xs text-slate-500">Hindsight Memory Records</div>
          <div className="text-2xl font-bold mt-2">
            {data.total_hindsight_records !== null ? data.total_hindsight_records : 'Unavailable'}
          </div>
          <div className="text-xs text-slate-500 mt-1">
            {data.hindsight_connected ? 'Live total across customer banks' : 'Requires live Hindsight connection'}
          </div>
        </div>
        <div className="card-surface p-5">
          <div className="text-xs text-slate-500">Memory API Operations</div>
          <div className="text-2xl font-bold mt-2">{data.total_logged_operations}</div>
          <div className="text-xs text-slate-500 mt-1">
            {data.successful_operations} succeeded · {data.failed_operations} failed
          </div>
        </div>
        <div className="card-surface p-5">
          <div className="text-xs text-slate-500">Preferences Discovered</div>
          <div className="text-2xl font-bold mt-2">{data.preferences_discovered.length}</div>
          <div className="text-xs text-slate-500 mt-1">Active customer channel preferences</div>
        </div>
        <div className="card-surface p-5">
          <div className="text-xs text-slate-500">Resolution Outcomes</div>
          <div className="text-2xl font-bold mt-2">
            {data.successful_resolutions.length} / {data.failed_resolution_patterns.length}
          </div>
          <div className="text-xs text-slate-500 mt-1">Successful vs. failed feedback patterns</div>
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="card-surface p-5">
          <h2 className="font-semibold text-base flex items-center gap-2 mb-4">
            <Activity className="w-4 h-4 text-blue-500" /> Memory Retrieval &amp; Write Operations
          </h2>
          <div className="h-56">
            {data.operation_breakdown.length === 0 ? (
              <div className="h-full flex items-center justify-center text-xs text-slate-500">
                Run AI chat or demo steps to record Hindsight operation metrics.
              </div>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.operation_breakdown}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                  <XAxis dataKey="operation" tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      border: '1px solid #1e293b',
                      borderRadius: '12px',
                      color: '#f8fafc',
                      fontSize: '12px',
                    }}
                  />
                  <Bar dataKey="count" fill="#3b82f6" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="card-surface p-5 space-y-3">
          <h2 className="font-semibold text-base flex items-center gap-2">
            <Brain className="w-4 h-4 text-violet-500" /> Discovered Customer Preferences
          </h2>
          <div className="space-y-2 max-h-56 overflow-y-auto">
            {data.preferences_discovered.map((p) => (
              <div key={p.customer_id} className="p-3 rounded-xl bg-slate-100/80 dark:bg-slate-900/70 text-xs flex justify-between gap-2">
                <div>
                  <span className="font-semibold">{p.customer_name}</span>{' '}
                  <span className="font-mono text-blue-500">({p.customer_id})</span>
                  <div className="text-slate-500 mt-0.5">{p.technical_env || 'Standard browser'}</div>
                </div>
                <span className="px-2.5 py-1 rounded-lg bg-emerald-500/10 text-emerald-500 font-medium self-start">
                  {p.preferred_channel}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Successful vs Failed Patterns & Recent Memory Updates */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="card-surface p-5 space-y-4">
          <h2 className="font-semibold text-base">Successful vs. Failed Resolution Patterns</h2>
          <div className="space-y-2">
            {data.successful_resolutions.map((s, i) => (
              <div key={`s-${i}`} className="p-3 rounded-xl bg-emerald-500/5 border border-emerald-500/20 text-xs flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                <div>
                  <span className="font-mono text-emerald-500">{s.customer_id}</span> · {s.note || s.type}
                </div>
              </div>
            ))}
            {data.failed_resolution_patterns.map((f, i) => (
              <div key={`f-${i}`} className="p-3 rounded-xl bg-rose-500/5 border border-rose-500/20 text-xs flex items-start gap-2">
                <XCircle className="w-4 h-4 text-rose-500 shrink-0 mt-0.5" />
                <div>
                  <span className="font-mono text-rose-500">{f.customer_id}</span> · {f.note || f.type}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card-surface p-5 space-y-3">
          <h2 className="font-semibold text-base">Recent Memory Activity</h2>
          {data.recent_memory_updates.length === 0 ? (
            <p className="text-xs text-slate-500">No memory updates logged yet.</p>
          ) : (
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {data.recent_memory_updates.map((u) => (
                <div key={u.id} className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-800 text-xs flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <span className="font-mono text-blue-500 mr-1.5">{u.customer_id}</span>
                    <span className="font-semibold uppercase mr-1.5">{u.operation}</span>
                    <span className="text-slate-500 truncate">{u.summary}</span>
                  </div>
                  <HindsightStatusBadge status={u.status} />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
