'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Insight } from '@/lib/types';
import { Lightbulb } from 'lucide-react';

export default function InsightsPage() {
  const [insights, setInsights] = useState<Insight[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get('/dashboard/insights')
      .then((res) => {
        const data = res as { insights?: Insight[] };
        setInsights(data.insights || []);
        setError(null);
      })
      .catch(() => {
        setInsights([]);
        setError('Backend API unavailable. Start FastAPI on port 8000 to compute live recovery insights.');
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Lightbulb className="w-6 h-6 text-yellow-500" /> AI Insights (Computed from Synthetic Data)
        </h2>
      </div>

      {error && (
        <div className="p-4 rounded-xl border border-amber-700/50 bg-amber-950/30 text-amber-200 text-sm">{error}</div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {loading ? (
          <div className="text-gray-500 col-span-2">Loading insights...</div>
        ) : insights.length === 0 ? (
          <div className="text-gray-500 col-span-2">{error ? 'No insights loaded.' : 'Run recovery batch to populate insights.'}</div>
        ) : (
          insights.map((insight, idx) => (
            <div key={`${insight.title}-${idx}`} className="bg-[#111827] border border-gray-800 rounded-xl p-6">
              <div className="flex justify-between items-start gap-3 mb-3">
                <h3 className="text-lg font-medium text-white">{insight.title}</h3>
                <span
                  className={`px-2.5 py-1 rounded-full text-xs border whitespace-nowrap ${
                    insight.type === 'warning'
                      ? 'text-amber-400 bg-amber-400/10 border-amber-400/20'
                      : insight.type === 'success'
                      ? 'text-emerald-400 bg-emerald-400/10 border-emerald-400/20'
                      : 'text-blue-400 bg-blue-400/10 border-blue-400/20'
                  }`}
                >
                  {insight.metric}
                </span>
              </div>
              <p className="text-sm text-gray-400 leading-relaxed">{insight.description}</p>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
