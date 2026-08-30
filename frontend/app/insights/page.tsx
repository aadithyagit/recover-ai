'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Insight } from '@/lib/types';
import { Lightbulb, TrendingUp } from 'lucide-react';

export default function InsightsPage() {
  const [insights, setInsights] = useState<Insight[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.get('/dashboard/insights').then(res => {
      setInsights(res.items || []);
      setLoading(false);
    }).catch(() => {
      // Fallback
      setInsights([
        { id: 'INS-1', title: 'Optimal Retry Window Discovered', description: 'Payments retried between 5 PM - 7 PM on Fridays have a 24% higher success rate.', impact: 'High', created_at: new Date().toISOString() },
        { id: 'INS-2', title: 'Recurring Issuer Decline', description: 'Bank XYZ is falsely declining recurring subscriptions as fraud. Recommend routing through alternate gateway.', impact: 'Critical', created_at: new Date().toISOString() }
      ]);
      setLoading(false);
    });
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Lightbulb className="w-6 h-6 text-yellow-500" /> AI Insights
        </h2>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {loading ? (
          <div className="text-gray-500 col-span-2">Loading insights...</div>
        ) : insights.map(insight => (
          <div key={insight.id} className="bg-[#111827] border border-gray-800 rounded-xl p-6 relative overflow-hidden group">
            <div className="absolute top-0 right-0 p-6 opacity-5 transform translate-x-4 -translate-y-4 group-hover:scale-110 transition-transform">
              <Lightbulb className="w-24 h-24" />
            </div>
            <div className="relative z-10">
              <div className="flex justify-between items-start mb-4">
                <h3 className="text-lg font-medium text-white">{insight.title}</h3>
                <span className={`px-2.5 py-1 rounded-full text-xs border ${
                  insight.impact === 'Critical' ? 'text-rose-400 bg-rose-400/10 border-rose-400/20' :
                  insight.impact === 'High' ? 'text-amber-400 bg-amber-400/10 border-amber-400/20' :
                  'text-blue-400 bg-blue-400/10 border-blue-400/20'
                }`}>
                  {insight.impact.toUpperCase()} IMPACT
                </span>
              </div>
              <p className="text-sm text-gray-400 mb-6 leading-relaxed">{insight.description}</p>
              <button className="flex items-center gap-2 text-sm text-blue-400 hover:text-blue-300 transition-colors">
                <TrendingUp className="w-4 h-4" /> Apply Recommendation
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
