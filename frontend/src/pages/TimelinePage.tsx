import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Brain, GitCommitHorizontal, MessageSquare, ThumbsUp } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import type { Customer, RetrievedMemory } from '../types';
import { CardSkeleton, EmptyState, HindsightStatusBadge } from '../components/StatusBadges';

interface TimelineEvent {
  id: string;
  kind: 'interaction' | 'feedback' | 'memory_op';
  sender: string;
  title: string;
  content: string;
  retrieved_memories: RetrievedMemory[];
  memory_explanation: string;
  hindsight_status: string;
  retained_to_hindsight: boolean;
  is_demo_seeded: boolean;
  timestamp: string;
}

interface TimelineResponse {
  customer: Customer;
  events: TimelineEvent[];
  live_hindsight_memories: {
    status: string;
    error?: string | null;
    items: Array<{ id: string; text: string; type?: string }>;
  };
}

export default function TimelinePage() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [customerId, setCustomerId] = useState(
    user?.role === 'customer'
      ? user.customer_id || ''
      : (searchParams.get('customerId') || 'CUST1001').toUpperCase()
  );
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null);
  const [selectedEvent, setSelectedEvent] = useState<TimelineEvent | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get<Customer[]>('/api/customers').then(setCustomers).catch(() => {});
  }, []);

  useEffect(() => {
    if (!customerId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    api
      .get<TimelineResponse>(`/api/customers/${encodeURIComponent(customerId)}/timeline`)
      .then((res) => {
        setTimeline(res);
        setSelectedEvent(res.events[0] || null);
      })
      .catch(() => setTimeline(null))
      .finally(() => setLoading(false));
  }, [customerId]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Customer Memory Timeline</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Watch how customer memory evolves across interactions, preferences, and feedback.
          </p>
        </div>

        {user?.role !== 'customer' && (
          <select
            value={customerId}
            onChange={(e) => setCustomerId(e.target.value)}
            className="input-field w-auto"
          >
            {customers.map((c) => (
              <option key={c.customer_id} value={c.customer_id}>
                {c.customer_id} — {c.name}
              </option>
            ))}
          </select>
        )}
      </div>

      {loading ? (
        <CardSkeleton rows={6} />
      ) : !timeline || timeline.events.length === 0 ? (
        <EmptyState
          icon={<GitCommitHorizontal className="w-6 h-6" />}
          title="No Timeline Events Yet"
          description="Start a support chat or run the CUST1001 demonstration to watch memory build over time."
        />
      ) : (
        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-7 space-y-4">
            {timeline.events.map((ev, index) => {
              const Icon =
                ev.kind === 'feedback'
                  ? ThumbsUp
                  : ev.kind === 'memory_op'
                    ? Brain
                    : MessageSquare;
              const isSelected = selectedEvent?.id === ev.id;
              return (
                <button
                  key={ev.id}
                  onClick={() => setSelectedEvent(ev)}
                  className={`w-full text-left card-surface p-4 transition-all ${
                    isSelected ? 'ring-2 ring-blue-500 border-blue-500/40' : 'hover:border-slate-400/50'
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <div className="w-9 h-9 rounded-xl bg-blue-500/10 text-blue-500 flex items-center justify-center shrink-0 mt-0.5">
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="flex-1 min-w-0 space-y-1">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <span className="text-xs font-mono text-slate-400">
                          Event #{index + 1} · {new Date(ev.timestamp).toLocaleString()}
                        </span>
                        <HindsightStatusBadge status={ev.hindsight_status} />
                      </div>
                      <div className="font-semibold text-sm">{ev.title}</div>
                      <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">
                        {ev.content}
                      </p>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Detail Inspector */}
          <div className="lg:col-span-5 space-y-4">
            {selectedEvent && (
              <div className="card-surface p-5 space-y-4 sticky top-24">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-mono uppercase text-blue-500 font-semibold">
                    {selectedEvent.kind}
                  </span>
                  <HindsightStatusBadge status={selectedEvent.hindsight_status} />
                </div>
                <h2 className="font-semibold text-base">{selectedEvent.title}</h2>
                <p className="text-sm text-slate-700 dark:text-slate-200 whitespace-pre-wrap">
                  {selectedEvent.content}
                </p>

                {selectedEvent.memory_explanation && (
                  <div className="p-3 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs">
                    <div className="font-semibold mb-1 text-slate-500">Memory Explanation</div>
                    {selectedEvent.memory_explanation}
                  </div>
                )}

                {selectedEvent.retrieved_memories?.length > 0 && (
                  <div className="space-y-2">
                    <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Related Memories Used
                    </div>
                    {selectedEvent.retrieved_memories.map((m, idx) => (
                      <div key={m.id || idx} className="p-2.5 rounded-xl bg-violet-500/5 border border-violet-500/20 text-xs">
                        <span className="font-mono text-violet-400">[{m.type || 'memory'}]</span> {m.text}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
