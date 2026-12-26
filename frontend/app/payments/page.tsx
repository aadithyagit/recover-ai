'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Payment } from '@/lib/types';
import Link from 'next/link';
import { Search, Eye } from 'lucide-react';

const formatCurrency = (val: number, currency: string = 'INR') =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency, maximumFractionDigits: 0 }).format(val);

export default function PaymentsPage() {
  const [payments, setPayments] = useState<Payment[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  useEffect(() => {
    let active = true;
    const params = new URLSearchParams({ per_page: '50' });
    if (search.trim()) params.set('search', search.trim());
    if (statusFilter) params.set('recovery_status', statusFilter);

    api
      .get(`/payments?${params.toString()}`)
      .then((res) => {
        if (!active) return;
        const data = res as { payments?: Payment[]; total?: number };
        setPayments(data.payments || []);
        setTotal(data.total ?? 0);
        setError(null);
      })
      .catch(() => {
        if (!active) return;
        setPayments([]);
        setError('Backend API unavailable. Start FastAPI on port 8000 to inspect live synthetic payments.');
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [search, statusFilter]);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'recovered':
        return 'text-emerald-400 bg-emerald-400/10 border-emerald-400/20';
      case 'in_progress':
        return 'text-blue-400 bg-blue-400/10 border-blue-400/20';
      case 'failed':
        return 'text-rose-400 bg-rose-400/10 border-rose-400/20';
      case 'escalated':
        return 'text-amber-400 bg-amber-400/10 border-amber-400/20';
      case 'stopped':
        return 'text-gray-300 bg-gray-700/40 border-gray-600/40';
      default:
        return 'text-gray-400 bg-gray-800 border-gray-700';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap justify-between items-center gap-2">
        <h2 className="text-2xl font-semibold text-white">Payments</h2>
        <span className="text-xs text-gray-400">
          {error ? 'Offline' : `${total} records (PII masked by default)`}
        </span>
      </div>

      {error && (
        <div className="p-4 rounded-xl border border-amber-700/50 bg-amber-950/30 text-amber-200 text-sm">{error}</div>
      )}

      <div className="bg-[#111827] border border-gray-800 rounded-xl p-4 flex flex-wrap gap-4">
        <div className="relative flex-1 min-w-[220px] max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500 w-4 h-4" />
          <input
            type="text"
            placeholder="Search by payment ID, customer name, or ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full bg-[#0a0e1a] border border-gray-700 rounded-lg pl-10 pr-4 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-500"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-4 py-2 bg-[#0a0e1a] border border-gray-700 rounded-lg text-sm text-gray-300 focus:outline-none focus:border-blue-500"
        >
          <option value="">All recovery statuses</option>
          <option value="pending">Pending</option>
          <option value="in_progress">In Progress</option>
          <option value="recovered">Recovered</option>
          <option value="escalated">Escalated</option>
          <option value="stopped">Stopped</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      <div className="bg-[#111827] border border-gray-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="bg-[#0a0e1a] text-gray-400 border-b border-gray-800">
              <tr>
                <th className="px-6 py-4 font-medium">Payment ID</th>
                <th className="px-6 py-4 font-medium">Customer</th>
                <th className="px-6 py-4 font-medium">Amount</th>
                <th className="px-6 py-4 font-medium">Failure Reason</th>
                <th className="px-6 py-4 font-medium">Recovery Status</th>
                <th className="px-6 py-4 font-medium">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center text-gray-500">
                    Loading...
                  </td>
                </tr>
              ) : payments.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-6 py-8 text-center text-gray-500">
                    {error ? 'No live data loaded.' : 'No payments match the current filter.'}
                  </td>
                </tr>
              ) : (
                payments.map((payment) => (
                  <tr key={payment.id} className="hover:bg-gray-800/30 transition-colors">
                    <td className="px-6 py-4 font-medium font-mono text-xs text-blue-400">
                      <Link href={`/payments/${payment.id}`}>{payment.id}</Link>
                    </td>
                    <td className="px-6 py-4 text-gray-300">{payment.customer_email || payment.customer_name || '—'}</td>
                    <td className="px-6 py-4 text-gray-200">{formatCurrency(payment.amount, payment.currency)}</td>
                    <td className="px-6 py-4 text-gray-400 capitalize">
                      {(payment.failure_reason || payment.failure_category || 'none').replaceAll('_', ' ')}
                    </td>
                    <td className="px-6 py-4">
                      <span className={`px-2.5 py-1 rounded-full text-xs border ${getStatusColor(payment.recovery_status)}`}>
                        {(payment.recovery_status || 'unknown').replaceAll('_', ' ').toUpperCase()}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <Link href={`/payments/${payment.id}`} className="text-gray-400 hover:text-white transition-colors" aria-label={`View ${payment.id}`}>
                        <Eye className="w-4 h-4" />
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
