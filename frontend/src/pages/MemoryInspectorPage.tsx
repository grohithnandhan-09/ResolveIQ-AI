import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Brain,
  Edit3,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { Customer, MemoryActivityLog, RetrievedMemory } from '../types';
import {
  CardSkeleton,
  ConfirmDialog,
  EmptyState,
  HindsightStatusBadge,
} from '../components/StatusBadges';

interface MemoryInspectResponse {
  customer_id: string;
  customer_name: string;
  bank_id: string;
  hindsight_status: string;
  success: boolean;
  error?: string | null;
  total: number;
  memories: Array<{
    id: string;
    text: string;
    type?: string;
    fact_type?: string;
    context?: string;
    mentioned_at?: string;
    state?: string;
    metadata?: Record<string, unknown>;
  }>;
  activity_logs: MemoryActivityLog[];
}

export default function MemoryInspectorPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [searchParams] = useSearchParams();
  const isStaff = user?.role === 'admin' || user?.role === 'agent';
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [customerId, setCustomerId] = useState(
    user?.role === 'customer'
      ? user.customer_id || ''
      : (searchParams.get('customerId') || 'CUST1001').toUpperCase()
  );
  const [data, setData] = useState<MemoryInspectResponse | null>(null);
  const [loading, setLoading] = useState(true);

  // Recall tester
  const [recallQuery, setRecallQuery] = useState('');
  const [recallResults, setRecallResults] = useState<RetrievedMemory[] | null>(null);
  const [recalling, setRecalling] = useState(false);

  // Reflect tester
  const [reflectQuery, setReflectQuery] = useState('');
  const [reflectionText, setReflectionText] = useState<string | null>(null);
  const [reflecting, setReflecting] = useState(false);

  // Retain manual memory
  const [newMemoryText, setNewMemoryText] = useState('');
  const [newMemoryCategory, setNewMemoryCategory] = useState('preference');
  const [retaining, setRetaining] = useState(false);

  // Edit / Privacy Controls
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState('');
  const [clearDialogOpen, setClearDialogOpen] = useState(false);

  useEffect(() => {
    api.get<Customer[]>('/api/customers').then(setCustomers).catch(() => {});
  }, []);

  const loadMemories = async (cid: string) => {
    if (!cid) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setRecallResults(null);
    setReflectionText(null);
    try {
      const res = await api.get<MemoryInspectResponse>(`/api/memory/${encodeURIComponent(cid)}`);
      setData(res);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to inspect memories', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMemories(customerId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [customerId]);

  const handleRetain = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newMemoryText.trim()) return;
    setRetaining(true);
    try {
      await api.post('/api/memory/retain', {
        customer_id: customerId,
        content: newMemoryText.trim(),
        category: newMemoryCategory,
      });
      setNewMemoryText('');
      showToast('Memory retained into Hindsight bank!', 'success');
      await loadMemories(customerId);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Retain failed', 'error');
    } finally {
      setRetaining(false);
    }
  };

  const handleRecallTest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recallQuery.trim()) return;
    setRecalling(true);
    try {
      const res = await api.post<{
        success: boolean;
        error?: string;
        results: RetrievedMemory[];
      }>('/api/memory/recall', {
        customer_id: customerId,
        query: recallQuery.trim(),
        budget: 'mid',
      });
      if (!res.success && res.error) {
        showToast(res.error, 'error');
      }
      setRecallResults(res.results || []);
      await loadMemories(customerId);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Recall test failed', 'error');
    } finally {
      setRecalling(false);
    }
  };

  const handleReflectTest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reflectQuery.trim()) return;
    setReflecting(true);
    try {
      const res = await api.post<{ reflection: { text: string } }>(
        `/api/memory/${encodeURIComponent(customerId)}/reflect?query=${encodeURIComponent(
          reflectQuery.trim()
        )}`
      );
      setReflectionText(res.reflection?.text || '');
      await loadMemories(customerId);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Reflect failed', 'error');
    } finally {
      setReflecting(false);
    }
  };

  const handleSaveEdit = async (memoryId: string) => {
    try {
      await api.patch(`/api/memory/${encodeURIComponent(customerId)}/units/${memoryId}`, {
        text: editingText,
        reason: 'Corrected by support team via Memory Inspector',
      });
      setEditingId(null);
      showToast('Memory updated in Hindsight.', 'success');
      await loadMemories(customerId);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Update failed', 'error');
    }
  };

  const handleInvalidate = async (memoryId: string) => {
    try {
      await api.patch(`/api/memory/${encodeURIComponent(customerId)}/units/${memoryId}`, {
        state: 'invalidated',
        reason: 'Invalidated via ResolveIQ Privacy Controls',
      });
      showToast('Memory invalidated in Hindsight.', 'success');
      await loadMemories(customerId);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Invalidation failed', 'error');
    }
  };

  const handleClearBank = async () => {
    try {
      await api.delete(`/api/memory/${encodeURIComponent(customerId)}/clear`);
      setClearDialogOpen(false);
      showToast(`Cleared Hindsight memory bank for ${customerId}.`, 'success');
      await loadMemories(customerId);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to clear bank', 'error');
    }
  };

  const canWrite = isStaff;
  const canEditPrivacy = isStaff || (user?.role === 'customer' && user.customer_id === customerId);
  const canClearBank =
    user?.role === 'admin' || (user?.role === 'customer' && user.customer_id === customerId);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            {isStaff ? 'Hindsight Memory Inspector' : 'My Memory & Privacy Controls'}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {isStaff
              ? 'Inspect, test recall/reflect, and manage customer privacy controls on real Hindsight banks.'
              : 'Review what ResolveIQ AI remembers about you. You can correct, remove, or clear your own memories anytime.'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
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
          <button onClick={() => loadMemories(customerId)} className="btn-secondary">
            <RefreshCw className="w-4 h-4" /> Refresh
          </button>
          {canClearBank && (
            <button
              onClick={() => setClearDialogOpen(true)}
              className="px-3.5 py-2.5 rounded-xl text-sm font-medium bg-rose-500/10 text-rose-500 border border-rose-500/20 hover:bg-rose-500/20"
            >
              <Trash2 className="w-4 h-4 inline mr-1" /> {isStaff ? 'Clear Bank' : 'Clear My Memory'}
            </button>
          )}
        </div>
      </div>

      {loading ? (
        <CardSkeleton rows={5} />
      ) : data ? (
        <>
          {/* Bank Status Card */}
          <div className="card-surface p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="font-semibold text-base">
                  {data.customer_name} ({data.customer_id})
                </span>
                <HindsightStatusBadge status={data.hindsight_status} />
              </div>
              <div className="text-xs font-mono text-slate-500">
                Hindsight Bank ID: {data.bank_id} · Stored Units Returned: {data.memories.length}
              </div>
              {data.error && (
                <div className="text-xs text-amber-500 mt-1">
                  Hindsight response: {data.error}
                </div>
              )}
            </div>
          </div>

          {/* Retain + Recall + Reflect interactive tools */}
          {canWrite && (
            <div className="grid lg:grid-cols-3 gap-4">
              <form onSubmit={handleRetain} className="card-surface p-4 space-y-3">
                <div className="text-sm font-semibold flex items-center gap-1.5">
                  <Plus className="w-4 h-4 text-blue-500" /> Retain New Memory
                </div>
                <select
                  value={newMemoryCategory}
                  onChange={(e) => setNewMemoryCategory(e.target.value)}
                  className="input-field text-xs"
                >
                  <option value="preference">Customer Preference</option>
                  <option value="complaint">Complaint / Issue</option>
                  <option value="technical_context">Technical / Account Context</option>
                  <option value="resolution">Suggested / Verified Resolution</option>
                </select>
                <textarea
                  rows={2}
                  value={newMemoryText}
                  onChange={(e) => setNewMemoryText(e.target.value)}
                  placeholder="e.g., Customer prefers email notifications and uses macOS Chrome."
                  className="input-field text-xs"
                />
                <button type="submit" disabled={retaining} className="btn-primary w-full text-xs">
                  {retaining ? 'Retaining...' : 'Retain in Hindsight'}
                </button>
              </form>

              <form onSubmit={handleRecallTest} className="card-surface p-4 space-y-3">
                <div className="text-sm font-semibold flex items-center gap-1.5">
                  <Search className="w-4 h-4 text-violet-500" /> Test TEMPR Recall
                </div>
                <input
                  value={recallQuery}
                  onChange={(e) => setRecallQuery(e.target.value)}
                  placeholder="e.g., What is the customer's preferred channel?"
                  className="input-field text-xs"
                />
                <button type="submit" disabled={recalling} className="btn-secondary w-full text-xs">
                  {recalling ? 'Searching...' : 'Run Hindsight Recall'}
                </button>
                {recallResults && (
                  <div className="text-xs space-y-1.5 max-h-32 overflow-y-auto pt-1">
                    {recallResults.length === 0 ? (
                      <span className="text-slate-500">0 memories matched.</span>
                    ) : (
                      recallResults.map((r, idx) => (
                        <div key={r.id || idx} className="p-2 rounded-lg bg-slate-100 dark:bg-slate-900">
                          <span className="font-mono text-violet-400">[{r.type || 'fact'}]</span>{' '}
                          {r.text}
                        </div>
                      ))
                    )}
                  </div>
                )}
              </form>

              <form onSubmit={handleReflectTest} className="card-surface p-4 space-y-3">
                <div className="text-sm font-semibold flex items-center gap-1.5">
                  <Sparkles className="w-4 h-4 text-emerald-500" /> Test Hindsight Reflect
                </div>
                <input
                  value={reflectQuery}
                  onChange={(e) => setReflectQuery(e.target.value)}
                  placeholder="e.g., How should we handle Alex's next reply?"
                  className="input-field text-xs"
                />
                <button type="submit" disabled={reflecting} className="btn-secondary w-full text-xs">
                  {reflecting ? 'Reasoning...' : 'Run Hindsight Reflect'}
                </button>
                {reflectionText && (
                  <div className="text-xs p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20 max-h-32 overflow-y-auto">
                    {reflectionText}
                  </div>
                )}
              </form>
            </div>
          )}

          {/* Stored Hindsight Memories + Activity Log */}
          <div className="grid lg:grid-cols-12 gap-6">
            <div className="lg:col-span-7 space-y-3">
              <h2 className="font-semibold text-base">Stored Hindsight Memory Units</h2>
              {data.memories.length === 0 ? (
                <EmptyState
                  icon={<Brain className="w-6 h-6" />}
                  title="No Hindsight Memories Returned"
                  description={
                    data.hindsight_status === 'not_configured'
                      ? 'Configure HINDSIGHT_API_KEY in backend/.env or Admin Settings to inspect live memories.'
                      : 'No memories exist in this bank yet. Chat with this customer or use Retain New Memory above.'
                  }
                />
              ) : (
                data.memories.map((m) => (
                  <div key={m.id} className="card-surface p-4 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="px-2 py-0.5 rounded bg-blue-500/10 text-blue-500 font-mono text-xs uppercase">
                          {m.type || m.fact_type || 'memory'}
                        </span>
                        <span className="text-xs font-mono text-slate-400">{m.id}</span>
                      </div>
                      {canEditPrivacy && (
                        <div className="flex items-center gap-1.5">
                          <button
                            onClick={() => {
                              setEditingId(m.id);
                              setEditingText(m.text);
                            }}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-blue-500 hover:bg-blue-500/10"
                            title="Edit / Correct memory"
                          >
                            <Edit3 className="w-3.5 h-3.5" />
                          </button>
                          <button
                            onClick={() => handleInvalidate(m.id)}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-500/10"
                            title="Invalidate / Remove memory"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      )}
                    </div>

                    {editingId === m.id ? (
                      <div className="space-y-2">
                        <textarea
                          rows={2}
                          value={editingText}
                          onChange={(e) => setEditingText(e.target.value)}
                          className="input-field text-sm"
                        />
                        <div className="flex gap-2">
                          <button onClick={() => handleSaveEdit(m.id)} className="btn-primary text-xs px-3 py-1.5">
                            Save Correction
                          </button>
                          <button onClick={() => setEditingId(null)} className="btn-secondary text-xs px-3 py-1.5">
                            Cancel
                          </button>
                        </div>
                      </div>
                    ) : (
                      <p className="text-sm text-slate-800 dark:text-slate-100">{m.text}</p>
                    )}

                    <div className="text-[11px] text-slate-500 flex flex-wrap gap-3">
                      {m.context && <span>Context: {m.context}</span>}
                      {m.mentioned_at && <span>Mentioned: {new Date(m.mentioned_at).toLocaleString()}</span>}
                    </div>
                  </div>
                ))
              )}
            </div>

            <div className="lg:col-span-5 space-y-3">
              <h2 className="font-semibold text-base">Memory Operation Audit Log</h2>
              <div className="card-surface divide-y divide-slate-200 dark:divide-slate-800 max-h-[540px] overflow-y-auto">
                {data.activity_logs.length === 0 ? (
                  <div className="p-6 text-xs text-slate-500 text-center">
                    No Hindsight operations logged for {customerId} yet.
                  </div>
                ) : (
                  data.activity_logs.map((log) => (
                    <div key={log.id} className="p-3.5 space-y-1 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-semibold uppercase text-blue-500">
                          {log.operation}
                        </span>
                        <HindsightStatusBadge status={log.status} />
                      </div>
                      <p className="text-slate-700 dark:text-slate-200">{log.summary}</p>
                      {log.error_detail && (
                        <p className="text-rose-500 font-mono text-[11px]">{log.error_detail}</p>
                      )}
                      <div className="text-[11px] text-slate-400">
                        {new Date(log.created_at).toLocaleString()} · Category: {log.category}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </>
      ) : null}

      <ConfirmDialog
        open={clearDialogOpen}
        title={`Clear Hindsight Memory Bank for ${customerId}?`}
        description="This permanently clears all stored memories in Hindsight for this customer. Use this for GDPR/privacy deletion or resetting a test."
        confirmLabel="Clear All Memories"
        danger
        onConfirm={handleClearBank}
        onCancel={() => setClearDialogOpen(false)}
      />
    </div>
  );
}
