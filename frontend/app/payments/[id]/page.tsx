'use client';

import { useCallback, useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Payment, AuditEvent, MlExplanation } from '@/lib/types';
import { useParams } from 'next/navigation';
import { ArrowLeft, Bot, Clock, Play, ShieldCheck } from 'lucide-react';
import Link from 'next/link';

interface PaymentDetailResponse {
  payment?: Payment;
  ml_explanation?: MlExplanation;
  audit_trail?: AuditEvent[];
  error?: string;
}

export default function PaymentDetail() {
  const { id } = useParams();
  const [data, setData] = useState<PaymentDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  const refreshPayment = useCallback(() => {
    api
      .get(`/payments/${id}`)
      .then((res) => {
        const parsed = res as PaymentDetailResponse;
        if (parsed.error || !parsed.payment) {
          setError(parsed.error || 'Payment not found.');
          setData(null);
        } else {
          setData(parsed);
          setError(null);
        }
      })
      .catch(() => {
        setError('Backend API unavailable. Start FastAPI on port 8000 to view payment details.');
        setData(null);
      })
      .finally(() => setLoading(false));
  }, [id]);

  useEffect(() => {
    let active = true;
    api
      .get(`/payments/${id}`)
      .then((res) => {
        if (!active) return;
        const parsed = res as PaymentDetailResponse;
        if (parsed.error || !parsed.payment) {
          setError(parsed.error || 'Payment not found.');
          setData(null);
        } else {
          setData(parsed);
          setError(null);
        }
      })
      .catch(() => {
        if (!active) return;
        setError('Backend API unavailable. Start FastAPI on port 8000 to view payment details.');
        setData(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  const runRecovery = async () => {
    setRunning(true);
    setActionMessage(null);
    try {
      const res = (await api.post(`/recovery/single/${id}`)) as { recovery_status?: string; action?: string; error?: string };
      if (res.error) {
        setActionMessage(`Recovery rejected: ${res.error}`);
      } else {
        setActionMessage(`Recovery step executed (${res.action || res.recovery_status || 'updated'}).`);
        refreshPayment();
      }
    } catch (err) {
      setActionMessage(`Recovery request failed: ${err instanceof Error ? err.message : 'backend error'}`);
    } finally {
      setRunning(false);
    }
  };

  if (loading) return <div className="text-gray-400">Loading payment details...</div>;
  if (error || !data?.payment) {
    return (
      <div className="space-y-4">
        <Link href="/payments" className="inline-flex items-center gap-2 text-sm text-gray-400 hover:text-white">
          <ArrowLeft className="w-4 h-4" /> Back to Payments
        </Link>
        <div className="p-4 rounded-xl border border-amber-700/50 bg-amber-950/30 text-amber-200 text-sm">
          {error || 'Payment not found.'}
        </div>
      </div>
    );
  }

  const payment = data.payment;
  const auditTrail = data.audit_trail || [];
  const explanation = data.ml_explanation;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-4">
        <Link href="/payments" className="p-2 hover:bg-gray-800 rounded-lg transition-colors text-gray-400 hover:text-white">
          <ArrowLeft className="w-5 h-5" />
        </Link>
        <div>
          <h2 className="text-2xl font-semibold text-white flex flex-wrap items-center gap-3">
            Payment {payment.id}
            <span className="px-3 py-1 rounded-full text-xs bg-blue-500/10 text-blue-400 border border-blue-500/20">
              {(payment.recovery_status || 'unknown').toUpperCase()}
            </span>
            {payment.lifecycle_state && (
              <span className="px-3 py-1 rounded-full text-xs bg-gray-800 text-gray-300 border border-gray-700">
                STATE: {payment.lifecycle_state}
              </span>
            )}
          </h2>
        </div>
      </div>

      {actionMessage && (
        <div className="p-3 rounded-lg border border-blue-700/40 bg-blue-950/30 text-blue-200 text-sm">{actionMessage}</div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-[#111827] border border-gray-800 rounded-xl p-6">
            <h3 className="text-lg font-medium text-white mb-4 flex items-center gap-2">
              <Bot className="w-5 h-5 text-blue-500" /> Explainable ML Diagnosis & Guardrail Plan
            </h3>
            <div className="p-4 bg-[#0a0e1a] rounded-lg border border-gray-800 text-sm text-gray-300 leading-relaxed space-y-3">
              <p>
                <strong className="text-white">Failure Reason:</strong>{' '}
                <span className="text-rose-400 capitalize">
                  {(payment.failure_reason || payment.failure_category || 'none').replaceAll('_', ' ')}
                </span>
              </p>
              {explanation && (
                <>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
                    <div className="bg-[#111827] border border-gray-800 rounded-lg p-3">
                      <div className="text-xs text-gray-400">Predicted Recovery Prob.</div>
                      <div className="text-lg font-semibold text-white">
                        {typeof explanation.recovery_probability === 'number'
                          ? `${(explanation.recovery_probability * 100).toFixed(1)}%`
                          : 'N/A'}
                      </div>
                    </div>
                    <div className="bg-[#111827] border border-gray-800 rounded-lg p-3">
                      <div className="text-xs text-gray-400">Recommended Action</div>
                      <div className="text-sm font-semibold text-blue-400 mt-1">
                        {explanation.recommended_action || 'N/A'}
                      </div>
                    </div>
                    <div className="bg-[#111827] border border-gray-800 rounded-lg p-3">
                      <div className="text-xs text-gray-400">Policy / Guardrail</div>
                      <div className="text-sm font-semibold text-emerald-400 mt-1">
                        {explanation.policy_decision || explanation.guardrail_triggered || 'Checked'}
                      </div>
                    </div>
                  </div>
                  {explanation.top_factors && explanation.top_factors.length > 0 && (
                    <div>
                      <p className="text-xs text-gray-400 mb-2">Log-Odds Feature Attributions ({explanation.model_type || 'LogisticRegression'}):</p>
                      <div className="space-y-1.5">
                        {explanation.top_factors.slice(0, 5).map((factor, idx) => (
                          <div key={`${factor.feature}-${idx}`} className="flex justify-between text-xs bg-[#111827] px-3 py-1.5 rounded border border-gray-800">
                            <span className="font-mono text-gray-300">{factor.feature}</span>
                            <span className={factor.contribution >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                              {factor.contribution >= 0 ? '+' : ''}
                              {factor.contribution.toFixed(3)} ({factor.direction})
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}
              <div className="pt-3 border-t border-gray-800 flex gap-3">
                <button
                  onClick={runRecovery}
                  disabled={running}
                  className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white px-4 py-2 rounded-lg text-sm transition-colors"
                >
                  <Play className="w-4 h-4" /> {running ? 'Running...' : 'Execute Recovery Step'}
                </button>
              </div>
            </div>
          </div>

          <div className="bg-[#111827] border border-gray-800 rounded-xl p-6">
            <h3 className="text-lg font-medium text-white mb-4 flex items-center gap-2">
              <ShieldCheck className="w-5 h-5 text-emerald-400" /> Hash-Chained Recovery Timeline ({auditTrail.length})
            </h3>
            {auditTrail.length === 0 ? (
              <p className="text-sm text-gray-500">No audit events recorded for this payment yet.</p>
            ) : (
              <div className="space-y-4">
                {auditTrail.map((evt) => (
                  <div key={evt.id} className="bg-[#0a0e1a] border border-gray-800 p-4 rounded-xl">
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                      <div className="font-semibold text-gray-200 text-sm flex items-center gap-2">
                        <Clock className="w-4 h-4 text-blue-500" /> {evt.action}
                      </div>
                      <time className="text-xs text-gray-500">
                        {evt.timestamp ? new Date(evt.timestamp).toLocaleString() : '—'}
                      </time>
                    </div>
                    <p className="text-sm text-gray-400">{evt.reason}</p>
                    <div className="mt-2 flex flex-wrap gap-3 text-xs text-gray-500 font-mono">
                      <span>tool: {evt.tool_called}</span>
                      <span>result: {evt.result}</span>
                      {evt.event_hash && <span>sha256: {evt.event_hash.slice(0, 14)}…</span>}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="space-y-6">
          <div className="bg-[#111827] border border-gray-800 rounded-xl p-6">
            <h3 className="text-sm font-medium text-gray-400 mb-4">Payment Details</h3>
            <dl className="space-y-4 text-sm">
              <div>
                <dt className="text-gray-500">Customer</dt>
                <dd className="text-gray-200 font-medium">{payment.customer_email}</dd>
              </div>
              <div>
                <dt className="text-gray-500">Amount</dt>
                <dd className="text-gray-200 font-medium">
                  {payment.currency} {payment.amount}
                </dd>
              </div>
              <div>
                <dt className="text-gray-500">Attempts</dt>
                <dd className="text-gray-200">{payment.attempt_count ?? 0}</dd>
              </div>
              <div>
                <dt className="text-gray-500">Failure Reason</dt>
                <dd className="text-rose-400 capitalize">
                  {(payment.failure_reason || payment.failure_category || 'none').replaceAll('_', ' ')}
                </dd>
              </div>
              <div>
                <dt className="text-gray-500">Created At</dt>
                <dd className="text-gray-200">
                  {payment.created_at ? new Date(payment.created_at).toLocaleString() : '—'}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      </div>
    </div>
  );
}
