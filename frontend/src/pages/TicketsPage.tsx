import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Plus, Search, Sparkles, Ticket as TicketIcon } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { Customer, Ticket } from '../types';
import {
  CardSkeleton,
  EmptyState,
  PriorityBadge,
  TicketStatusBadge,
} from '../components/StatusBadges';

export default function TicketsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [searchParams] = useSearchParams();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState(searchParams.get('q') || '');
  const [statusFilter, setStatusFilter] = useState('All');
  const [priorityFilter, setPriorityFilter] = useState('All');

  const [selectedTicket, setSelectedTicket] = useState<Ticket | null>(null);
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [newStatus, setNewStatus] = useState<Ticket['status']>('Open');
  const [assignedAgent, setAssignedAgent] = useState('');
  const [aiAssistText, setAiAssistText] = useState('');
  const [assisting, setAssisting] = useState(false);

  // Create Ticket modal
  const [createOpen, setCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState({
    customer_id: user?.customer_id || 'CUST1001',
    issue_category: 'Order & Delivery',
    priority: 'High' as Ticket['priority'],
    subject: '',
    description: '',
    assigned_agent: 'Marcus Vance',
  });

  const loadTickets = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (statusFilter !== 'All') params.set('status', statusFilter);
      if (priorityFilter !== 'All') params.set('priority', priorityFilter);
      if (search.trim()) params.set('search', search.trim());
      const [tList, cList] = await Promise.all([
        api.get<Ticket[]>(`/api/tickets?${params.toString()}`),
        api.get<Customer[]>('/api/customers'),
      ]);
      setTickets(tList);
      setCustomers(cList);
      if (selectedTicket) {
        const updated = tList.find((t) => t.ticket_id === selectedTicket.ticket_id);
        if (updated) setSelectedTicket(updated);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to load tickets', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTickets();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, priorityFilter]);

  const handleSelectTicket = (t: Ticket) => {
    setSelectedTicket(t);
    setResolutionNotes(t.resolution_notes || '');
    setNewStatus(t.status);
    setAssignedAgent(t.assigned_agent || 'Unassigned');
    setAiAssistText('');
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post<Ticket>('/api/tickets', createForm);
      showToast('Ticket created and retained in Hindsight memory.', 'success');
      setCreateOpen(false);
      setCreateForm({
        customer_id: user?.customer_id || 'CUST1001',
        issue_category: 'Order & Delivery',
        priority: 'Medium',
        subject: '',
        description: '',
        assigned_agent: 'Marcus Vance',
      });
      await loadTickets();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to create ticket', 'error');
    }
  };

  const handleUpdateTicket = async () => {
    if (!selectedTicket) return;
    try {
      const updated = await api.patch<Ticket>(`/api/tickets/${selectedTicket.ticket_id}`, {
        status: newStatus,
        resolution_notes: resolutionNotes,
        assigned_agent: assignedAgent,
      });
      setSelectedTicket(updated);
      showToast(`Ticket ${updated.ticket_id} updated.`, 'success');
      await loadTickets();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to update ticket', 'error');
    }
  };

  const handleAiAssist = async () => {
    if (!selectedTicket) return;
    setAssisting(true);
    try {
      const res = await api.post<{
        success: boolean;
        recommendation: string;
        llm_error?: string;
      }>(`/api/tickets/${selectedTicket.ticket_id}/ai-assist`);
      if (!res.success && res.llm_error) {
        showToast(res.llm_error, 'error');
      } else {
        setAiAssistText(res.recommendation);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'AI assist failed', 'error');
    } finally {
      setAssisting(false);
    }
  };

  const canManage = user?.role === 'admin' || user?.role === 'agent';

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Smart Ticket Management</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Track support tickets linked to customer history and Hindsight AI resolution insights.
          </p>
        </div>
        <button onClick={() => setCreateOpen(true)} className="btn-primary">
          <Plus className="w-4 h-4" /> Create Ticket
        </button>
      </div>

      {/* Filters */}
      <div className="card-surface p-4 flex flex-col md:flex-row gap-3">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadTickets();
          }}
          className="flex-1 flex gap-2"
        >
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by ticket ID, customer, subject, category..."
              className="input-field pl-9"
            />
          </div>
          <button type="submit" className="btn-secondary">
            Search
          </button>
        </form>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="input-field md:w-48"
        >
          <option value="All">All Statuses</option>
          <option value="Open">Open</option>
          <option value="In Progress">In Progress</option>
          <option value="Waiting for Customer">Waiting for Customer</option>
          <option value="Resolved">Resolved</option>
        </select>

        <select
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="input-field md:w-40"
        >
          <option value="All">All Priorities</option>
          <option value="Low">Low</option>
          <option value="Medium">Medium</option>
          <option value="High">High</option>
          <option value="Urgent">Urgent</option>
        </select>
      </div>

      {loading ? (
        <CardSkeleton rows={5} />
      ) : tickets.length === 0 ? (
        <EmptyState
          icon={<TicketIcon className="w-6 h-6" />}
          title="No Matching Tickets"
          description="Adjust your filters or create a new support ticket."
        />
      ) : (
        <div className="grid lg:grid-cols-12 gap-6">
          {/* Table */}
          <div className="lg:col-span-7 card-surface overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-100/80 dark:bg-slate-900/80 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Ticket</th>
                    <th className="px-4 py-3">Customer</th>
                    <th className="px-4 py-3">Priority</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {tickets.map((t) => (
                    <tr
                      key={t.ticket_id}
                      onClick={() => handleSelectTicket(t)}
                      className={`cursor-pointer transition-colors ${
                        selectedTicket?.ticket_id === t.ticket_id
                          ? 'bg-blue-500/10'
                          : 'hover:bg-slate-50 dark:hover:bg-slate-900/50'
                      }`}
                    >
                      <td className="px-4 py-3">
                        <div className="font-mono text-xs text-blue-500 font-semibold">{t.ticket_id}</div>
                        <div className="font-medium line-clamp-1">{t.subject}</div>
                        <div className="text-xs text-slate-500">{t.issue_category}</div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium">{t.customer_name}</div>
                        <div className="text-xs font-mono text-slate-500">{t.customer_id}</div>
                      </td>
                      <td className="px-4 py-3">
                        <PriorityBadge priority={t.priority} />
                      </td>
                      <td className="px-4 py-3">
                        <TicketStatusBadge status={t.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Detail Panel */}
          <div className="lg:col-span-5">
            {selectedTicket ? (
              <div className="card-surface p-5 space-y-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-mono text-xs text-blue-500 font-semibold">
                      {selectedTicket.ticket_id}
                    </div>
                    <h2 className="font-semibold text-base mt-0.5">{selectedTicket.subject}</h2>
                    <div className="text-xs text-slate-500 mt-1">
                      Customer:{' '}
                      {canManage ? (
                        <Link
                          to={`/app/customers/${selectedTicket.customer_id}`}
                          className="text-blue-500 hover:underline font-medium"
                        >
                          {selectedTicket.customer_name} ({selectedTicket.customer_id})
                        </Link>
                      ) : (
                        <span className="font-medium text-slate-700 dark:text-slate-300">
                          {selectedTicket.customer_name} ({selectedTicket.customer_id})
                        </span>
                      )}
                    </div>
                  </div>
                  <TicketStatusBadge status={selectedTicket.status} />
                </div>

                <p className="text-sm text-slate-600 dark:text-slate-300 bg-slate-100/80 dark:bg-slate-900/70 p-3 rounded-xl">
                  {selectedTicket.description}
                </p>

                <div className="text-xs text-slate-500 flex flex-wrap gap-4">
                  <span>Created: {new Date(selectedTicket.created_at).toLocaleDateString()}</span>
                  <span>Updated: {new Date(selectedTicket.updated_at).toLocaleDateString()}</span>
                  {!canManage && <span>Assigned: {selectedTicket.assigned_agent}</span>}
                </div>

                {!canManage && selectedTicket.resolution_notes && (
                  <div className="p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-xs">
                    <div className="font-semibold text-emerald-500 mb-1">Support Team Update</div>
                    <p className="text-slate-700 dark:text-slate-200 whitespace-pre-wrap">
                      {selectedTicket.resolution_notes}
                    </p>
                  </div>
                )}

                {canManage && (
                  <>
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="block text-xs font-medium text-slate-500 mb-1">Status</label>
                        <select
                          value={newStatus}
                          onChange={(e) => setNewStatus(e.target.value as Ticket['status'])}
                          className="input-field text-xs"
                        >
                          <option value="Open">Open</option>
                          <option value="In Progress">In Progress</option>
                          <option value="Waiting for Customer">Waiting for Customer</option>
                          <option value="Resolved">Resolved</option>
                        </select>
                      </div>
                      <div>
                        <label className="block text-xs font-medium text-slate-500 mb-1">Assigned Agent</label>
                        <input
                          value={assignedAgent}
                          onChange={(e) => setAssignedAgent(e.target.value)}
                          className="input-field text-xs"
                        />
                      </div>
                    </div>

                    <div>
                      <label className="block text-xs font-medium text-slate-500 mb-1">Resolution Notes</label>
                      <textarea
                        rows={3}
                        value={resolutionNotes}
                        onChange={(e) => setResolutionNotes(e.target.value)}
                        className="input-field text-xs"
                        placeholder="Document troubleshooting steps or resolution..."
                      />
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <button onClick={handleUpdateTicket} className="btn-primary text-xs">
                        Save Ticket Update
                      </button>
                      <button
                        onClick={handleAiAssist}
                        disabled={assisting}
                        className="btn-secondary text-xs"
                      >
                        <Sparkles className="w-3.5 h-3.5 text-violet-500" />
                        {assisting ? 'Recalling History...' : 'AI Assist with Hindsight'}
                      </button>
                    </div>

                    {aiAssistText && (
                      <div className="p-3.5 rounded-xl bg-violet-500/10 border border-violet-500/20 text-xs whitespace-pre-wrap leading-relaxed">
                        <div className="font-semibold text-violet-400 mb-1">
                          AI Resolution Recommendation (Hindsight Context Applied)
                        </div>
                        {aiAssistText}
                      </div>
                    )}
                  </>
                )}
              </div>
            ) : (
              <EmptyState
                icon={<TicketIcon className="w-6 h-6" />}
                title="Select a Ticket"
                description="Click any ticket row to view full details, link to customer history, or run AI Assist."
              />
            )}
          </div>
        </div>
      )}

      {/* Create Ticket Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <form onSubmit={handleCreate} className="card-surface max-w-lg w-full p-6 space-y-4">
            <h3 className="text-lg font-semibold">Create Support Ticket</h3>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">Customer</label>
                <select
                  value={createForm.customer_id}
                  onChange={(e) => setCreateForm({ ...createForm, customer_id: e.target.value })}
                  disabled={user?.role === 'customer'}
                  className="input-field text-xs"
                >
                  {customers.map((c) => (
                    <option key={c.customer_id} value={c.customer_id}>
                      {c.customer_id} — {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">Priority</label>
                <select
                  value={createForm.priority}
                  onChange={(e) =>
                    setCreateForm({ ...createForm, priority: e.target.value as Ticket['priority'] })
                  }
                  className="input-field text-xs"
                >
                  <option value="Low">Low</option>
                  <option value="Medium">Medium</option>
                  <option value="High">High</option>
                  <option value="Urgent">Urgent</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Issue Category</label>
              <input
                required
                value={createForm.issue_category}
                onChange={(e) => setCreateForm({ ...createForm, issue_category: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Subject</label>
              <input
                required
                value={createForm.subject}
                onChange={(e) => setCreateForm({ ...createForm, subject: e.target.value })}
                className="input-field"
                placeholder="Brief summary of the issue"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Description</label>
              <textarea
                required
                rows={3}
                value={createForm.description}
                onChange={(e) => setCreateForm({ ...createForm, description: e.target.value })}
                className="input-field"
                placeholder="Detailed description..."
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary">
                Cancel
              </button>
              <button type="submit" className="btn-primary">
                Create Ticket
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
