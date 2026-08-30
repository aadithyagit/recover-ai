'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid, Cell } from 'recharts';
import { CreditCard, AlertCircle, TrendingUp, ShieldAlert, PauseCircle, Activity, Bot, Play, IndianRupee, CheckCircle, Clock } from 'lucide-react';

const formatCurrency = (val: number) =>
  '₹' + new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(val);

export default function Dashboard() {
  const [metrics, setMetrics] = useState<any>(null);
  const [charts, setCharts] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [batchRunning, setBatchRunning] = useState(false);
  const [demoRunning, setDemoRunning] = useState(false);
  const [batchResult, setBatchResult] = useState<any>(null);

  const fetchData = () => {
    Promise.all([
      api.get('/dashboard/metrics').catch(() => null),
      api.get('/dashboard/charts').catch(() => null)
    ]).then(([mRes, cRes]) => {
      if (mRes) setMetrics(mRes);
      if (cRes) setCharts(cRes);
      setLoading(false);
    });
  };

  useEffect(() => { fetchData(); }, []);

  const runBatch = async () => {
    setBatchRunning(true);
    setBatchResult(null);
    try {
      const result = await api.post('/recovery/batch');
      setBatchResult(result);
      fetchData(); // Refresh metrics
    } catch (e) {
      setBatchResult({ error: 'Failed to run batch recovery' });
    }
    setBatchRunning(false);
  };

  const runDemo = async () => {
    setDemoRunning(true);
    try {
      await api.post('/recovery/demo');
      fetchData();
    } catch (e) { }
    setDemoRunning(false);
  };

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <div className="text-gray-400 flex items-center gap-3">
        <div className="animate-spin rounded-full h-5 w-5 border-2 border-blue-500 border-t-transparent"></div>
        Loading dashboard...
      </div>
    </div>
  );

  const m = metrics || {};
  const funnelData = charts?.funnel?.map((d: any) => ({ name: d.stage, value: d.count })) || [];
  const failureData = charts?.failure_types?.map((d: any) => ({ name: d.category, count: d.count, amount: d.amount })) || [];
  const performanceData = charts?.performance?.map((d: any) => ({ name: d.strategy, total: d.total, successful: d.successful, rate: d.success_rate })) || [];

  const FUNNEL_COLORS = ['#ef4444', '#f59e0b', '#3b82f6', '#10b981'];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div>
          <h2 className="text-2xl font-semibold text-white">Recovery Dashboard</h2>
          <p className="text-sm text-gray-500 mt-1">Real-time payment recovery analytics • Simulated Demo Mode</p>
        </div>
        <div className="flex gap-3">
          <button
            onClick={runBatch}
            disabled={batchRunning}
            className="bg-gray-800 hover:bg-gray-700 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-sm border border-gray-700 transition-all flex items-center gap-2"
          >
            {batchRunning ? (
              <><div className="animate-spin rounded-full h-4 w-4 border-2 border-white border-t-transparent"></div> Processing...</>
            ) : (
              <><Bot className="w-4 h-4" /> Run Recovery Agent</>
            )}
          </button>
          <button
            onClick={runDemo}
            disabled={demoRunning}
            className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white px-4 py-2 rounded-lg text-sm transition-all flex items-center gap-2"
          >
            {demoRunning ? (
              <><div className="animate-spin rounded-full h-4 w-4 border-2 border-white border-t-transparent"></div> Running...</>
            ) : (
              <><Play className="w-4 h-4" /> Run Investor Demo</>
            )}
          </button>
        </div>
      </div>

      {/* Batch Result Banner */}
      {batchResult && !batchResult.error && (
        <div className="bg-emerald-500/10 border border-emerald-500/30 rounded-xl p-4">
          <div className="flex items-center gap-2 text-emerald-400 font-medium mb-2">
            <CheckCircle className="w-5 h-5" /> Recovery Agent Complete
          </div>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4 text-sm">
            <div><span className="text-gray-400">Analyzed:</span> <span className="text-white font-medium">{batchResult.total_analyzed}</span></div>
            <div><span className="text-gray-400">Actioned:</span> <span className="text-white font-medium">{batchResult.actioned}</span></div>
            <div><span className="text-gray-400">Recovered:</span> <span className="text-emerald-400 font-medium">{formatCurrency(batchResult.recovered_amount)}</span></div>
            <div><span className="text-gray-400">Escalated:</span> <span className="text-amber-400 font-medium">{batchResult.escalated}</span></div>
            <div><span className="text-gray-400">Rate:</span> <span className="text-blue-400 font-medium">{batchResult.recovery_rate}%</span></div>
          </div>
        </div>
      )}

      {/* Stat Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard title="Total Payments" value={m.total_payments?.toLocaleString('en-IN') || '0'} icon={CreditCard} />
        <StatCard title="Failed Payments" value={m.failed_payments?.toLocaleString('en-IN') || '0'} icon={AlertCircle} color="text-rose-400" />
        <StatCard title="Revenue at Risk" value={formatCurrency(m.revenue_at_risk || 0)} icon={IndianRupee} color="text-amber-400" />
        <StatCard title="Revenue Recovered" value={formatCurrency(m.revenue_recovered || 0)} icon={TrendingUp} color="text-emerald-400" subtitle="Simulated" />
        <StatCard title="Recovery Rate" value={`${m.recovery_rate || 0}%`} icon={Activity} color="text-blue-400" />
        <StatCard title="Escalated" value={String(m.escalated_count || 0)} icon={ShieldAlert} color="text-amber-400" />
        <StatCard title="Stopped by Policy" value={String(m.stopped_count || 0)} icon={PauseCircle} color="text-gray-400" />
        <StatCard title="Audit Events" value={String(m.audit_events || 0)} icon={Clock} />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <ChartCard title="Recovery Funnel">
          {funnelData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={funnelData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" vertical={false} />
                <XAxis dataKey="name" stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                <YAxis stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                <Tooltip cursor={{ fill: '#1f2937' }} contentStyle={{ backgroundColor: '#111827', borderColor: '#374151', borderRadius: '8px', color: '#fff' }} />
                <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                  {funnelData.map((_: any, i: number) => (
                    <Cell key={i} fill={FUNNEL_COLORS[i % FUNNEL_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : <EmptyChart />}
        </ChartCard>

        <ChartCard title="Revenue by Failure Type">
          {failureData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={failureData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" horizontal={false} />
                <XAxis type="number" stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                <YAxis dataKey="name" type="category" stroke="#6b7280" fontSize={11} tickLine={false} axisLine={false} width={110} />
                <Tooltip cursor={{ fill: '#1f2937' }} contentStyle={{ backgroundColor: '#111827', borderColor: '#374151', borderRadius: '8px', color: '#fff' }}
                  formatter={(value: any, name: string) => [name === 'amount' ? formatCurrency(value) : value, name === 'amount' ? 'Amount' : 'Count']} />
                <Bar dataKey="count" fill="#f59e0b" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <EmptyChart />}
        </ChartCard>

        <ChartCard title="Recovery Performance">
          {performanceData.length > 0 ? (
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={performanceData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1f2937" vertical={false} />
                <XAxis dataKey="name" stroke="#6b7280" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="#6b7280" fontSize={12} tickLine={false} axisLine={false} />
                <Tooltip cursor={{ fill: '#1f2937' }} contentStyle={{ backgroundColor: '#111827', borderColor: '#374151', borderRadius: '8px', color: '#fff' }} />
                <Bar dataKey="total" fill="#6366f1" name="Total" radius={[6, 6, 0, 0]} />
                <Bar dataKey="successful" fill="#10b981" name="Recovered" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : <EmptyChart />}
        </ChartCard>
      </div>

      {/* Bottom Stats */}
      <div className="bg-[#111827] border border-gray-800 rounded-xl p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-3 w-3 rounded-full bg-emerald-500 animate-pulse"></div>
            <span className="text-sm text-gray-400">Agent Status: <span className="text-emerald-400 font-medium">ACTIVE</span></span>
          </div>
          <div className="flex gap-6 text-sm text-gray-400">
            <span>Policy Violations: <span className="text-white font-medium">{m.policy_violations || 0}</span></span>
            <span>Intervention Success: <span className="text-white font-medium">{m.intervention_success_rate || 0}%</span></span>
            <span>Escalation Rate: <span className="text-white font-medium">{m.escalation_rate || 0}%</span></span>
          </div>
        </div>
      </div>
    </div>
  );
}

function StatCard({ title, value, icon: Icon, color = "text-blue-400", subtitle }: { title: string, value: string, icon: any, color?: string, subtitle?: string }) {
  return (
    <div className="bg-[#111827] border border-gray-800 rounded-xl p-5 flex items-start justify-between hover:border-gray-700 transition-colors">
      <div>
        <p className="text-sm text-gray-400 mb-1">{title}</p>
        <p className="text-2xl font-bold text-white">{value}</p>
        {subtitle && <p className="text-xs text-gray-500 mt-1">{subtitle}</p>}
      </div>
      <div className={`p-2.5 rounded-lg bg-gray-800/60 ${color}`}>
        <Icon className="w-5 h-5" />
      </div>
    </div>
  );
}

function ChartCard({ title, children }: { title: string, children: React.ReactNode }) {
  return (
    <div className="bg-[#111827] border border-gray-800 rounded-xl p-5">
      <h3 className="text-sm font-medium text-gray-400 mb-4">{title}</h3>
      {children}
    </div>
  );
}

function EmptyChart() {
  return (
    <div className="flex items-center justify-center h-[250px] text-gray-500 text-sm">
      Run the Recovery Agent to see chart data
    </div>
  );
}
