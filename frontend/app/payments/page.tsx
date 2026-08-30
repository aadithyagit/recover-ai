'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Payment } from '@/lib/types';
import Link from 'next/link';
import { Search, Filter, Eye } from 'lucide-react';

const formatCurrency = (val: number, currency: string = 'INR') => 
  new Intl.NumberFormat('en-IN', { style: 'currency', currency, maximumFractionDigits: 0 }).format(val);

export default function PaymentsPage() {
  const [payments, setPayments] = useState<Payment[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');

  useEffect(() => {
    api.get('/payments').then(res => {
      setPayments(res.items || []);
      setLoading(false);
    }).catch(() => {
      // Fallback for demo
      setPayments([
        { id: 'PAY-1001', amount: 5000, currency: 'INR', status: 'failed', recovery_status: 'in_progress', customer_email: 'user1@example.com', failure_reason: 'insufficient_funds', created_at: new Date().toISOString(), updated_at: new Date().toISOString() },
        { id: 'PAY-1002', amount: 12000, currency: 'INR', status: 'failed', recovery_status: 'recovered', customer_email: 'user2@example.com', failure_reason: 'card_expired', created_at: new Date().toISOString(), updated_at: new Date().toISOString() }
      ]);
      setLoading(false);
    });
  }, []);

  const getStatusColor = (status: string) => {
    switch(status) {
      case 'recovered': return 'text-emerald-400 bg-emerald-400/10 border-emerald-400/20';
      case 'in_progress': return 'text-blue-400 bg-blue-400/10 border-blue-400/20';
      case 'failed': return 'text-rose-400 bg-rose-400/10 border-rose-400/20';
      case 'escalated': return 'text-amber-400 bg-amber-400/10 border-amber-400/20';
      default: return 'text-gray-400 bg-gray-800 border-gray-700';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-semibold text-white">Payments</h2>
      </div>

      <div className="bg-[#111827] border border-gray-800 rounded-xl p-4 flex gap-4">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500 w-4 h-4" />
          <input 
            type="text" 
            placeholder="Search payments by ID or email..." 
            value={search}
            onChange={e => setSearch(e.target.value)}
            className="w-full bg-[#0a0e1a] border border-gray-700 rounded-lg pl-10 pr-4 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-500"
          />
        </div>
        <button className="flex items-center gap-2 px-4 py-2 bg-[#0a0e1a] border border-gray-700 rounded-lg text-sm text-gray-300 hover:text-white hover:border-gray-600 transition-colors">
          <Filter className="w-4 h-4" /> Filters
        </button>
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
                <tr><td colSpan={6} className="px-6 py-8 text-center text-gray-500">Loading...</td></tr>
              ) : payments.map(payment => (
                <tr key={payment.id} className="hover:bg-gray-800/30 transition-colors">
                  <td className="px-6 py-4 font-medium text-blue-400">
                    <Link href={`/payments/${payment.id}`}>{payment.id}</Link>
                  </td>
                  <td className="px-6 py-4 text-gray-300">{payment.customer_email}</td>
                  <td className="px-6 py-4 text-gray-200">{formatCurrency(payment.amount, payment.currency)}</td>
                  <td className="px-6 py-4 text-gray-400 capitalize">{payment.failure_reason.replace('_', ' ')}</td>
                  <td className="px-6 py-4">
                    <span className={`px-2.5 py-1 rounded-full text-xs border ${getStatusColor(payment.recovery_status)}`}>
                      {payment.recovery_status.replace('_', ' ').toUpperCase()}
                    </span>
                  </td>
                  <td className="px-6 py-4">
                    <Link href={`/payments/${payment.id}`} className="text-gray-400 hover:text-white transition-colors">
                      <Eye className="w-4 h-4" />
                    </Link>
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
