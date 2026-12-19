import React, { createContext, useContext, useEffect, useState } from 'react';
import { AI_TIMEOUT_MS, api, getToken, onUnauthorized, setToken } from '../services/api';
import type { User } from '../types';

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<User>;
  register: (fullName: string, email: string, password: string) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function getDefaultHomeRoute(user: User | null): string {
  if (!user) return '/';
  return user.role === 'customer' ? '/app/chat' : '/app/dashboard';
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    onUnauthorized(() => {
      setUser(null);
    });
    return () => onUnauthorized(null);
  }, []);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get<User>('/api/auth/me')
      .then((u) => setUser(u))
      .catch(() => {
        setToken(null);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const res = await api.post<{ access_token: string; user: User }>(
      '/api/auth/login',
      { email, password },
      { timeoutMs: AI_TIMEOUT_MS }
    );
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  };

  const register = async (full_name: string, email: string, password: string) => {
    const res = await api.post<{ access_token: string; user: User }>(
      '/api/auth/register',
      { full_name, email, password },
      { timeoutMs: AI_TIMEOUT_MS }
    );
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  };

  const logout = () => {
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
