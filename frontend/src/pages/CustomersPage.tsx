import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, Search, Users } from 'lucide-react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import type { Customer } from '../types';
import { CardSkeleton, EmptyState } from '../components/StatusBadges';

export default function CustomersPage() {
  const { showToast } = useToast();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    customer_id: '',
    name: '',
    email: '',
    company: '',
    plan_tier: 'Pro',
    preferred_channel: 'Email',
    technical_env: '',
  });

  const loadCustomers = async () => {
    setLoading(true);
    try {
      const q = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : '';
      setCustomers(await api.get<Customer[]>(`/api/customers${q}`));
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to load customers', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCustomers();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/api/customers', {
        ...form,
        customer_id: form.customer_id.trim() || undefined,
      });
      showToast('Customer created and Hindsight memory bank initialized.', 'success');
      setModalOpen(false);
      setForm({
        customer_id: '',
        name: '',
        email: '',
        company: '',
        plan_tier: 'Pro',
        preferred_channel: 'Email',
        technical_env: '',
      });
      await loadCustomers();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to create customer', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Customers &amp; Memory Banks</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Each customer has an isolated Hindsight memory bank and full interaction profile.
          </p>
        </div>
        <button onClick={() => setModalOpen(true)} className="btn-primary">
          <Plus className="w-4 h-4" /> Add Customer
        </button>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          loadCustomers();
        }}
        className="card-surface p-3 flex gap-2"
      >
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by name, ID (CUST1001), email, or company..."
            className="input-field pl-9"
          />
        </div>
        <button type="submit" className="btn-secondary">
          Search
        </button>
      </form>

      {loading ? (
        <CardSkeleton rows={5} />
      ) : customers.length === 0 ? (
        <EmptyState
          icon={<Users className="w-6 h-6" />}
          title="No Customers Found"
          description="Create a customer profile to provision a dedicated Hindsight memory bank."
        />
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {customers.map((c) => (
            <Link
              key={c.customer_id}
              to={`/app/customers/${c.customer_id}`}
              className="card-surface p-5 space-y-3 hover:border-blue-500/40 transition-all"
            >
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs px-2.5 py-0.5 rounded-full bg-blue-500/10 text-blue-500 font-semibold">
                  {c.customer_id}
                </span>
                <span className="text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500">
                  {c.plan_tier}
                </span>
              </div>
              <div>
                <h3 className="font-semibold text-base">{c.name}</h3>
                <p className="text-xs text-slate-500">{c.company || c.email}</p>
              </div>
              <div className="text-xs text-slate-500 space-y-1 pt-2 border-t border-slate-200 dark:border-slate-800">
                <div>Prefers: {c.preferred_channel || 'Not specified'}</div>
                <div className="font-mono truncate">Bank: {c.hindsight_bank_id}</div>
              </div>
            </Link>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <form onSubmit={handleCreate} className="card-surface max-w-lg w-full p-6 space-y-4">
            <h3 className="text-lg font-semibold">New Customer Profile</h3>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">
                  Customer ID (Optional)
                </label>
                <input
                  value={form.customer_id}
                  onChange={(e) => setForm({ ...form, customer_id: e.target.value })}
                  placeholder="Auto (e.g. CUST1006)"
                  className="input-field font-mono text-xs"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">Plan Tier</label>
                <select
                  value={form.plan_tier}
                  onChange={(e) => setForm({ ...form, plan_tier: e.target.value })}
                  className="input-field text-xs"
                >
                  <option value="Starter">Starter</option>
                  <option value="Pro">Pro</option>
                  <option value="Growth">Growth</option>
                  <option value="Enterprise">Enterprise</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Full Name</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Email</label>
              <input
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="input-field"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">Company</label>
                <input
                  value={form.company}
                  onChange={(e) => setForm({ ...form, company: e.target.value })}
                  className="input-field"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-500 mb-1">Preferred Channel</label>
                <input
                  value={form.preferred_channel}
                  onChange={(e) => setForm({ ...form, preferred_channel: e.target.value })}
                  className="input-field"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">
                Technical Environment
              </label>
              <input
                value={form.technical_env}
                onChange={(e) => setForm({ ...form, technical_env: e.target.value })}
                className="input-field"
                placeholder="e.g., macOS Sequoia, Chrome, iOS App"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">
                Cancel
              </button>
              <button type="submit" className="btn-primary">
                Create Customer
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
