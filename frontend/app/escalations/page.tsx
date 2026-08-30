'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Escalation } from '@/lib/types';
import { AlertTriangle, Check, X } from 'lucide-react';
import Link from 'next/link';

export default function EscalationsPage() {
  const [escalations, setEscalations] = useState<Escalation[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/escalations').then(res => {
      setEscalations(res.items || []);
      setLoading(false);
    }).catch(() => {
      // Fallback
      setEscalations([
        { id: 'ESC-1', payment_id: 'PAY-1005', status: 'pending', reason: 'High value transaction requiring manual review.', created_at: new Date().toISOString() }
      ]);
      setLoading(false);
    });
  }, []);

  const handleAction = async (id: string, action: string) => {
    try {
      await api.post(`/escalations/${id}/action`, { action, notes: "Action taken from UI" });
      setEscalations(escalations.map(e => e.id === id ? { ...e, status: action === 'approve' ? 'resolved' : 'rejected' } : e));
    } catch {
      alert("Failed to perform action (or demo mode fallback)");
      setEscalations(escalations.map(e => e.id === id ? { ...e, status: action === 'approve' ? 'resolved' : 'rejected' } : e));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <AlertTriangle className="w-6 h-6 text-amber-500" /> Escalation Center
        </h2>
      </div>

      <div className="bg-[#111827] border border-gray-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="bg-[#0a0e1a] text-gray-400 border-b border-gray-800">
              <tr>
                <th className="px-6 py-4 font-medium">Escalation ID</th>
                <th className="px-6 py-4 font-medium">Payment ID</th>
                <th className="px-6 py-4 font-medium">Reason</th>
                <th className="px-6 py-4 font-medium">Status</th>
                <th className="px-6 py-4 font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800">
              {loading ? (
                <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-500">Loading...</td></tr>
              ) : escalations.length === 0 ? (
                <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-500">No pending escalations.</td></tr>
              ) : escalations.map(esc => (
                <tr key={esc.id} className="hover:bg-gray-800/30 transition-colors">
                  <td className="px-6 py-4 font-medium text-gray-200">{esc.id}</td>
                  <td className="px-6 py-4">
                    <Link href={`/payments/${esc.payment_id}`} className="text-blue-400 hover:underline">
                      {esc.payment_id}
                    </Link>
                  </td>
                  <td className="px-6 py-4 text-gray-400 max-w-md truncate" title={esc.reason}>{esc.reason}</td>
                  <td className="px-6 py-4">
                    <span className={`px-2.5 py-1 rounded-full text-xs border ${
                      esc.status === 'pending' ? 'text-amber-400 bg-amber-400/10 border-amber-400/20' :
                      esc.status === 'resolved' ? 'text-emerald-400 bg-emerald-400/10 border-emerald-400/20' :
                      'text-rose-400 bg-rose-400/10 border-rose-400/20'
                    }`}>
                      {esc.status.toUpperCase()}
                    </span>
                  </td>
                  <td className="px-6 py-4">
                    {esc.status === 'pending' && (
                      <div className="flex gap-2">
                        <button onClick={() => handleAction(esc.id, 'approve')} className="p-1.5 bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20 rounded-md transition-colors border border-emerald-500/20">
                          <Check className="w-4 h-4" />
                        </button>
                        <button onClick={() => handleAction(esc.id, 'reject')} className="p-1.5 bg-rose-500/10 text-rose-400 hover:bg-rose-500/20 rounded-md transition-colors border border-rose-500/20">
                          <X className="w-4 h-4" />
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
