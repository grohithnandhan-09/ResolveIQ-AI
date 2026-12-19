import React, { useEffect, useRef, useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import {
  Bot,
  Brain,
  Clock,
  Lock,
  Moon,
  RefreshCw,
  RotateCcw,
  Send,
  ShieldCheck,
  Sun,
  User as UserIcon,
} from 'lucide-react';
import { getDefaultHomeRoute, useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { AI_TIMEOUT_MS, api } from '../services/api';
import { BrandLogo } from '../components/StatusBadges';

interface GuestMessage {
  id: string;
  sender: 'customer' | 'ai';
  content: string;
  timestamp: string;
  responseTimeMs?: number;
}

export const GUEST_WELCOME_MESSAGE =
  "Hello! Welcome to ResolveIQ AI Guest Chat. I can help answer general support questions right away. Please note that this is a temporary guest session — your messages are not remembered after you leave. Sign in or create a free customer account to save your conversation history, preferences, and support tickets across visits.";

const SUGGESTED_STARTERS = [
  'What can ResolveIQ AI help me with?',
  'My order delivery is delayed. What steps should I take?',
  'I already tried reinstalling the app, but it still crashes.',
  'How does persistent memory work for signed-in customers?',
];

export default function LandingPage() {
  const { user, loading } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [messages, setMessages] = useState<GuestMessage[]>([
    {
      id: 'welcome',
      sender: 'ai',
      content: GUEST_WELCOME_MESSAGE,
      timestamp: new Date().toISOString(),
    },
  ]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [slowNotice, setSlowNotice] = useState(false);
  const [error, setError] = useState('');
  const [lastFailedMessage, setLastFailedMessage] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  // Authenticated users must always use their authenticated chat/workspace, never guest chat
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-[#070B14] text-sm text-slate-500">
        Loading ResolveIQ AI...
      </div>
    );
  }
  if (user) {
    return <Navigate to={getDefaultHomeRoute(user)} replace />;
  }

  const sendMessage = async (text: string, isRetry = false) => {
    const clean = text.trim();
    if (!clean || sending) return;

    setError('');
    setLastFailedMessage(null);
    setSlowNotice(false);

    let nextMessages = messages;
    if (!isRetry) {
      const userMsg: GuestMessage = {
        id: `u-${Date.now()}`,
        sender: 'customer',
        content: clean,
        timestamp: new Date().toISOString(),
      };
      nextMessages = [...messages, userMsg];
      setMessages(nextMessages);
      setInput('');
    }

    setSending(true);
    const slowTimer = setTimeout(() => setSlowNotice(true), 4500);

    try {
      const historyPayload = nextMessages
        .filter((m) => m.id !== 'welcome')
        .slice(-10)
        .map((m) => ({ sender: m.sender, content: m.content }));

      const res = await api.post<{
        reply: string;
        llm_status: string;
        response_time_ms: number;
      }>(
        '/api/chat/public',
        {
          message: clean,
          history: historyPayload.slice(0, -1),
        },
        { timeoutMs: AI_TIMEOUT_MS }
      );

      const aiMsg: GuestMessage = {
        id: `a-${Date.now()}`,
        sender: 'ai',
        content: res.reply,
        timestamp: new Date().toISOString(),
        responseTimeMs: res.response_time_ms,
      };
      setMessages((prev) => [...prev, aiMsg]);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to reach ResolveIQ AI right now. Please try again.'
      );
      setLastFailedMessage(clean);
    } finally {
      clearTimeout(slowTimer);
      setSlowNotice(false);
      setSending(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendMessage(input);
  };

  const handleReset = () => {
    setError('');
    setLastFailedMessage(null);
    setMessages([
      {
        id: 'welcome',
        sender: 'ai',
        content: GUEST_WELCOME_MESSAGE,
        timestamp: new Date().toISOString(),
      },
    ]);
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 dark:bg-[#070B14] text-slate-900 dark:text-slate-100">
      {/* Clean Header */}
      <header className="sticky top-0 z-40 border-b border-slate-200/80 dark:border-slate-800/80 bg-white/85 dark:bg-[#070B14]/85 backdrop-blur-xl">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <Link to="/" className="shrink-0">
            <BrandLogo />
          </Link>

          <div className="flex items-center gap-2 sm:gap-3">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <Link to="/login" className="btn-secondary text-xs sm:text-sm px-3 sm:px-4 py-2">
              Sign In
            </Link>
            <Link
              to="/register"
              className="btn-primary text-xs sm:text-sm px-3 sm:px-4 py-2 hidden sm:inline-flex"
            >
              Create Account
            </Link>
          </div>
        </div>
      </header>

      {/* Main Customer-First AI Chat Experience */}
      <main className="flex-1 flex flex-col max-w-4xl w-full mx-auto px-3 sm:px-6 py-5 sm:py-8">
        <div className="text-center mb-5 space-y-2">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20">
            <Clock className="w-3.5 h-3.5" />
            Temporary Guest Support Chat
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">
            How can we help you today?
          </h1>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 max-w-xl mx-auto">
            Try ResolveIQ AI immediately as a guest (no memory saved between visits). Sign in or
            create a free customer account to enable persistent memory and ticket tracking.
          </p>
        </div>

        <div className="flex-1 flex flex-col glass-panel overflow-hidden min-h-[500px] sm:min-h-[560px] shadow-glow">
          {/* Chat Header Bar */}
          <div className="px-4 sm:px-5 py-3 border-b border-slate-200/80 dark:border-slate-800/80 flex items-center justify-between gap-2 bg-white/60 dark:bg-[#0B1120]/60">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-600 to-violet-600 flex items-center justify-center text-white">
                <Bot className="w-4 h-4" />
              </div>
              <div>
                <div className="text-sm font-semibold leading-tight flex items-center gap-2">
                  ResolveIQ Assistant
                  <span className="inline-flex items-center gap-1 text-[10px] font-medium px-1.5 py-0.5 rounded-full bg-amber-500/10 text-amber-600 dark:text-amber-400">
                    Guest Mode
                  </span>
                </div>
                <div className="text-[11px] text-slate-500">
                  Temporary chat · Messages are not stored across sessions
                </div>
              </div>
            </div>

            <button
              onClick={handleReset}
              className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1.5 rounded-lg text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
              title="Start a new guest chat"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">New Chat</span>
            </button>
          </div>

          {/* Messages Area */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex gap-2.5 ${m.sender === 'customer' ? 'justify-end' : 'justify-start'}`}
              >
                {m.sender === 'ai' && (
                  <div className="w-7 h-7 rounded-lg bg-blue-500/10 text-blue-500 flex items-center justify-center shrink-0 mt-0.5">
                    <Bot className="w-4 h-4" />
                  </div>
                )}

                <div
                  className={`max-w-[85%] sm:max-w-[78%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                    m.sender === 'customer'
                      ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-br-sm'
                      : 'bg-slate-100 dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 text-slate-800 dark:text-slate-100 rounded-bl-sm'
                  }`}
                >
                  <div className="whitespace-pre-wrap">{m.content}</div>
                  <div
                    className={`mt-1.5 text-[10px] flex items-center gap-2 ${
                      m.sender === 'customer' ? 'text-blue-100' : 'text-slate-400'
                    }`}
                  >
                    <span>
                      {new Date(m.timestamp).toLocaleTimeString([], {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </span>
                    {m.responseTimeMs ? <span>· {m.responseTimeMs}ms</span> : null}
                  </div>
                </div>

                {m.sender === 'customer' && (
                  <div className="w-7 h-7 rounded-lg bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-300 flex items-center justify-center shrink-0 mt-0.5">
                    <UserIcon className="w-4 h-4" />
                  </div>
                )}
              </div>
            ))}

            {messages.length === 1 && !sending && (
              <div className="pt-2 space-y-2">
                <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400 pl-9">
                  Try asking
                </div>
                <div className="flex flex-wrap gap-2 pl-0 sm:pl-9">
                  {SUGGESTED_STARTERS.map((starter) => (
                    <button
                      key={starter}
                      type="button"
                      onClick={() => sendMessage(starter)}
                      className="text-left text-xs px-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0D1424] hover:border-blue-500/40 hover:bg-blue-500/5 text-slate-700 dark:text-slate-200 transition-all"
                    >
                      {starter}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {sending && (
              <div className="flex gap-2.5 items-start">
                <div className="w-7 h-7 rounded-lg bg-blue-500/10 text-blue-500 flex items-center justify-center shrink-0">
                  <Bot className="w-4 h-4" />
                </div>
                <div className="px-4 py-3 rounded-2xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-xs text-slate-500 flex items-center gap-2">
                  <span className="flex gap-1">
                    <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce" />
                    <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce [animation-delay:0.15s]" />
                    <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-bounce [animation-delay:0.3s]" />
                  </span>
                  {slowNotice
                    ? 'Waking up the AI server (this can take up to a minute on first request)...'
                    : 'ResolveIQ AI is thinking...'}
                </div>
              </div>
            )}

            {error && (
              <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-xs text-rose-500 flex flex-wrap items-center justify-between gap-2">
                <span>{error}</span>
                {lastFailedMessage && (
                  <button
                    type="button"
                    onClick={() => sendMessage(lastFailedMessage, true)}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 font-medium"
                  >
                    <RefreshCw className="w-3 h-3" /> Retry
                  </button>
                )}
              </div>
            )}
            <div ref={endRef} />
          </div>

          {/* Guest Persistence Banner */}
          <div className="px-4 py-2 bg-blue-500/5 border-t border-blue-500/15 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
              <Lock className="w-3.5 h-3.5 text-blue-500 shrink-0" />
              <span>
                Guest chats are temporary. Sign in to unlock persistent Hindsight memory, order
                context, and ticket tracking.
              </span>
            </div>
            <Link
              to="/register"
              className="text-blue-600 dark:text-blue-400 font-semibold hover:underline shrink-0"
            >
              Create Free Account →
            </Link>
          </div>

          {/* Chat Input */}
          <form
            onSubmit={handleSubmit}
            className="p-3 sm:p-4 border-t border-slate-200/80 dark:border-slate-800/80 bg-white/70 dark:bg-[#0B1120]/70 flex items-center gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask a general support question..."
              className="input-field flex-1"
              disabled={sending}
              aria-label="Message ResolveIQ AI"
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="btn-primary px-4 shrink-0"
              aria-label="Send message"
            >
              <Send className="w-4 h-4" />
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs text-slate-500">
          <span className="inline-flex items-center gap-1.5">
            <Brain className="w-3.5 h-3.5 text-blue-500" /> Persistent memory available for
            registered customers
          </span>
          <span className="inline-flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-emerald-500" /> No private customer data is
            accessible in guest mode
          </span>
        </div>
      </main>
    </div>
  );
}
