'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Payment, AuditEvent } from '@/lib/types';
import { useParams, useRouter } from 'next/navigation';
import { ArrowLeft, Bot, AlertCircle, CheckCircle2, Clock, Play } from 'lucide-react';
import Link from 'next/link';

export default function PaymentDetail() {
  const { id } = useParams();
  const [data, setData] = useState<{payment: Payment, audit_events: AuditEvent[]} | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get(`/payments/${id}`).then(res => {
      setData(res);
      setLoading(false);
    }).catch(() => {
      // Fallback
      setData({
        payment: { id: id as string, amount: 5000, currency: 'INR', status: 'failed', recovery_status: 'in_progress', customer_email: 'user@example.com', failure_reason: 'insufficient_funds', created_at: new Date().toISOString(), updated_at: new Date().toISOString() },
        audit_events: [
          { id: '1', payment_id: id as string, action: 'Payment Failed', details: 'Insufficient funds returned by bank.', created_at: new Date().toISOString() },
          { id: '2', payment_id: id as string, action: 'AI Diagnosis', details: 'Identified as temporary funding issue. Scheduling retry for 5th of month.', created_at: new Date().toISOString() }
        ]
      });
      setLoading(false);
    });
  }, [id]);

  const runRecovery = async () => {
    try {
      await api.post(`/recovery/single/${id}`);
      alert("Recovery initiated");
    } catch {
      alert("Recovery initiated (demo mode)");
    }
  };

  if (loading || !data) return <div className="text-gray-400">Loading payment details...</div>;

  const { payment, audit_events } = data;

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4">
        <Link href="/payments" className="p-2 hover:bg-gray-800 rounded-lg transition-colors text-gray-400 hover:text-white">
          <ArrowLeft className="w-5 h-5" />
        </Link>
        <div>
          <h2 className="text-2xl font-semibold text-white flex items-center gap-3">
            Payment {payment.id}
            <span className="px-3 py-1 rounded-full text-xs bg-blue-500/10 text-blue-400 border border-blue-500/20">
              {payment.recovery_status.toUpperCase()}
            </span>
          </h2>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <div className="bg-[#111827] border border-gray-800 rounded-xl p-6">
            <h3 className="text-lg font-medium text-white mb-4 flex items-center gap-2">
              <Bot className="w-5 h-5 text-blue-500" /> AI Diagnosis & Plan
            </h3>
            <div className="p-4 bg-[#0a0e1a] rounded-lg border border-gray-800 text-sm text-gray-300 leading-relaxed">
              <p><strong className="text-white">Analysis:</strong> The payment failed due to <span className="text-rose-400">{payment.failure_reason.replace('_', ' ')}</span>.</p>
              <p className="mt-2"><strong className="text-white">Strategy:</strong> Schedule optimal retry timing based on historical user funding patterns. Send pre-retry notification via SMS.</p>
              <div className="mt-4 pt-4 border-t border-gray-800 flex gap-3">
                <button onClick={runRecovery} className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg text-sm transition-colors">
                  <Play className="w-4 h-4" /> Execute Recovery Plan
                </button>
              </div>
            </div>
          </div>

          <div className="bg-[#111827] border border-gray-800 rounded-xl p-6">
            <h3 className="text-lg font-medium text-white mb-4">Recovery Timeline</h3>
            <div className="space-y-6 relative before:absolute before:inset-0 before:ml-5 before:-translate-x-px md:before:mx-auto md:before:translate-x-0 before:h-full before:w-0.5 before:bg-gradient-to-b before:from-transparent before:via-gray-700 before:to-transparent">
              {audit_events.map((evt, idx) => (
                <div key={evt.id} className="relative flex items-center justify-between md:justify-normal md:odd:flex-row-reverse group is-active">
                  <div className="flex items-center justify-center w-10 h-10 rounded-full border border-gray-700 bg-[#111827] text-gray-400 group-[.is-active]:text-blue-500 shadow shrink-0 md:order-1 md:group-odd:-translate-x-1/2 md:group-even:translate-x-1/2 z-10">
                    <Clock className="w-4 h-4" />
                  </div>
                  <div className="w-[calc(100%-4rem)] md:w-[calc(50%-2.5rem)] bg-[#0a0e1a] border border-gray-800 p-4 rounded-xl shadow">
                    <div className="flex items-center justify-between space-x-2 mb-1">
                      <div className="font-bold text-gray-200 text-sm">{evt.action}</div>
                      <time className="text-xs font-medium text-gray-500">{new Date(evt.created_at).toLocaleString()}</time>
                    </div>
                    <div className="text-sm text-gray-400">{evt.details}</div>
                  </div>
                </div>
              ))}
            </div>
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
                <dd className="text-gray-200 font-medium">{payment.currency} {payment.amount}</dd>
              </div>
              <div>
                <dt className="text-gray-500">Failure Reason</dt>
                <dd className="text-rose-400 capitalize">{payment.failure_reason.replace('_', ' ')}</dd>
              </div>
              <div>
                <dt className="text-gray-500">Created At</dt>
                <dd className="text-gray-200">{new Date(payment.created_at).toLocaleString()}</dd>
              </div>
            </dl>
          </div>
        </div>
      </div>
    </div>
  );
}
