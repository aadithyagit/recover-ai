'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Scale, Download } from 'lucide-react';

interface Discrepancy {
  type: string;
  severity: string;
  payment_id: string;
  detail: string;
}

interface ReconciliationReport {
  internal_records: number;
  gateway_records: number;
  total_discrepancies: number;
  counts_by_type: Record<string, number>;
  discrepancies: Discrepancy[];
  simulation_notice: string;
}

export default function ReconciliationPage() {
  const [report, setReport] = useState<ReconciliationReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get('/reconciliation')
      .then((res) => setReport(res))
      .catch(() => setError('Backend API unavailable. Start FastAPI on port 8000 to view reconciliation report.'));
  }, []);

  const exportUrl = `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api'}/reconciliation/export`;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Scale className="w-6 h-6 text-blue-500" /> Financial Reconciliation (Synthetic)
        </h2>
        <a
          href={exportUrl}
          className="inline-flex items-center gap-2 px-3 py-1.5 text-xs rounded-lg border border-blue-600/50 bg-blue-600/20 text-blue-200 hover:bg-blue-600/30"
        >
          <Download className="w-4 h-4" /> Export CSV
        </a>
      </div>

      {error && (
        <div className="p-4 rounded-xl border border-amber-700/50 bg-amber-950/30 text-amber-200 text-sm">{error}</div>
      )}

      {report && (
        <>
          <p className="text-xs text-gray-400">{report.simulation_notice}</p>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="bg-[#111827] border border-gray-800 rounded-xl p-4">
              <p className="text-xs text-gray-400">Internal Ledger Records</p>
              <p className="text-2xl font-semibold text-white mt-1">{report.internal_records}</p>
            </div>
            <div className="bg-[#111827] border border-gray-800 rounded-xl p-4">
              <p className="text-xs text-gray-400">Synthetic Gateway Events</p>
              <p className="text-2xl font-semibold text-white mt-1">{report.gateway_records}</p>
            </div>
            <div className="bg-[#111827] border border-gray-800 rounded-xl p-4">
              <p className="text-xs text-gray-400">Discrepancies Flagged</p>
              <p className="text-2xl font-semibold text-amber-300 mt-1">{report.total_discrepancies}</p>
            </div>
          </div>

          <div className="bg-[#111827] border border-gray-800 rounded-xl overflow-hidden">
            <table className="w-full text-left text-sm">
              <thead className="bg-[#0a0e1a] text-gray-400 border-b border-gray-800">
                <tr>
                  <th className="px-5 py-3">Type</th>
                  <th className="px-5 py-3">Severity</th>
                  <th className="px-5 py-3">Payment ID</th>
                  <th className="px-5 py-3">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-800">
                {report.discrepancies.slice(0, 50).map((d, idx) => (
                  <tr key={`${d.payment_id}-${idx}`} className="hover:bg-gray-800/30">
                    <td className="px-5 py-3 font-mono text-xs text-gray-200">{d.type}</td>
                    <td className="px-5 py-3 text-amber-300 uppercase text-xs">{d.severity}</td>
                    <td className="px-5 py-3 font-mono text-xs text-blue-400">{d.payment_id}</td>
                    <td className="px-5 py-3 text-gray-300">{d.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
