import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertCircle,
  Brain,
  CheckCircle2,
  Clock,
  MessageSquare,
  Smile,
  Ticket,
  Users,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/api';
import { CardSkeleton, HindsightStatusBadge } from '../components/StatusBadges';

interface DashboardData {
  window_days: number;
  kpis: {
    total_customers: number;
    live_customers: number;
    demo_seeded_customers: number;
    total_conversations: number;
    escalated_conversations: number;
    total_tickets: number;
    live_tickets: number;
    open_tickets: number;
    resolved_tickets: number;
    avg_response_time_ms: number;
    csat_percentage: number;
    feedback_total: number;
    ai_memory_operations: number;
    live_successful_memory_ops: number;
  };
  charts: {
    activity_trend: Array<{ date: string; tickets: number; resolved: number; memory_ops: number }>;
    frequent_issues: Array<{ category: string; count: number }>;
    ticket_status_breakdown: Array<{ status: string; count: number }>;
  };
  recent_interactions: Array<{
    conversation_uid: string;
    customer_id: string;
    title: string;
    status: string;
    escalated: boolean;
    is_demo_seeded: boolean;
    last_message: string;
    updated_at: string;
  }>;
  hindsight_configured: boolean;
}

export default function DashboardPage() {
  const [days, setDays] = useState(30);
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchDashboard = () => {
    setLoading(true);
    api
      .get<DashboardData>(`/api/analytics/dashboard?days=${days}`)
      .then((res) => {
        setData(res);
        setError('');
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load dashboard'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchDashboard();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [days]);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <CardSkeleton rows={2} />
          <CardSkeleton rows={2} />
          <CardSkeleton rows={2} />
          <CardSkeleton rows={2} />
        </div>
        <CardSkeleton rows={6} />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="card-surface p-6 text-rose-500 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <AlertCircle className="w-5 h-5" />
          <span>{error || 'Unable to load dashboard metrics.'}</span>
        </div>
        <button onClick={fetchDashboard} className="btn-secondary text-xs">
          Retry
        </button>
      </div>
    );
  }

  const { kpis } = data;
  const statCards = [
    {
      label: 'Total Customers',
      value: kpis.total_customers,
      sub: `${kpis.live_customers} live · ${kpis.demo_seeded_customers} demo seeded`,
      icon: Users,
      accent: 'text-blue-500 bg-blue-500/10',
    },
    {
      label: 'Open / Resolved Tickets',
      value: `${kpis.open_tickets} / ${kpis.resolved_tickets}`,
      sub: `${kpis.total_conversations} chats (${kpis.escalated_conversations} escalated)`,
      icon: Ticket,
      accent: 'text-violet-500 bg-violet-500/10',
    },
    {
      label: 'Avg AI Response Time',
      value: kpis.avg_response_time_ms ? `${kpis.avg_response_time_ms} ms` : 'N/A',
      sub: 'Measured from real AI replies',
      icon: Clock,
      accent: 'text-indigo-500 bg-indigo-500/10',
    },
    {
      label: 'Customer Satisfaction',
      value: kpis.feedback_total ? `${kpis.csat_percentage}%` : 'No ratings',
      sub: `${kpis.feedback_total} feedback submissions`,
      icon: Smile,
      accent: 'text-emerald-500 bg-emerald-500/10',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Support Intelligence Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Real-time analytics clearly separating seeded demo data from live Hindsight operations.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {[7, 30, 90].map((d) => (
            <button
              key={d}
              onClick={() => setDays(d)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-colors ${
                days === d
                  ? 'bg-blue-600 text-white border-blue-600'
                  : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300'
              }`}
            >
              Last {d}d
            </button>
          ))}
        </div>
      </div>

      {/* Hindsight Banner */}
      <div className="card-surface p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-blue-500/10 text-blue-500 flex items-center justify-center">
            <Brain className="w-5 h-5" />
          </div>
          <div>
            <div className="text-sm font-semibold flex items-center gap-2">
              Hindsight Memory Operations: {kpis.ai_memory_operations} logged
              <HindsightStatusBadge status={data.hindsight_configured ? 'connected' : 'not_configured'} />
            </div>
            <div className="text-xs text-slate-500">
              {kpis.live_successful_memory_ops} live Hindsight calls succeeded in the last {days} days.
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Link to="/app/demo" className="btn-primary text-xs px-3 py-2">
            Run CUST1001 Demo
          </Link>
          <Link to="/app/chat" className="btn-secondary text-xs px-3 py-2">
            Open AI Chat
          </Link>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="card-surface p-5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  {card.label}
                </span>
                <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${card.accent}`}>
                  <Icon className="w-4 h-4" />
                </div>
              </div>
              <div className="text-2xl font-bold">{card.value}</div>
              <div className="text-xs text-slate-500">{card.sub}</div>
            </div>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-3 gap-6">
        <div className="card-surface p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-semibold text-base flex items-center gap-2">
                <Activity className="w-4 h-4 text-blue-500" /> Support &amp; Memory Activity Trend
              </h2>
              <p className="text-xs text-slate-500">Tickets created, resolved, and Hindsight operations</p>
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.charts.activity_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#94a3b8' }} />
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
                <Area type="monotone" dataKey="tickets" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.2} name="Tickets" />
                <Area type="monotone" dataKey="resolved" stroke="#10b981" fill="#10b981" fillOpacity={0.2} name="Resolved" />
                <Area type="monotone" dataKey="memory_ops" stroke="#8b5cf6" fill="#8b5cf6" fillOpacity={0.2} name="Memory Ops" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h2 className="font-semibold text-base mb-1">Frequently Reported Issues</h2>
          <p className="text-xs text-slate-500 mb-4">Ticket volume by category</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.frequent_issues} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.15)" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <YAxis dataKey="category" type="category" width={110} tick={{ fontSize: 11, fill: '#94a3b8' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    border: '1px solid #1e293b',
                    borderRadius: '12px',
                    color: '#f8fafc',
                    fontSize: '12px',
                  }}
                />
                <Bar dataKey="count" fill="#6366f1" radius={[0, 6, 6, 0]} name="Tickets" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Interactions */}
      <div className="card-surface p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-base flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-violet-500" /> Recent Customer Interactions
          </h2>
          <Link to="/app/chat" className="text-xs text-blue-500 hover:underline font-medium">
            Open Chat →
          </Link>
        </div>
        <div className="divide-y divide-slate-200 dark:divide-slate-800">
          {data.recent_interactions.map((item) => (
            <div key={item.conversation_uid} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-mono text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-blue-500">
                    {item.customer_id}
                  </span>
                  <span className="text-sm font-medium truncate">{item.title}</span>
                  {item.is_demo_seeded ? (
                    <span className="text-[11px] px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
                      Demo Seeded
                    </span>
                  ) : (
                    <span className="text-[11px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                      Live
                    </span>
                  )}
                </div>
                <p className="text-xs text-slate-500 truncate mt-1">{item.last_message}</p>
              </div>
              <div className="flex items-center gap-2 shrink-0 text-xs text-slate-500">
                {item.escalated && (
                  <span className="px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-500 border border-rose-500/20">
                    Escalated
                  </span>
                )}
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500" />
                <span className="capitalize">{item.status}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
