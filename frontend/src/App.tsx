import React from 'react';
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { AuthProvider, getDefaultHomeRoute, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import type { UserRole } from './types';
import Layout from './components/Layout';
import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import RegisterPage from './pages/RegisterPage';
import DashboardPage from './pages/DashboardPage';
import ChatPage from './pages/ChatPage';
import DemoPage from './pages/DemoPage';
import MemoryInspectorPage from './pages/MemoryInspectorPage';
import TimelinePage from './pages/TimelinePage';
import TicketsPage from './pages/TicketsPage';
import CustomersPage from './pages/CustomersPage';
import CustomerDetailPage from './pages/CustomerDetailPage';
import InsightsPage from './pages/InsightsPage';
import AdminPage from './pages/AdminPage';

function AccessDenied({ allowedRoles }: { allowedRoles: UserRole[] }) {
  const { user } = useAuth();
  const home = getDefaultHomeRoute(user);
  return (
    <div className="min-h-[60vh] flex items-center justify-center px-4">
      <div className="card-surface max-w-md w-full p-8 text-center space-y-4">
        <div className="w-12 h-12 mx-auto rounded-2xl bg-rose-500/10 text-rose-500 flex items-center justify-center">
          <ShieldAlert className="w-6 h-6" />
        </div>
        <div className="text-xs font-mono font-semibold uppercase tracking-wider text-rose-500">
          403 · Access Denied
        </div>
        <h1 className="text-xl font-bold">You don&apos;t have permission to view this page</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          This area requires {allowedRoles.join(' or ')} privileges. Your account role is{' '}
          <strong className="capitalize">{user?.role || 'guest'}</strong>.
        </p>
        <div className="pt-2 flex justify-center gap-3">
          <Link to={home} className="btn-primary text-sm">
            {user?.role === 'customer' ? 'Go to Support Chat' : 'Back to Dashboard'}
          </Link>
        </div>
      </div>
    </div>
  );
}

function ProtectedRoute({
  children,
  allowedRoles,
}: {
  children: React.ReactNode;
  allowedRoles?: UserRole[];
}) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-[#070B14] text-sm text-slate-500">
        Loading ResolveIQ AI...
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />;
  }
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <AccessDenied allowedRoles={allowedRoles} />;
  }
  return <>{children}</>;
}

function RoleHomeRedirect() {
  const { user } = useAuth();
  return <Navigate to={getDefaultHomeRoute(user)} replace />;
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/register" element={<RegisterPage />} />

              <Route
                path="/app"
                element={
                  <ProtectedRoute>
                    <Layout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<RoleHomeRedirect />} />
                <Route
                  path="dashboard"
                  element={
                    <ProtectedRoute allowedRoles={['admin', 'agent']}>
                      <DashboardPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="chat"
                  element={
                    <ProtectedRoute allowedRoles={['admin', 'agent', 'customer']}>
                      <ChatPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="demo"
                  element={
                    <ProtectedRoute allowedRoles={['admin', 'agent']}>
                      <DemoPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="memory"
                  element={
                    <ProtectedRoute allowedRoles={['admin', 'agent', 'customer']}>
                      <MemoryInspectorPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="timeline"
                  element={
                    <ProtectedRoute allowedRoles={['admin', 'agent', 'customer']}>
                      <TimelinePage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="tickets"
                  element={
                    <ProtectedRoute allowedRoles={['admin', 'agent', 'customer']}>
                      <TicketsPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="customers"
                  element={
                    <ProtectedRoute allowedRoles={['admin', 'agent']}>
                      <CustomersPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="customers/:customerId"
                  element={
                    <ProtectedRoute allowedRoles={['admin', 'agent']}>
                      <CustomerDetailPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="insights"
                  element={
                    <ProtectedRoute allowedRoles={['admin', 'agent']}>
                      <InsightsPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="admin"
                  element={
                    <ProtectedRoute allowedRoles={['admin']}>
                      <AdminPage />
                    </ProtectedRoute>
                  }
                />
              </Route>

              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </BrowserRouter>
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
