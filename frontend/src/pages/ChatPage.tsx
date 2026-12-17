import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  MessageSquarePlus,
  Send,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  UserCheck,
} from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { ChatResponse, Conversation, Customer, Message, RetrievedMemory } from '../types';
import { ConfirmDialog, EmptyState, HindsightStatusBadge } from '../components/StatusBadges';

interface SmartContext {
  unresolved_count: number;
  repeated_complaint_detected: boolean;
  repeated_categories: string[];
  failed_resolution_count: number;
  hindsight_reflection?: string | null;
  hindsight_reflection_status: string;
}

export default function ChatPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [selectedCustomerId, setSelectedCustomerId] = useState<string>(
    user?.customer_id || 'CUST1001'
  );
  const [manualCustomerId, setManualCustomerId] = useState<string>(
    user?.customer_id || 'CUST1001'
  );
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConv, setActiveConv] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [smartContext, setSmartContext] = useState<SmartContext | null>(null);
  const [latestMemories, setLatestMemories] = useState<RetrievedMemory[]>([]);
  const [latestExplanation, setLatestExplanation] = useState<string>('');
  const [hindsightStatus, setHindsightStatus] = useState<string>('not_checked');

  const [input, setInput] = useState('');
  const [useMemory, setUseMemory] = useState(true);
  const [sending, setSending] = useState(false);
  const [loadingConv, setLoadingConv] = useState(false);
  const [confirmClearOpen, setConfirmClearOpen] = useState(false);
  const [escalateOpen, setEscalateOpen] = useState(false);
  const [escalateReason, setEscalateReason] = useState('Customer requested human specialist intervention');

  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    api
      .get<Customer[]>('/api/customers')
      .then((list) => {
        setCustomers(list);
        if (user?.customer_id) {
          setSelectedCustomerId(user.customer_id);
          setManualCustomerId(user.customer_id);
        }
      })
      .catch(() => {});
  }, [user?.customer_id]);

  const loadCustomerConversations = async (cid: string) => {
    setLoadingConv(true);
    try {
      const [convs, profile] = await Promise.all([
        api.get<Conversation[]>(`/api/chat/conversations?customer_id=${encodeURIComponent(cid)}`),
        api.get<{ smart_context: SmartContext }>(`/api/customers/${encodeURIComponent(cid)}/profile`),
      ]);
      setConversations(convs);
      setSmartContext(profile.smart_context);
      if (convs.length > 0) {
        setActiveConv(convs[0]);
        setMessages(convs[0].messages || []);
        const lastAi = [...(convs[0].messages || [])].reverse().find((m) => m.sender === 'ai');
        if (lastAi) {
          setLatestMemories(lastAi.retrieved_memories || []);
          setLatestExplanation(lastAi.memory_explanation || '');
          setHindsightStatus(lastAi.hindsight_status || 'not_checked');
        }
      } else {
        setActiveConv(null);
        setMessages([]);
        setLatestMemories([]);
        setLatestExplanation('');
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to load customer chat', 'error');
    } finally {
      setLoadingConv(false);
    }
  };

  useEffect(() => {
    if (selectedCustomerId) {
      loadCustomerConversations(selectedCustomerId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedCustomerId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  const handleSelectConversation = async (conv: Conversation) => {
    setActiveConv(conv);
    setMessages(conv.messages || []);
    const lastAi = [...(conv.messages || [])].reverse().find((m) => m.sender === 'ai');
    setLatestMemories(lastAi?.retrieved_memories || []);
    setLatestExplanation(lastAi?.memory_explanation || '');
    setHindsightStatus(lastAi?.hindsight_status || 'not_checked');
  };

  const startNewConversation = () => {
    setActiveConv(null);
    setMessages([]);
    setLatestMemories([]);
    setLatestExplanation('');
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;

    setSending(true);
    setInput('');
    try {
      const res = await api.post<ChatResponse>('/api/chat/send', {
        customer_id: selectedCustomerId,
        conversation_uid: activeConv?.conversation_uid || null,
        message: text,
        use_memory: useMemory,
        memory_budget: 'mid',
      });

      setMessages((prev) => [...prev, res.customer_message, res.ai_message]);
      setLatestMemories(res.retrieved_memories || []);
      setLatestExplanation(res.ai_message.memory_explanation || '');
      setHindsightStatus(res.hindsight_recall_status);

      if (!activeConv || activeConv.conversation_uid !== res.conversation_uid) {
        const refreshed = await api.get<Conversation[]>(
          `/api/chat/conversations?customer_id=${encodeURIComponent(selectedCustomerId)}`
        );
        setConversations(refreshed);
        const matched = refreshed.find((c) => c.conversation_uid === res.conversation_uid) || null;
        setActiveConv(matched);
      }

      if (res.escalated_to_human) {
        showToast('Conversation escalated to human support specialist.', 'info');
      }
      if (res.hindsight_error) {
        showToast(`Hindsight notice: ${res.hindsight_error}`, 'info');
      }
    } catch (err) {
      setInput(text);
      showToast(err instanceof Error ? err.message : 'Failed to send message', 'error');
    } finally {
      setSending(false);
    }
  };

  const handleClearConversation = async () => {
    if (!activeConv) return;
    try {
      await api.delete(`/api/chat/conversations/${activeConv.conversation_uid}`);
      showToast('Conversation cleared.', 'success');
      setConfirmClearOpen(false);
      await loadCustomerConversations(selectedCustomerId);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to clear conversation', 'error');
    }
  };

  const handleEscalate = async () => {
    if (!activeConv) return;
    try {
      await api.post(`/api/chat/conversations/${activeConv.conversation_uid}/escalate`, {
        reason: escalateReason,
      });
      showToast('Escalated to human agent!', 'success');
      setEscalateOpen(false);
      await loadCustomerConversations(selectedCustomerId);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Escalation failed', 'error');
    }
  };

  const submitFeedback = async (
    msg: Message,
    type: 'helpful' | 'not_helpful' | 'issue_resolved' | 'issue_not_resolved'
  ) => {
    try {
      const fb = await api.post<{ retained_in_hindsight: boolean; hindsight_status: string }>(
        '/api/feedback',
        {
          customer_id: selectedCustomerId,
          conversation_id: msg.conversation_id,
          message_id: msg.id,
          feedback_type: type,
          comment: `Recorded from AI Support Chat (${type})`,
        }
      );
      showToast(
        fb.retained_in_hindsight
          ? `Feedback "${type.replace('_', ' ')}" saved & retained in Hindsight memory!`
          : `Feedback "${type.replace('_', ' ')}" saved to database (Hindsight: ${fb.hindsight_status}).`,
        'success'
      );
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to record feedback', 'error');
    }
  };

  const selectedCustomer = customers.find((c) => c.customer_id === selectedCustomerId);

  return (
    <div className="space-y-4">
      {/* Top Bar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Customer Support Chat</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Memory-powered support powered by Hindsight by Vectorize &amp; Groq.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {user?.role !== 'customer' && (
            <>
              <select
                value={selectedCustomerId}
                onChange={(e) => {
                  setSelectedCustomerId(e.target.value);
                  setManualCustomerId(e.target.value);
                }}
                className="input-field w-auto min-w-[200px]"
              >
                {customers.map((c) => (
                  <option key={c.customer_id} value={c.customer_id}>
                    {c.customer_id} — {c.name}
                  </option>
                ))}
              </select>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (manualCustomerId.trim()) {
                    setSelectedCustomerId(manualCustomerId.trim().toUpperCase());
                  }
                }}
                className="flex items-center gap-1.5"
              >
                <input
                  value={manualCustomerId}
                  onChange={(e) => setManualCustomerId(e.target.value)}
                  placeholder="Enter Customer ID"
                  className="input-field w-32 font-mono text-xs"
                />
                <button type="submit" className="btn-secondary px-3 py-2 text-xs">
                  Load
                </button>
              </form>
            </>
          )}

          <label className="flex items-center gap-2 px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-medium cursor-pointer">
            <input
              type="checkbox"
              checked={useMemory}
              onChange={(e) => setUseMemory(e.target.checked)}
              className="rounded text-blue-600"
            />
            <span>Hindsight Memory {useMemory ? 'ON' : 'OFF'}</span>
          </label>
        </div>
      </div>

      {/* Smart Customer Context Banner */}
      {smartContext && (
        <div className="card-surface p-4 flex flex-col md:flex-row md:items-center justify-between gap-3 bg-gradient-to-r from-blue-600/5 via-indigo-600/5 to-violet-600/5">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
              <span className="inline-flex items-center gap-1 text-blue-500">
                <Sparkles className="w-3.5 h-3.5" /> Smart Customer Context ({selectedCustomerId})
              </span>
              {selectedCustomer?.preferred_channel && (
                <span className="px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-500 border border-emerald-500/20">
                  Prefers: {selectedCustomer.preferred_channel}
                </span>
              )}
              {smartContext.unresolved_count > 0 && (
                <span className="px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-500 border border-amber-500/20">
                  {smartContext.unresolved_count} Unresolved Ticket(s)
                </span>
              )}
              {smartContext.repeated_complaint_detected && (
                <span className="px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-500 border border-rose-500/20">
                  Repeated Issue: {smartContext.repeated_categories.join(', ')}
                </span>
              )}
              {smartContext.failed_resolution_count > 0 && (
                <span className="px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-500 border border-rose-500/20">
                  {smartContext.failed_resolution_count} Prior Failed Remedy
                </span>
              )}
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300">
              {smartContext.hindsight_reflection
                ? smartContext.hindsight_reflection
                : `Bank ${selectedCustomer?.hindsight_bank_id || ''} ready. ${
                    selectedCustomer?.simulated_orders?.length
                      ? `Simulated Order: ${selectedCustomer.simulated_orders[0].order_id} (${selectedCustomer.simulated_orders[0].status})`
                      : 'No simulated orders attached.'
                  }`}
            </p>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button onClick={startNewConversation} className="btn-secondary text-xs px-3 py-2">
              <MessageSquarePlus className="w-3.5 h-3.5" /> New Chat
            </button>
          </div>
        </div>
      )}

      {/* Main 3-Column Chat Workspace */}
      <div className="grid lg:grid-cols-12 gap-4">
        {/* Conversation History Sidebar */}
        <div className="lg:col-span-3 card-surface p-3 space-y-2 max-h-[640px] overflow-y-auto">
          <div className="flex items-center justify-between px-2 py-1">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Conversations
            </span>
            <span className="text-xs text-slate-400">{conversations.length}</span>
          </div>
          {conversations.length === 0 ? (
            <p className="text-xs text-slate-500 px-2 py-4">
              No conversations yet for {selectedCustomerId}. Send a message to start.
            </p>
          ) : (
            conversations.map((c) => (
              <button
                key={c.conversation_uid}
                onClick={() => handleSelectConversation(c)}
                className={`w-full text-left p-2.5 rounded-xl border text-xs transition-all ${
                  activeConv?.conversation_uid === c.conversation_uid
                    ? 'bg-blue-600/10 border-blue-500/30 text-blue-500'
                    : 'border-transparent hover:bg-slate-100 dark:hover:bg-slate-800/70'
                }`}
              >
                <div className="font-medium truncate text-slate-900 dark:text-slate-100">{c.title}</div>
                <div className="flex items-center justify-between text-[11px] text-slate-500 mt-1">
                  <span className="font-mono">{c.conversation_uid}</span>
                  <span>{c.messages?.length || 0} msgs</span>
                </div>
              </button>
            ))
          )}
        </div>

        {/* Chat Stream */}
        <div className="lg:col-span-6 card-surface flex flex-col h-[640px]">
          <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="text-sm font-semibold truncate">
                {selectedCustomer ? `${selectedCustomer.name} (${selectedCustomer.customer_id})` : selectedCustomerId}
              </div>
              <div className="text-xs text-slate-500 font-mono truncate">
                {activeConv ? activeConv.conversation_uid : 'New Session'}
                {activeConv?.escalated_to_human ? ' · Escalated to Human' : ''}
              </div>
            </div>

            <div className="flex items-center gap-2">
              {activeConv && !activeConv.escalated_to_human && (
                <button
                  onClick={() => setEscalateOpen(true)}
                  className="btn-secondary text-xs px-2.5 py-1.5"
                  title="Escalate to human specialist"
                >
                  <UserCheck className="w-3.5 h-3.5" /> Handoff
                </button>
              )}
              {activeConv && (
                <button
                  onClick={() => setConfirmClearOpen(true)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-500 hover:bg-rose-500/10"
                  title="Clear conversation"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {loadingConv ? (
              <p className="text-sm text-slate-500 text-center py-8">Loading conversation...</p>
            ) : messages.length === 0 ? (
              <EmptyState
                icon={<Brain className="w-6 h-6" />}
                title="Start a Memory-Powered Conversation"
                description={`Send a message as ${selectedCustomerId}. ResolveIQ will recall relevant Hindsight memories before responding and retain new facts automatically.`}
              />
            ) : (
              messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex flex-col ${
                    m.sender === 'customer'
                      ? 'items-end'
                      : m.sender === 'system'
                        ? 'items-center'
                        : 'items-start'
                  }`}
                >
                  {m.sender === 'system' ? (
                    <div className="px-3 py-1.5 rounded-full text-xs bg-amber-500/10 text-amber-500 border border-amber-500/20 flex items-center gap-1.5">
                      <ShieldAlert className="w-3.5 h-3.5" /> {m.content}
                    </div>
                  ) : (
                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                        m.sender === 'customer'
                          ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white'
                          : 'bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-900 dark:text-slate-100'
                      }`}
                    >
                      <div className="whitespace-pre-wrap">{m.content}</div>
                      <div
                        className={`mt-2 flex flex-wrap items-center gap-2 text-[11px] ${
                          m.sender === 'customer' ? 'text-blue-100' : 'text-slate-500'
                        }`}
                      >
                        <span>{new Date(m.created_at).toLocaleTimeString()}</span>
                        {m.sender === 'ai' && m.model_used && <span>· {m.model_used}</span>}
                        {m.sender === 'ai' && m.response_time_ms > 0 && (
                          <span>· {m.response_time_ms}ms</span>
                        )}
                      </div>

                      {m.sender === 'ai' && (
                        <div className="mt-2.5 pt-2 border-t border-slate-200/80 dark:border-slate-800 flex flex-wrap items-center gap-1.5">
                          <button
                            onClick={() => submitFeedback(m, 'helpful')}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] bg-white dark:bg-slate-800 hover:bg-emerald-500/10 hover:text-emerald-500 border border-slate-200 dark:border-slate-700"
                          >
                            <ThumbsUp className="w-3 h-3" /> Helpful
                          </button>
                          <button
                            onClick={() => submitFeedback(m, 'not_helpful')}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] bg-white dark:bg-slate-800 hover:bg-rose-500/10 hover:text-rose-500 border border-slate-200 dark:border-slate-700"
                          >
                            <ThumbsDown className="w-3 h-3" /> Not Helpful
                          </button>
                          <button
                            onClick={() => submitFeedback(m, 'issue_resolved')}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] bg-white dark:bg-slate-800 hover:bg-emerald-500/10 hover:text-emerald-500 border border-slate-200 dark:border-slate-700"
                          >
                            <CheckCircle2 className="w-3 h-3" /> Resolved
                          </button>
                          <button
                            onClick={() => submitFeedback(m, 'issue_not_resolved')}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] bg-white dark:bg-slate-800 hover:bg-amber-500/10 hover:text-amber-500 border border-slate-200 dark:border-slate-700"
                          >
                            <AlertTriangle className="w-3 h-3" /> Not Resolved
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))
            )}

            {sending && (
              <div className="flex items-start">
                <div className="px-4 py-3 rounded-2xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs text-slate-500 flex items-center gap-2">
                  <span className="flex gap-1">
                    <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce" />
                    <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce [animation-delay:0.15s]" />
                    <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce [animation-delay:0.3s]" />
                  </span>
                  Recalling Hindsight memories &amp; generating Groq response...
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          {/* Input */}
          <form
            onSubmit={handleSend}
            className="p-3 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={`Message as ${selectedCustomerId}...`}
              className="input-field flex-1"
              disabled={sending}
            />
            <button type="submit" disabled={sending || !input.trim()} className="btn-primary px-4">
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>

        {/* Memory Transparency Panel */}
        <div className="lg:col-span-3 card-surface p-4 flex flex-col h-[640px] overflow-y-auto space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-sm flex items-center gap-1.5">
              <Brain className="w-4 h-4 text-violet-500" /> Memory Transparency
            </h2>
            <HindsightStatusBadge status={hindsightStatus} />
          </div>

          <div className="p-3 rounded-xl bg-slate-100/80 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800 text-xs text-slate-600 dark:text-slate-300">
            {latestExplanation ||
              'Send a message to inspect which Hindsight memories were retrieved and why they influenced the reply.'}
          </div>

          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Retrieved Hindsight Memories ({latestMemories.length})
            </div>
            {latestMemories.length === 0 ? (
              <p className="text-xs text-slate-500">
                No memories retrieved for the latest turn yet.
              </p>
            ) : (
              latestMemories.map((mem, i) => (
                <div
                  key={mem.id || i}
                  className="p-3 rounded-xl bg-white dark:bg-[#090E1A] border border-slate-200 dark:border-slate-800 space-y-1.5 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="px-2 py-0.5 rounded bg-violet-500/10 text-violet-400 font-mono text-[10px] uppercase">
                      {mem.type || 'memory'}
                    </span>
                    {mem.scores && (
                      <span className="text-[10px] font-mono text-slate-400">
                        {Object.entries(mem.scores)
                          .slice(0, 2)
                          .map(([k, v]) => `${k}: ${typeof v === 'number' ? v.toFixed(2) : v}`)
                          .join(' · ')}
                      </span>
                    )}
                  </div>
                  <p className="text-slate-700 dark:text-slate-200 leading-relaxed">{mem.text}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={confirmClearOpen}
        title="Clear Conversation?"
        description="This removes this chat thread from the workspace database. Persistent Hindsight memories remain intact unless cleared from the Memory Inspector."
        confirmLabel="Clear Thread"
        danger
        onConfirm={handleClearConversation}
        onCancel={() => setConfirmClearOpen(false)}
      />

      {escalateOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <div className="card-surface max-w-md w-full p-6 space-y-4">
            <h3 className="text-lg font-semibold">Escalate to Human Specialist</h3>
            <textarea
              rows={3}
              value={escalateReason}
              onChange={(e) => setEscalateReason(e.target.value)}
              className="input-field"
              placeholder="Describe why human handoff is needed..."
            />
            <div className="flex justify-end gap-2">
              <button onClick={() => setEscalateOpen(false)} className="btn-secondary">
                Cancel
              </button>
              <button onClick={handleEscalate} className="btn-primary">
                Confirm Escalation
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
