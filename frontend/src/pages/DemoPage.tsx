import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Brain,
  CheckCircle2,
  Play,
  RotateCcw,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import type { RetrievedMemory } from '../types';
import { HindsightStatusBadge } from '../components/StatusBadges';

interface DemoStepDef {
  step: number;
  day: string;
  title: string;
  customer_message: string;
  expected_memory_effect: string;
  is_feedback_step: boolean;
}

interface StepResult {
  step: DemoStepDef;
  customer_message: string;
  ai_reply: string;
  llm_status: string;
  hindsight_recall_status: string;
  hindsight_retain_status: string;
  retained_to_hindsight: boolean;
  retrieved_memories: RetrievedMemory[];
  memory_explanation: string;
}

interface CompareResult {
  query: string;
  before_memory: { reply: string; status: string; latency_ms: number };
  after_memory: {
    reply: string;
    status: string;
    latency_ms: number;
    hindsight_status: string;
    memories_used: RetrievedMemory[];
    memory_explanation: string;
  };
}

export default function DemoPage() {
  const { showToast } = useToast();
  const [steps, setSteps] = useState<DemoStepDef[]>([]);
  const [hindsightConfigured, setHindsightConfigured] = useState<boolean | null>(null);
  const [groqConfigured, setGroqConfigured] = useState<boolean | null>(null);
  const [results, setResults] = useState<Record<number, StepResult>>({});
  const [runningStep, setRunningStep] = useState<number | null>(null);
  const [resetting, setResetting] = useState(false);

  const [compareQuery, setCompareQuery] = useState('Can you update me about my order?');
  const [comparing, setComparing] = useState(false);
  const [compareResult, setCompareResult] = useState<CompareResult | null>(null);

  useEffect(() => {
    api
      .get<{
        steps: DemoStepDef[];
        hindsight_configured: boolean;
        groq_configured: boolean;
      }>('/api/demo/scenario')
      .then((res) => {
        setSteps(res.steps);
        setHindsightConfigured(res.hindsight_configured);
        setGroqConfigured(res.groq_configured);
      })
      .catch(() => {});
  }, []);

  const runStep = async (stepNumber: number) => {
    setRunningStep(stepNumber);
    try {
      const res = await api.post<StepResult>('/api/demo/run-step', {
        step_number: stepNumber,
        customer_id: 'CUST1001',
      });
      setResults((prev) => ({ ...prev, [stepNumber]: res }));
      showToast(`Step ${stepNumber} executed!`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Failed to run demo step', 'error');
    } finally {
      setRunningStep(null);
    }
  };

  const runAllSteps = async () => {
    for (const s of steps) {
      await runStep(s.step);
    }
  };

  const handleReset = async () => {
    setResetting(true);
    try {
      await api.post('/api/demo/reset/CUST1001');
      setResults({});
      setCompareResult(null);
      showToast('Reset CUST1001 live memory bank for a fresh demonstration.', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Reset failed', 'error');
    } finally {
      setResetting(false);
    }
  };

  const handleCompare = async () => {
    if (!compareQuery.trim()) return;
    setComparing(true);
    try {
      const res = await api.post<CompareResult>('/api/demo/compare', {
        customer_id: 'CUST1001',
        message: compareQuery.trim(),
      });
      setCompareResult(res);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Comparison failed', 'error');
    } finally {
      setComparing(false);
    }
  };

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-500 uppercase tracking-wider mb-1">
            <Sparkles className="w-3.5 h-3.5" /> Judge Walkthrough · Alex Johnson (CUST1001)
          </div>
          <h1 className="text-2xl font-bold tracking-tight">
            Persistent Memory Demonstration &amp; Before/After Comparison
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Reproduce the 5-interaction journey for simulated order <strong>ORD101</strong> and compare
            stateless vs Hindsight-powered replies side by side.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={runAllSteps}
            disabled={runningStep !== null}
            className="btn-primary"
          >
            <Play className="w-4 h-4" /> Run All 5 Steps Sequentially
          </button>
          <button onClick={handleReset} disabled={resetting} className="btn-secondary">
            <RotateCcw className="w-4 h-4" /> Reset CUST1001 Memory
          </button>
        </div>
      </div>

      {/* Credential Warning if unconfigured */}
      {hindsightConfigured !== null &&
        groqConfigured !== null &&
        (!hindsightConfigured || !groqConfigured) && (
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-start gap-3 text-sm">
          <AlertTriangle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-amber-600 dark:text-amber-400">
              Live API Configuration Status
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 mt-1">
              Groq LLM: <strong>{groqConfigured ? 'Configured' : 'Not configured'}</strong> ·
              Hindsight Cloud: <strong>{hindsightConfigured ? 'Configured' : 'Not configured'}</strong>.
              Set <code>GROQ_API_KEY</code> and <code>HINDSIGHT_API_KEY</code> in{' '}
              <code>backend/.env</code> (or Admin Panel) to execute live memory retention and recall.
              ResolveIQ never fabricates Hindsight responses when keys are missing.
            </p>
          </div>
        </div>
      )}

      {/* 5-Step Interactive Scenario */}
      <div className="space-y-4">
        {steps.map((s) => {
          const res = results[s.step];
          const isRunning = runningStep === s.step;
          return (
            <div key={s.step} className="card-surface p-5 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold bg-blue-500/10 text-blue-500">
                      {s.day} · Step {s.step}
                    </span>
                    <h3 className="font-semibold text-base">{s.title}</h3>
                  </div>
                  <p className="text-xs text-slate-500 mt-1">{s.expected_memory_effect}</p>
                </div>

                <button
                  onClick={() => runStep(s.step)}
                  disabled={runningStep !== null}
                  className="btn-secondary text-xs px-3.5 py-2 shrink-0"
                >
                  {isRunning ? 'Executing...' : res ? 'Re-run Step' : 'Execute Live Step'}
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="p-3 rounded-xl bg-slate-100 dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-sm">
                <span className="text-xs font-semibold text-blue-500 mr-2">Alex (CUST1001):</span>
                &ldquo;{s.customer_message}&rdquo;
              </div>

              {res && (
                <div className="p-4 rounded-xl bg-gradient-to-br from-blue-600/5 to-violet-600/5 border border-blue-500/20 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-violet-500 flex items-center gap-1.5">
                      <Brain className="w-3.5 h-3.5" /> ResolveIQ AI Response
                    </span>
                    <div className="flex items-center gap-2">
                      <HindsightStatusBadge status={res.hindsight_recall_status} />
                      <span className="text-[11px] font-mono text-slate-500">
                        Retain: {res.retained_to_hindsight ? 'Stored' : res.hindsight_retain_status}
                      </span>
                    </div>
                  </div>
                  <p className="text-sm text-slate-800 dark:text-slate-100 whitespace-pre-wrap">
                    {res.ai_reply}
                  </p>
                  <div className="text-xs text-slate-500 border-t border-slate-200/70 dark:border-slate-800 pt-2">
                    {res.memory_explanation}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Side-by-Side BEFORE vs AFTER MEMORY Comparison */}
      <div className="glass-panel p-6 space-y-5">
        <div>
          <h2 className="text-xl font-bold tracking-tight">
            Before Memory vs. After Memory (Live Comparison)
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Send the exact same message for CUST1001 simultaneously to a stateless chatbot (no
            memory) and ResolveIQ AI (with live Hindsight recall).
          </p>
        </div>

        <div className="flex flex-col sm:flex-row gap-3">
          <input
            value={compareQuery}
            onChange={(e) => setCompareQuery(e.target.value)}
            className="input-field flex-1"
            placeholder="Ask a follow-up question as Alex Johnson (CUST1001)..."
          />
          <button onClick={handleCompare} disabled={comparing} className="btn-primary shrink-0">
            {comparing ? 'Comparing...' : 'Run Side-by-Side Comparison'}
          </button>
        </div>

        {compareResult && (
          <div className="grid md:grid-cols-2 gap-5">
            <div className="p-5 rounded-2xl bg-rose-500/5 border border-rose-500/20 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-rose-500 flex items-center gap-1.5">
                  <XCircle className="w-4 h-4" /> Before Memory (Traditional Chatbot)
                </span>
                <span className="text-xs font-mono text-slate-400">0 memories</span>
              </div>
              <p className="text-sm text-slate-800 dark:text-slate-100 whitespace-pre-wrap leading-relaxed">
                {compareResult.before_memory.reply}
              </p>
            </div>

            <div className="p-5 rounded-2xl bg-emerald-500/5 border border-emerald-500/25 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-emerald-500 flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4" /> After Memory (ResolveIQ + Hindsight)
                </span>
                <HindsightStatusBadge status={compareResult.after_memory.hindsight_status} />
              </div>
              <p className="text-sm text-slate-800 dark:text-slate-100 whitespace-pre-wrap leading-relaxed">
                {compareResult.after_memory.reply}
              </p>
              <div className="pt-2 border-t border-emerald-500/20 space-y-1.5">
                <div className="text-xs font-semibold text-emerald-500">
                  Hindsight Memories Injected ({compareResult.after_memory.memories_used.length}):
                </div>
                {compareResult.after_memory.memories_used.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    {compareResult.after_memory.memory_explanation}
                  </p>
                ) : (
                  compareResult.after_memory.memories_used.map((m, i) => (
                    <div key={m.id || i} className="text-xs p-2 rounded-lg bg-white/60 dark:bg-slate-900/80">
                      [{m.type || 'fact'}] {m.text}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
