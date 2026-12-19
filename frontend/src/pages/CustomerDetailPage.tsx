import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Brain,
  CheckCircle2,
  MessageSquare,
  Repeat,
  Ticket as TicketIcon,
} from 'lucide-react';
import { api } from '../services/api';
import type { Customer, Feedback, Ticket } from '../types';
import {
  CardSkeleton,
  HindsightStatusBadge,
  PriorityBadge,
  TicketStatusBadge,
} from '../components/StatusBadges';

interface ProfileResponse {
  customer: Customer;
  smart_context: {
    unresolved_count: number;
    repeated_complaint_detected: boolean;
    repeated_categories: string[];
    failed_resolution_count: number;
    successful_resolution_count: number;
    hindsight_reflection?: string | null;
    hindsight_reflection_status: string;
  };
  tickets: Ticket[];
  conversations: Array<{
    id: number;
    conversation_uid: string;
    title: string;
    status: string;
    message_count: number;
    updated_at: string;
  }>;
  feedbacks: Feedback[];
  frequent_issues: Array<{ category: string; count: number }>;
  hindsight_memories: {
    status: string;
    error?: string | null;
    items: Array<{ id: string; text: string; type?: string }>;
    bank_id: string;
  };
}

export default function CustomerDetailPage() {
  const { customerId } = useParams<{ customerId: string }>();
  const [data, setData] = useState<ProfileResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!customerId) return;
    setLoading(true);
    api
      .get<ProfileResponse>(`/api/customers/${encodeURIComponent(customerId)}/profile`)
      .then(setData)
      .finally(() => setLoading(false));
  }, [customerId]);

  if (loading) return <CardSkeleton rows={6} />;
  if (!data) return <div className="p-6 text-rose-500">Customer profile not found.</div>;

  const { customer, smart_context, tickets, conversations, feedbacks, hindsight_memories } = data;
  const resolvedTickets = tickets.filter((t) => t.status === 'Resolved');
  const unresolvedTickets = tickets.filter((t) => t.status !== 'Resolved');

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <Link to="/app/customers" className="text-xs text-blue-500 inline-flex items-center gap-1 hover:underline">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Customers
          </Link>
          <h1 className="text-2xl font-bold tracking-tight">
            {customer.name}{' '}
            <span className="font-mono text-base text-blue-500">({customer.customer_id})</span>
          </h1>
          <p className="text-sm text-slate-500">
            {customer.email} · {customer.company || 'Individual'} · {customer.plan_tier} Plan
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to={`/app/chat?customerId=${encodeURIComponent(customer.customer_id)}`} className="btn-primary text-xs">
            <MessageSquare className="w-4 h-4" /> Open Support Chat
          </Link>
          <Link to={`/app/memory?customerId=${encodeURIComponent(customer.customer_id)}`} className="btn-secondary text-xs">
            <Brain className="w-4 h-4" /> Memory Inspector
          </Link>
          <Link to={`/app/timeline?customerId=${encodeURIComponent(customer.customer_id)}`} className="btn-secondary text-xs">
            Timeline
          </Link>
        </div>
      </div>

      {/* Detection Alerts */}
      <div className="grid sm:grid-cols-3 gap-4">
        <div className="card-surface p-4 space-y-1">
          <div className="text-xs text-slate-500">Preferences &amp; Tech Environment</div>
          <div className="font-semibold text-sm">
            Channel: {customer.preferred_channel || 'Not captured yet'}
          </div>
          <div className="text-xs text-slate-500 truncate">
            Env: {customer.technical_env || 'Not specified'}
          </div>
        </div>

        <div className="card-surface p-4 space-y-1">
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-500" /> Unresolved Issue Detection
          </div>
          <div className="font-semibold text-sm">
            {unresolvedTickets.length} Unresolved · {resolvedTickets.length} Resolved
          </div>
          <div className="text-xs text-slate-500">
            {smart_context.failed_resolution_count} failed solution feedback recorded
          </div>
        </div>

        <div className="card-surface p-4 space-y-1">
          <div className="text-xs text-slate-500 flex items-center gap-1">
            <Repeat className="w-3.5 h-3.5 text-rose-500" /> Repeated Complaint Detection
          </div>
          <div className="font-semibold text-sm">
            {smart_context.repeated_complaint_detected
              ? `Detected: ${smart_context.repeated_categories.join(', ')}`
              : 'No repeated category alerts'}
          </div>
          <div className="text-xs text-slate-500">
            {data.frequent_issues.map((f) => `${f.category} (${f.count})`).join(', ') || 'No tickets'}
          </div>
        </div>
      </div>

      {/* Hindsight Memories */}
      <div className="card-surface p-5 space-y-3">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div>
            <h2 className="font-semibold text-base flex items-center gap-2">
              <Brain className="w-4 h-4 text-violet-500" /> Relevant Hindsight Memories
            </h2>
            <p className="text-xs font-mono text-slate-500">Bank: {hindsight_memories.bank_id}</p>
          </div>
          <HindsightStatusBadge status={hindsight_memories.status} />
        </div>
        {smart_context.hindsight_reflection && (
          <div className="p-3.5 rounded-xl bg-blue-500/10 border border-blue-500/20 text-xs">
            <strong>Hindsight Reflection Summary:</strong> {smart_context.hindsight_reflection}
          </div>
        )}
        {hindsight_memories.items.length === 0 ? (
          <p className="text-xs text-slate-500">
            {hindsight_memories.error || 'No live Hindsight memories stored in this bank yet.'}
          </p>
        ) : (
          <div className="grid sm:grid-cols-2 gap-3">
            {hindsight_memories.items.map((m) => (
              <div key={m.id} className="p-3 rounded-xl bg-slate-100 dark:bg-slate-900 text-xs space-y-1">
                <span className="font-mono text-violet-400 uppercase">[{m.type || 'memory'}]</span>
                <p className="text-slate-700 dark:text-slate-200">{m.text}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Tickets & Conversations & Feedback */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="card-surface p-5 space-y-3">
          <h2 className="font-semibold text-base flex items-center gap-2">
            <TicketIcon className="w-4 h-4 text-blue-500" /> Tickets ({tickets.length})
          </h2>
          {tickets.length === 0 ? (
            <p className="text-xs text-slate-500">No tickets for this customer.</p>
          ) : (
            <div className="space-y-2.5">
              {tickets.map((t) => (
                <div key={t.ticket_id} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs text-blue-500">{t.ticket_id}</span>
                    <div className="flex items-center gap-1.5">
                      <PriorityBadge priority={t.priority} />
                      <TicketStatusBadge status={t.status} />
                    </div>
                  </div>
                  <div className="text-sm font-medium">{t.subject}</div>
                  {t.resolution_notes && (
                    <div className="text-xs text-emerald-500 flex items-center gap-1">
                      <CheckCircle2 className="w-3 h-3" /> {t.resolution_notes}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card-surface p-5 space-y-3">
          <h2 className="font-semibold text-base">
            Conversations ({conversations.length}) &amp; Feedback ({feedbacks.length})
          </h2>
          <div className="space-y-2">
            {conversations.map((c) => (
              <div key={c.conversation_uid} className="p-3 rounded-xl bg-slate-100/70 dark:bg-slate-900/70 text-xs flex justify-between">
                <div>
                  <div className="font-medium text-sm">{c.title}</div>
                  <div className="font-mono text-slate-500">{c.conversation_uid} · {c.message_count} messages</div>
                </div>
                <span className="capitalize text-slate-500">{c.status}</span>
              </div>
            ))}
          </div>
          {feedbacks.length > 0 && (
            <div className="pt-3 border-t border-slate-200 dark:border-slate-800 space-y-2">
              <div className="text-xs font-semibold uppercase text-slate-500">Feedback History</div>
              {feedbacks.map((f) => (
                <div key={f.id} className="text-xs p-2.5 rounded-xl border border-slate-200 dark:border-slate-800">
                  <span className="font-semibold capitalize">{f.feedback_type.replace('_', ' ')}</span>
                  {f.comment ? ` — ${f.comment}` : ''}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
