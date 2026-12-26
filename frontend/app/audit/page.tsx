'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Activity, ShieldCheck, ShieldAlert } from 'lucide-react';
import Link from 'next/link';

interface AuditRow {
  id: number;
  timestamp: string | null;
  payment_id: string;
  agent_action: string;
  reason: string | null;
  policy_check: string | null;
  result: string | null;
  event_hash: string | null;
  prev_hash: string | null;
}

interface ChainStatus {
  valid: boolean;
  checked_events: number;
  total_chained_events: number;
  head_hash?: string;
  broken_at_id?: number;
  reason: string;
}

export default function AuditPage() {
  const [events, setEvents] = useState<AuditRow[]>([]);
  const [chain, setChain] = useState<ChainStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchAuditData = async () => {
    const [listRes, verifyRes] = await Promise.all([
      api.get('/audit'),
      api.get('/audit/verify'),
    ]);
    return {
      events: (listRes.events || []) as AuditRow[],
      chain: verifyRes as ChainStatus,
    };
  };

  const loadAudit = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAuditData();
      setEvents(data.events);
      setChain(data.chain);
    } catch {
      setError('Backend API unavailable. Start FastAPI on port 8000 to inspect hash-chained audit events.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    fetchAuditData()
      .then((data) => {
        if (!active) return;
        setEvents(data.events);
        setChain(data.chain);
        setLoading(false);
      })
      .catch(() => {
        if (!active) return;
        setError('Backend API unavailable. Start FastAPI on port 8000 to inspect hash-chained audit events.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Activity className="w-6 h-6 text-blue-500" /> Audit Explorer (SHA-256 Hash-Chained)
        </h2>
        <button
          onClick={loadAudit}
          className="px-3 py-1.5 text-xs rounded-lg border border-gray-700 bg-gray-900 hover:bg-gray-800 text-gray-200"
        >
          Re-verify Chain
        </button>
      </div>

      {chain && (
        <div
          className={`p-4 rounded-xl border flex items-center gap-3 text-sm ${
            chain.valid
              ? 'bg-emerald-950/30 border-emerald-700/50 text-emerald-200'
              : 'bg-red-950/30 border-red-700/50 text-red-200'
          }`}
        >
          {chain.valid ? <ShieldCheck className="w-5 h-5" /> : <ShieldAlert className="w-5 h-5" />}
          <div>
            <p className="font-medium">
              {chain.valid ? 'Audit Chain Integrity Verified' : `Tampering Detected at Event #${chain.broken_at_id}`}
            </p>
            <p className="text-xs opacity-80">
              {chain.reason} ({chain.checked_events}/{chain.total_chained_events} chained records checked)
            </p>
          </div>
        </div>
      )}

      {error && (
        <div className="p-4 rounded-xl border border-amber-700/50 bg-amber-950/30 text-amber-200 text-sm">
          {error}
        </div>
      )}

      <div className="bg-[#111827] border border-gray-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="bg-[#0a0e1a] text-gray-400 border-b border-gray-800">
              <tr>
                <th className="px-5 py-3 font-medium">Time</th>
                <th className="px-5 py-3 font-medium">Action</th>
                <th className="px-5 py-3 font-medium">Payment ID</th>
                <th className="px-5 py-3 font-medium">Policy / Result</th>
                <th className="px-5 py-3 font-medium">SHA-256 Digest</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800">
              {loading ? (
                <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-500">Loading audit events...</td></tr>
              ) : events.length === 0 ? (
                <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-500">No audit records yet. Run recovery or replay a webhook scenario.</td></tr>
              ) : events.map((evt) => (
                <tr key={evt.id} className="hover:bg-gray-800/30 transition-colors">
                  <td className="px-5 py-3 text-gray-400">{evt.timestamp ? new Date(evt.timestamp).toLocaleString() : '—'}</td>
                  <td className="px-5 py-3 font-medium text-gray-200">{evt.agent_action}</td>
                  <td className="px-5 py-3">
                    <Link href={`/payments/${evt.payment_id}`} className="text-blue-400 hover:underline">
                      {evt.payment_id}
                    </Link>
                  </td>
                  <td className="px-5 py-3 text-gray-300 max-w-xs truncate" title={evt.reason || ''}>
                    {evt.policy_check || evt.result || evt.reason || '—'}
                  </td>
                  <td className="px-5 py-3 font-mono text-xs text-gray-400">
                    {evt.event_hash ? `${evt.event_hash.slice(0, 12)}…` : 'legacy'}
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
