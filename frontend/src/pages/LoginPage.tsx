import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, Lock, Mail, ShieldCheck } from 'lucide-react';
import { getDefaultHomeRoute, useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { BrandLogo } from '../components/StatusBadges';

export default function LoginPage() {
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user = await login(email.trim(), password);
      showToast('Signed in to ResolveIQ AI', 'success');
      const state = location.state as { from?: string } | null;
      const fromPath = state?.from;
      const customerAllowed = ['/app/chat', '/app/tickets', '/app/memory', '/app/timeline'];
      if (
        fromPath &&
        fromPath.startsWith('/app/') &&
        (user.role !== 'customer' || customerAllowed.some((p) => fromPath.startsWith(p)))
      ) {
        navigate(fromPath, { replace: true });
      } else {
        navigate(getDefaultHomeRoute(user), { replace: true });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid email or password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-[#070B14] px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <div className="flex justify-center">
          <Link to="/">
            <BrandLogo />
          </Link>
        </div>

        <div className="glass-panel p-6 sm:p-8 space-y-6">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Sign in to ResolveIQ AI</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              Access your personal support history, tickets, and persistent memory controls.
            </p>
          </div>

          {error && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-sm text-rose-500">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1.5">Email Address</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input-field pl-10"
                  placeholder="you@example.com"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-500 mb-1.5">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input-field pl-10"
                  placeholder="Enter your password"
                />
              </div>
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full">
              {submitting ? 'Signing in...' : 'Sign In'} <ArrowRight className="w-4 h-4" />
            </button>
          </form>

          <div className="p-3 rounded-xl bg-blue-500/5 border border-blue-500/15 flex items-start gap-2.5 text-xs text-slate-600 dark:text-slate-300">
            <ShieldCheck className="w-4 h-4 text-blue-500 shrink-0 mt-0.5" />
            <span>
              Your conversations and memory bank are strictly isolated per account and protected by
              role-based access control.
            </span>
          </div>

          <div className="text-center space-y-2 text-sm text-slate-500">
            <p>
              New customer?{' '}
              <Link to="/register" className="text-blue-500 hover:underline font-medium">
                Create an account
              </Link>
            </p>
            <p>
              <Link to="/" className="text-xs text-slate-400 hover:text-slate-600 dark:hover:text-slate-200">
                ← Back to Support Chat
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
