'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Escalation } from '@/lib/types';
import { AlertTriangle, Check, X } from 'lucide-react';
import Link from 'next/link';

export default function EscalationsPage() {
  const [escalations, setEscalations] = useState<Escalation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get('/escalations')
      .then((res) => {
        const data = res as { escalations?: Escalation[] };
        setEscalations(data.escalations || []);
        setError(null);
      })
      .catch(() => {
        setEscalations([]);
        setError('Backend API unavailable. Start FastAPI on port 8000 to view escalated payments.');
      })
      .finally(() => setLoading(false));
  }, []);

  const handleAction = async (id: string, action: 'approve' | 'reject') => {
    setActionError(null);
    try {
      const res = (await api.post(`/escalations/${id}/action`, { action, notes: 'Action taken from UI' })) as {
        error?: string;
      };
      if (res.error) {
        setActionError(res.error);
        return;
      }
      setEscalations((prev) =>
        prev.map((e) => (e.id === id ? { ...e, escalation_status: action === 'approve' ? 'approved' : 'rejected' } : e))
      );
    } catch (err) {
      setActionError(`Failed to update escalation ${id}: ${err instanceof Error ? err.message : 'backend error'}`);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <AlertTriangle className="w-6 h-6 text-amber-500" /> Escalation Center
        </h2>
      </div>

      {error && (
        <div className="p-4 rounded-xl border border-amber-700/50 bg-amber-950/30 text-amber-200 text-sm">{error}</div>
      )}
      {actionError && (
        <div className="p-3 rounded-lg border border-rose-700/50 bg-rose-950/30 text-rose-200 text-sm">{actionError}</div>
      )}

      <div className="bg-[#111827] border border-gray-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="bg-[#0a0e1a] text-gray-400 border-b border-gray-800">
              <tr>
                <th className="px-6 py-4 font-medium">Payment ID</th>
                <th className="px-6 py-4 font-medium">Amount</th>
                <th className="px-6 py-4 font-medium">Reason</th>
                <th className="px-6 py-4 font-medium">Status</th>
                <th className="px-6 py-4 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800">
              {loading ? (
                <tr>
                  <td colSpan={5} className="px-6 py-8 text-center text-gray-500">
                    Loading...
                  </td>
                </tr>
              ) : escalations.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-6 py-8 text-center text-gray-500">
                    {error ? 'No live escalation data loaded.' : 'No escalated payments pending review.'}
                  </td>
                </tr>
              ) : (
                escalations.map((esc) => {
                  const status = esc.escalation_status || 'pending';
                  return (
                    <tr key={esc.id} className="hover:bg-gray-800/30 transition-colors">
                      <td className="px-6 py-4 font-mono text-xs">
                        <Link href={`/payments/${esc.id}`} className="text-blue-400 hover:underline">
                          {esc.id}
                        </Link>
                      </td>
                      <td className="px-6 py-4 text-gray-200">₹{esc.amount}</td>
                      <td className="px-6 py-4 text-gray-400 max-w-md truncate" title={esc.escalation_reason || ''}>
                        {esc.escalation_reason || 'Policy guardrail escalation'}
                      </td>
                      <td className="px-6 py-4">
                        <span
                          className={`px-2.5 py-1 rounded-full text-xs border ${
                            status === 'pending'
                              ? 'text-amber-400 bg-amber-400/10 border-amber-400/20'
                              : status === 'approved' || status === 'resolved'
                              ? 'text-emerald-400 bg-emerald-400/10 border-emerald-400/20'
                              : 'text-rose-400 bg-rose-400/10 border-rose-400/20'
                          }`}
                        >
                          {status.toUpperCase()}
                        </span>
                      </td>
                      <td className="px-6 py-4">
                        {status === 'pending' && (
                          <div className="flex gap-2">
                            <button
                              onClick={() => handleAction(esc.id, 'approve')}
                              aria-label={`Approve ${esc.id}`}
                              className="p-1.5 bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20 rounded-md transition-colors border border-emerald-500/20"
                            >
                              <Check className="w-4 h-4" />
                            </button>
                            <button
                              onClick={() => handleAction(esc.id, 'reject')}
                              aria-label={`Reject ${esc.id}`}
                              className="p-1.5 bg-rose-500/10 text-rose-400 hover:bg-rose-500/20 rounded-md transition-colors border border-rose-500/20"
                            >
                              <X className="w-4 h-4" />
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
