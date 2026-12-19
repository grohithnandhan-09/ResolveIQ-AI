import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  Brain,
  GitCommitHorizontal,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Moon,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Ticket,
  Users,
  X,
} from 'lucide-react';
import { getDefaultHomeRoute, useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { api } from '../services/api';
import { BrandLogo, HindsightStatusBadge } from './StatusBadges';

export default function Layout() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [hindsightState, setHindsightState] = useState<string>('not_configured');
  const [quickSearch, setQuickSearch] = useState('');

  const isStaff = user?.role === 'admin' || user?.role === 'agent';

  useEffect(() => {
    api
      .get<{ status: string }>('/api/memory/status')
      .then((res) => setHindsightState(res.status))
      .catch(() => setHindsightState('not_configured'));
  }, []);

  const navItems = [
    { to: '/app/dashboard', label: 'Dashboard', icon: LayoutDashboard, roles: ['admin', 'agent'] },
    {
      to: '/app/chat',
      label: user?.role === 'customer' ? 'Support Chat' : 'AI Support Chat',
      icon: MessageSquare,
      roles: ['admin', 'agent', 'customer'],
    },
    {
      to: '/app/tickets',
      label: user?.role === 'customer' ? 'My Tickets' : 'Smart Tickets',
      icon: Ticket,
      roles: ['admin', 'agent', 'customer'],
    },
    {
      to: '/app/memory',
      label: user?.role === 'customer' ? 'Memory & Privacy' : 'Memory Inspector',
      icon: user?.role === 'customer' ? ShieldCheck : Brain,
      roles: ['admin', 'agent', 'customer'],
    },
    {
      to: '/app/timeline',
      label: user?.role === 'customer' ? 'My History' : 'Memory Timeline',
      icon: GitCommitHorizontal,
      roles: ['admin', 'agent', 'customer'],
    },
    { to: '/app/customers', label: 'Customers', icon: Users, roles: ['admin', 'agent'] },
    { to: '/app/insights', label: 'Memory Intelligence', icon: Activity, roles: ['admin', 'agent'] },
    { to: '/app/demo', label: 'Live Demo (CUST1001)', icon: Sparkles, roles: ['admin', 'agent'] },
    { to: '/app/admin', label: 'Admin Panel', icon: Settings, roles: ['admin'] },
  ].filter((item) => user && item.roles.includes(user.role));

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const term = quickSearch.trim();
    if (!term) return;
    if (term.toUpperCase().startsWith('CUST')) {
      navigate(`/app/customers/${term.toUpperCase()}`);
    } else {
      navigate(`/app/tickets?q=${encodeURIComponent(term)}`);
    }
    setQuickSearch('');
  };

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-[#070B14] text-slate-900 dark:text-slate-100">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-64 bg-white dark:bg-[#0B1120] border-r border-slate-200 dark:border-slate-800/80 flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-200 dark:border-slate-800/80">
          <NavLink to={getDefaultHomeRoute(user)} onClick={() => setSidebarOpen(false)}>
            <BrandLogo />
          </NavLink>
          <button
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="px-4 pt-3 pb-1">
          <div className="text-[10px] font-semibold uppercase tracking-widest text-slate-400">
            {user?.role === 'customer'
              ? 'Customer Support'
              : user?.role === 'admin'
                ? 'Admin Workspace'
                : 'Support Workspace'}
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-gradient-to-r from-blue-600/15 to-violet-600/15 text-blue-600 dark:text-blue-400 border border-blue-500/20'
                      : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/60 hover:text-slate-900 dark:hover:text-slate-100'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-200 dark:border-slate-800/80 space-y-3">
          {isStaff ? (
            <div className="p-3 rounded-xl bg-slate-100/80 dark:bg-slate-900/80 border border-slate-200/80 dark:border-slate-800 space-y-1.5">
              <div className="text-[11px] uppercase tracking-wider font-semibold text-slate-500">
                Memory Engine
              </div>
              <HindsightStatusBadge status={hindsightState} />
            </div>
          ) : (
            <div className="p-3 rounded-xl bg-blue-500/5 border border-blue-500/15 space-y-1">
              <div className="text-[11px] font-semibold text-blue-600 dark:text-blue-400 flex items-center gap-1.5">
                <Brain className="w-3.5 h-3.5" /> Persistent Memory
              </div>
              <div className="text-[11px] text-slate-500">
                {hindsightState === 'connected'
                  ? 'Active — your preferences & history are remembered.'
                  : 'Currently unavailable — chats still save normally.'}
              </div>
            </div>
          )}

          {user && (
            <div className="flex items-center justify-between gap-2 pt-1">
              <div className="min-w-0">
                <div className="text-sm font-semibold truncate">{user.full_name}</div>
                <div className="text-xs text-slate-500 capitalize truncate">
                  {user.role}
                  {user.customer_id ? ` · ${user.customer_id}` : ''}
                </div>
              </div>
              <button
                onClick={handleLogout}
                title="Sign out"
                className="p-2 rounded-lg text-slate-500 hover:text-rose-500 hover:bg-rose-500/10 transition-colors"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 px-4 sm:px-6 bg-white/80 dark:bg-[#0B1120]/80 backdrop-blur-xl border-b border-slate-200 dark:border-slate-800/80 flex items-center justify-between gap-4 sticky top-0 z-30">
          <div className="flex items-center gap-3 flex-1 max-w-md">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            {isStaff ? (
              <form onSubmit={handleSearchSubmit} className="relative flex-1 hidden sm:block">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  value={quickSearch}
                  onChange={(e) => setQuickSearch(e.target.value)}
                  placeholder="Jump to CUST1001 or search tickets..."
                  className="w-full pl-9 pr-3 py-1.5 rounded-xl text-sm bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500/30"
                />
              </form>
            ) : (
              <div className="text-sm font-medium text-slate-600 dark:text-slate-300 hidden sm:block">
                Welcome back, <span className="font-semibold text-slate-900 dark:text-white">{user?.full_name}</span>
              </div>
            )}
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
