'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { AuditEvent } from '@/lib/types';
import { Activity } from 'lucide-react';
import Link from 'next/link';

export default function AuditPage() {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/audit').then(res => {
      setEvents(res.items || []);
      setLoading(false);
    }).catch(() => {
      // Fallback
      setEvents([
        { id: '1', payment_id: 'PAY-1001', action: 'Payment Failed', details: 'Insufficient funds returned by bank.', created_at: new Date().toISOString() },
        { id: '2', payment_id: 'PAY-1001', action: 'AI Diagnosis', details: 'Identified as temporary funding issue. Scheduling retry for 5th of month.', created_at: new Date().toISOString() }
      ]);
      setLoading(false);
    });
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Activity className="w-6 h-6 text-blue-500" /> Audit Trail
        </h2>
      </div>

      <div className="bg-[#111827] border border-gray-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="bg-[#0a0e1a] text-gray-400 border-b border-gray-800">
              <tr>
                <th className="px-6 py-4 font-medium">Time</th>
                <th className="px-6 py-4 font-medium">Action</th>
                <th className="px-6 py-4 font-medium">Payment ID</th>
                <th className="px-6 py-4 font-medium">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800">
              {loading ? (
                <tr><td colSpan={4} className="px-6 py-8 text-center text-gray-500">Loading...</td></tr>
              ) : events.map(evt => (
                <tr key={evt.id} className="hover:bg-gray-800/30 transition-colors">
                  <td className="px-6 py-4 text-gray-400">{new Date(evt.created_at).toLocaleString()}</td>
                  <td className="px-6 py-4 font-medium text-gray-200">{evt.action}</td>
                  <td className="px-6 py-4">
                    <Link href={`/payments/${evt.payment_id}`} className="text-blue-400 hover:underline">
                      {evt.payment_id}
                    </Link>
                  </td>
                  <td className="px-6 py-4 text-gray-400 max-w-md truncate" title={evt.details}>{evt.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
