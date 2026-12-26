'use client';

import { useState } from 'react';
import { api } from '@/lib/api';
import { Shield, ShieldAlert, ShieldCheck, Play } from 'lucide-react';

interface GuardrailScenarioResult {
  name: string;
  passed: boolean;
  details: string;
}

export default function GuardrailsPage() {
  const [results, setResults] = useState<GuardrailScenarioResult[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const runTests = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = (await api.post('/guardrails/test')) as { results?: GuardrailScenarioResult[]; scenarios?: Array<{ scenario?: string; name?: string; passed?: boolean; status?: string; explanation?: string; details?: string }> };
      if (Array.isArray(res.results)) {
        setResults(res.results);
      } else if (Array.isArray(res.scenarios)) {
        setResults(
          res.scenarios.map((s) => ({
            name: s.name || s.scenario || 'Guardrail Scenario',
            passed: s.passed ?? s.status === 'passed',
            details: s.details || s.explanation || 'Evaluated by deterministic policy engine.',
          }))
        );
      } else {
        setResults([]);
      }
    } catch {
      setError('Backend API unavailable. Start FastAPI on port 8000 to execute live guardrail scenarios.');
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Shield className="w-6 h-6 text-emerald-500" /> Guardrails Verification
        </h2>
        <button
          onClick={runTests}
          disabled={running}
          className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-600/50 text-white px-4 py-2 rounded-lg text-sm transition-colors"
        >
          {running ? <span className="animate-pulse">Running Tests...</span> : <><Play className="w-4 h-4" /> Run Live Guardrail Tests</>}
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-xl border border-amber-700/50 bg-amber-950/30 text-amber-200 text-sm">{error}</div>
      )}

      <div className="bg-[#111827] border border-gray-800 rounded-xl overflow-hidden">
        {results.length === 0 ? (
          <div className="p-12 text-center text-gray-500 flex flex-col items-center">
            <Shield className="w-12 h-12 mb-4 opacity-20" />
            <p>Click &ldquo;Run Live Guardrail Tests&rdquo; to verify deterministic safety rules against FastAPI.</p>
          </div>
        ) : (
          <div className="divide-y divide-gray-800">
            {results.map((result, idx) => (
              <div key={`${result.name}-${idx}`} className="p-6 flex items-start gap-4 hover:bg-gray-800/30 transition-colors">
                <div className={`mt-0.5 shrink-0 p-1.5 rounded-lg border ${
                  result.passed ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-500' : 'bg-rose-500/10 border-rose-500/20 text-rose-500'
                }`}>
                  {result.passed ? <ShieldCheck className="w-5 h-5" /> : <ShieldAlert className="w-5 h-5" />}
                </div>
                <div>
                  <h3 className="text-sm font-medium text-gray-200 mb-1">{result.name}</h3>
                  <p className="text-sm text-gray-400">{result.details}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
