import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Brain,
  CheckCircle2,
  GitBranch,
  Layers,
  MessageSquare,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Zap,
} from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import { BrandLogo } from '../components/StatusBadges';

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#070B14] text-slate-900 dark:text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 border-b border-slate-200/80 dark:border-slate-800/80 bg-white/80 dark:bg-[#070B14]/80 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <BrandLogo />
          <div className="flex items-center gap-3">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle theme"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <Link to="/login" className="btn-secondary hidden sm:inline-flex">
              Sign In
            </Link>
            <Link to="/app/demo" className="btn-primary">
              Launch Live Demo <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden pt-16 pb-20 sm:pt-24 sm:pb-28">
        <div className="absolute inset-0 pointer-events-none">
          <div className="absolute -top-24 left-1/2 -translate-x-1/2 w-[780px] h-[420px] bg-gradient-to-r from-blue-600/20 via-indigo-600/15 to-violet-600/20 blur-3xl rounded-full" />
        </div>
        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 text-center">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-medium bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20 mb-6">
            <Sparkles className="w-3.5 h-3.5" />
            Built for Hack With Hyderabad 4.0 • Powered by Hindsight &amp; Groq
          </div>
          <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight max-w-4xl mx-auto leading-[1.08]">
            Support That Remembers.{' '}
            <span className="bg-gradient-to-r from-blue-500 via-indigo-500 to-violet-500 bg-clip-text text-transparent">
              Intelligence That Improves.
            </span>
          </h1>
          <p className="mt-6 text-lg sm:text-xl text-slate-600 dark:text-slate-300 max-w-2xl mx-auto leading-relaxed">
            Traditional chatbots forget everything the moment a session ends.{' '}
            <strong className="text-slate-900 dark:text-white">ResolveIQ AI</strong> integrates
            genuine persistent memory via <strong className="text-blue-500">Hindsight by Vectorize</strong>{' '}
            so every customer is remembered across orders, preferences, and past resolutions.
          </p>
          <div className="mt-9 flex flex-wrap items-center justify-center gap-4">
            <Link to="/app/demo" className="btn-primary px-6 py-3 text-base">
              Try CUST1001 Memory Demo <ArrowRight className="w-4 h-4" />
            </Link>
            <Link to="/login" className="btn-secondary px-6 py-3 text-base">
              Open Support Workspace
            </Link>
          </div>
        </div>

        {/* Dashboard Preview Card */}
        <div className="relative max-w-6xl mx-auto px-4 sm:px-6 mt-16">
          <div className="glass-panel p-4 sm:p-6 shadow-glow">
            <div className="flex items-center justify-between pb-4 border-b border-slate-200 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-rose-500/80" />
                <span className="w-3 h-3 rounded-full bg-amber-500/80" />
                <span className="w-3 h-3 rounded-full bg-emerald-500/80" />
                <span className="ml-2 text-xs font-mono text-slate-500">
                  resolveiq.ai/app/demo — Before vs After Hindsight Memory
                </span>
              </div>
              <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-500 border border-emerald-500/20 font-medium">
                Bank: resolveiq-cust-cust1001
              </span>
            </div>
            <div className="grid md:grid-cols-2 gap-4 pt-5">
              <div className="p-4 rounded-xl bg-slate-100/80 dark:bg-slate-900/80 border border-slate-200 dark:border-slate-800">
                <div className="text-xs font-semibold uppercase tracking-wider text-rose-500 mb-2">
                  Before Memory (Stateless Chatbot)
                </div>
                <p className="text-xs text-slate-500 mb-2">Customer: &ldquo;Can you update me about my order?&rdquo;</p>
                <p className="text-sm text-slate-700 dark:text-slate-300">
                  &ldquo;I&apos;d be happy to check! Could you please provide your order number, email
                  address, and describe the issue you&apos;re experiencing?&rdquo;
                </p>
              </div>
              <div className="p-4 rounded-xl bg-gradient-to-br from-blue-600/10 to-violet-600/10 border border-blue-500/30">
                <div className="text-xs font-semibold uppercase tracking-wider text-blue-500 mb-2">
                  After Memory (ResolveIQ + Hindsight)
                </div>
                <p className="text-xs text-slate-500 mb-2">Customer: &ldquo;Can you update me about my order?&rdquo;</p>
                <p className="text-sm text-slate-800 dark:text-slate-100">
                  &ldquo;Welcome back, Alex. I remember your delayed order <strong>ORD101</strong> and
                  that our previous tracking refresh didn&apos;t resolve it. I&apos;ve flagged it for
                  priority reroute and will send your updates via <strong>email</strong> as preferred.&rdquo;
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* How Hindsight Works */}
      <section className="py-20 border-t border-slate-200/80 dark:border-slate-800/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="text-center max-w-2xl mx-auto mb-14">
            <h2 className="text-3xl font-bold tracking-tight">How Persistent AI Memory Works</h2>
            <p className="mt-3 text-slate-600 dark:text-slate-400">
              Built on Hindsight&apos;s biomimetic memory lifecycle—isolated per customer memory bank.
            </p>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            {[
              {
                step: '01 · RETAIN',
                title: 'Capture Facts & Preferences',
                desc: 'Every conversation, complaint, technical detail, and resolution outcome is retained into a dedicated per-customer Hindsight bank.',
                icon: Layers,
              },
              {
                step: '02 · RECALL',
                title: 'TEMPR Multi-Strategy Retrieval',
                desc: 'Semantic, keyword, entity graph, and temporal signals fetch relevant history before Groq generates a single token.',
                icon: Brain,
              },
              {
                step: '03 · REFLECT',
                title: 'Reason & Never Repeat Failures',
                desc: 'Hindsight synthesizes unresolved issues, communication preferences, and failed remedies so agents deliver smarter resolutions.',
                icon: GitBranch,
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.step} className="card-surface p-6 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-mono font-semibold text-blue-500">{item.step}</span>
                    <div className="w-10 h-10 rounded-xl bg-blue-500/10 text-blue-500 flex items-center justify-center">
                      <Icon className="w-5 h-5" />
                    </div>
                  </div>
                  <h3 className="text-lg font-semibold">{item.title}</h3>
                  <p className="text-sm text-slate-600 dark:text-slate-400 leading-relaxed">{item.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Enterprise Capabilities */}
      <section className="py-20 border-t border-slate-200/80 dark:border-slate-800/80 bg-white/40 dark:bg-[#0B1120]/50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6">
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {[
              {
                icon: MessageSquare,
                title: 'Context-Aware Support Chat',
                desc: 'Groq LPU-powered responses enriched with live Hindsight memory and transparent citations.',
              },
              {
                icon: CheckCircle2,
                title: 'Feedback-Driven Learning',
                desc: 'Helpful / Not Helpful & resolution outcomes are retained so failed remedies are never repeated.',
              },
              {
                icon: ShieldCheck,
                title: 'Customer Isolation & Privacy',
                desc: 'Dedicated Hindsight bank per customer ID with inspect, correct, invalidate, and clear controls.',
              },
              {
                icon: Zap,
                title: 'Smart Ticket AI Assist',
                desc: 'Draft ticket resolutions backed by full customer conversation history and preferences.',
              },
              {
                icon: Brain,
                title: 'Memory Inspector & Timeline',
                desc: 'Audit Day-by-Day memory evolution and verify exactly which memories influenced each reply.',
              },
              {
                icon: Sparkles,
                title: 'Unresolved & Repeat Detection',
                desc: 'Automatically surfaces recurring complaints and flags complex cases for human handoff.',
              },
            ].map((feat) => {
              const Icon = feat.icon;
              return (
                <div key={feat.title} className="card-surface p-6 space-y-2.5">
                  <Icon className="w-5 h-5 text-violet-500" />
                  <h3 className="font-semibold text-base">{feat.title}</h3>
                  <p className="text-sm text-slate-600 dark:text-slate-400">{feat.desc}</p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-slate-200 dark:border-slate-800 py-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-slate-500">
          <BrandLogo />
          <div>ResolveIQ AI — Hack With Hyderabad 4.0 • Powered by Hindsight by Vectorize &amp; Groq</div>
        </div>
      </footer>
    </div>
  );
}
