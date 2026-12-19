import React, { useEffect, useState } from 'react';
import { Activity, KeyRound, Plus, Save, Shield, Users } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import type { User, UserRole } from '../types';
import { CardSkeleton, HindsightStatusBadge } from '../components/StatusBadges';

interface AdminConfig {
  groq_configured: boolean;
  groq_api_key_masked: string;
  groq_model: string;
  temperature: number;
  memory_budget: 'low' | 'mid' | 'high';
  auto_retain_enabled: boolean;
  system_persona: string;
  hindsight_configured: boolean;
  hindsight_base_url: string;
  hindsight_api_key_masked: string;
  system_counts: {
    users: number;
    customers: number;
    tickets: number;
    conversations: number;
  };
}

export default function AdminPage() {
  const { user: currentUser } = useAuth();
  const { showToast } = useToast();
  const [config, setConfig] = useState<AdminConfig | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [testing, setTesting] = useState(false);
  const [createUserOpen, setCreateUserOpen] = useState(false);
  const [newUserForm, setNewUserForm] = useState({
    full_name: '',
    email: '',
    password: '',
    role: 'agent' as UserRole,
  });
  const [testResult, setTestResult] = useState<{
    hindsight: { status: string; success: boolean; error?: string };
    groq: { status: string; success: boolean; model?: string; latency_ms?: number; error?: string };
  } | null>(null);

  const [groqKeyInput, setGroqKeyInput] = useState('');
  const [hindsightKeyInput, setHindsightKeyInput] = useState('');

  const loadData = async () => {
    setLoading(true);
    try {
      const [cfg, usr] = await Promise.all([
        api.get<AdminConfig>('/api/admin/config'),
        api.get<User[]>('/api/admin/users'),
      ]);
      setConfig(cfg);
      setUsers(usr);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to load admin panel', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    try {
      await api.patch('/api/admin/config', {
        groq_model: config.groq_model,
        temperature: config.temperature,
        memory_budget: config.memory_budget,
        auto_retain_enabled: config.auto_retain_enabled,
        system_persona: config.system_persona,
        hindsight_base_url: config.hindsight_base_url,
        ...(groqKeyInput.trim() ? { groq_api_key: groqKeyInput.trim() } : {}),
        ...(hindsightKeyInput.trim() ? { hindsight_api_key: hindsightKeyInput.trim() } : {}),
      });
      setGroqKeyInput('');
      setHindsightKeyInput('');
      showToast('System & AI configuration updated.', 'success');
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to update settings', 'error');
    }
  };

  const handleTestConnections = async () => {
    setTesting(true);
    try {
      const res = await api.post<typeof testResult>('/api/admin/test-connections');
      setTestResult(res);
      showToast('Connectivity diagnostics finished.', 'info');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Diagnostics failed', 'error');
    } finally {
      setTesting(false);
    }
  };

  const handleRoleChange = async (userId: number, role: UserRole) => {
    try {
      await api.patch(`/api/admin/users/${userId}`, { role });
      showToast('User role updated.', 'success');
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Role update failed', 'error');
    }
  };

  const handleToggleActive = async (userItem: User) => {
    try {
      await api.patch(`/api/admin/users/${userItem.id}`, { is_active: !userItem.is_active });
      showToast('User status updated.', 'success');
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Update failed', 'error');
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post('/api/admin/users', newUserForm);
      showToast(`Created ${newUserForm.role} account for ${newUserForm.email}.`, 'success');
      setCreateUserOpen(false);
      setNewUserForm({ full_name: '', email: '', password: '', role: 'agent' });
      await loadData();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to create user', 'error');
    }
  };

  if (loading || !config) return <CardSkeleton rows={6} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Admin Control Panel</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Manage users, RBAC permissions, Groq AI parameters, and Hindsight connectivity.
          </p>
        </div>
        <button onClick={handleTestConnections} disabled={testing} className="btn-primary">
          <Activity className="w-4 h-4" />
          {testing ? 'Testing APIs...' : 'Test Hindsight & Groq Live'}
        </button>
      </div>

      {/* Counts */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {Object.entries(config.system_counts).map(([k, v]) => (
          <div key={k} className="card-surface p-4">
            <div className="text-xs uppercase text-slate-500">{k}</div>
            <div className="text-2xl font-bold mt-1">{v}</div>
          </div>
        ))}
      </div>

      {/* Diagnostics Result */}
      {testResult && (
        <div className="grid sm:grid-cols-2 gap-4">
          <div className="card-surface p-4 space-y-1.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-sm">Hindsight Memory Engine</span>
              <HindsightStatusBadge status={testResult.hindsight.status} />
            </div>
            {testResult.hindsight.error && (
              <p className="text-rose-500">{testResult.hindsight.error}</p>
            )}
          </div>
          <div className="card-surface p-4 space-y-1.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-sm">Groq LLM Inference</span>
              <span className={testResult.groq.success ? 'text-emerald-500 font-semibold' : 'text-rose-500 font-semibold'}>
                {testResult.groq.status} {testResult.groq.latency_ms ? `(${testResult.groq.latency_ms}ms)` : ''}
              </span>
            </div>
            {testResult.groq.error && <p className="text-rose-500">{testResult.groq.error}</p>}
          </div>
        </div>
      )}

      {/* AI & Hindsight Config Form */}
      <form onSubmit={handleSaveConfig} className="card-surface p-6 space-y-5">
        <div className="flex items-center gap-2 font-semibold text-base">
          <KeyRound className="w-4 h-4 text-blue-500" /> AI &amp; Hindsight Configuration
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Groq Model</label>
            <select
              value={config.groq_model}
              onChange={(e) => setConfig({ ...config, groq_model: e.target.value })}
              className="input-field"
            >
              <option value="openai/gpt-oss-120b">openai/gpt-oss-120b (Recommended)</option>
              <option value="openai/gpt-oss-20b">openai/gpt-oss-20b (Ultra-fast)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">
              Temperature ({config.temperature})
            </label>
            <input
              type="range"
              min="0"
              max="1"
              step="0.1"
              value={config.temperature}
              onChange={(e) => setConfig({ ...config, temperature: parseFloat(e.target.value) })}
              className="w-full mt-2"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Hindsight Recall Budget</label>
            <select
              value={config.memory_budget}
              onChange={(e) =>
                setConfig({ ...config, memory_budget: e.target.value as 'low' | 'mid' | 'high' })
              }
              className="input-field"
            >
              <option value="low">low (fastest)</option>
              <option value="mid">mid (balanced)</option>
              <option value="high">high (deepest TEMPR graph)</option>
            </select>
          </div>
        </div>

        <div className="grid sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">
              Hindsight Base URL
            </label>
            <input
              value={config.hindsight_base_url}
              onChange={(e) => setConfig({ ...config, hindsight_base_url: e.target.value })}
              className="input-field font-mono text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">
              Override Hindsight API Key {config.hindsight_api_key_masked && `(${config.hindsight_api_key_masked})`}
            </label>
            <input
              type="password"
              value={hindsightKeyInput}
              onChange={(e) => setHindsightKeyInput(e.target.value)}
              placeholder="Runtime override (optional)"
              className="input-field text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">
              Override Groq API Key {config.groq_api_key_masked && `(${config.groq_api_key_masked})`}
            </label>
            <input
              type="password"
              value={groqKeyInput}
              onChange={(e) => setGroqKeyInput(e.target.value)}
              placeholder="Runtime override (optional)"
              className="input-field text-xs"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-500 mb-1">Support Persona Prompt</label>
          <textarea
            rows={2}
            value={config.system_persona}
            onChange={(e) => setConfig({ ...config, system_persona: e.target.value })}
            className="input-field text-sm"
          />
        </div>

        <button type="submit" className="btn-primary">
          <Save className="w-4 h-4" /> Save Settings
        </button>
      </form>

      {/* User & RBAC Management */}
      <div className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 font-semibold text-base">
            <Users className="w-4 h-4 text-violet-500" /> User &amp; Role Management
          </div>
          <button onClick={() => setCreateUserOpen(true)} className="btn-primary text-xs px-3 py-2">
            <Plus className="w-3.5 h-3.5" /> Create User
          </button>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-100 dark:bg-slate-900 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">User</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {users.map((u) => {
                const isSelf = currentUser?.id === u.id;
                return (
                  <tr key={u.id}>
                    <td className="px-4 py-3">
                      <div className="font-medium">
                        {u.full_name} {isSelf && <span className="text-[11px] text-blue-500">(You)</span>}
                      </div>
                      <div className="text-xs text-slate-500 font-mono">{u.email}</div>
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={u.role}
                        disabled={isSelf}
                        onChange={(e) => handleRoleChange(u.id, e.target.value as UserRole)}
                        className="input-field text-xs w-32 py-1.5 disabled:opacity-60"
                      >
                        <option value="admin">admin</option>
                        <option value="agent">agent</option>
                        <option value="customer">customer</option>
                      </select>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                          u.is_active
                            ? 'bg-emerald-500/10 text-emerald-500'
                            : 'bg-rose-500/10 text-rose-500'
                        }`}
                      >
                        {u.is_active ? 'Active' : 'Disabled'}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <button
                        disabled={isSelf}
                        onClick={() => handleToggleActive(u)}
                        className="btn-secondary text-xs px-3 py-1.5"
                      >
                        <Shield className="w-3.5 h-3.5" />
                        {u.is_active ? 'Disable' : 'Enable'}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {createUserOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
          <form onSubmit={handleCreateUser} className="card-surface max-w-md w-full p-6 space-y-4">
            <h3 className="text-lg font-semibold">Provision User Account</h3>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Full Name</label>
              <input
                required
                minLength={2}
                value={newUserForm.full_name}
                onChange={(e) => setNewUserForm({ ...newUserForm, full_name: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Email</label>
              <input
                type="email"
                required
                value={newUserForm.email}
                onChange={(e) => setNewUserForm({ ...newUserForm, email: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Temporary Password (min 8 chars)</label>
              <input
                type="password"
                required
                minLength={8}
                value={newUserForm.password}
                onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })}
                className="input-field"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1">Role</label>
              <select
                value={newUserForm.role}
                onChange={(e) =>
                  setNewUserForm({ ...newUserForm, role: e.target.value as UserRole })
                }
                className="input-field"
              >
                <option value="agent">Support Agent</option>
                <option value="admin">Administrator</option>
                <option value="customer">Customer</option>
              </select>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setCreateUserOpen(false)}
                className="btn-secondary"
              >
                Cancel
              </button>
              <button type="submit" className="btn-primary">
                Create Account
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
