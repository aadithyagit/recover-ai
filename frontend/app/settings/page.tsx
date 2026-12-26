'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { DemoSettings } from '@/lib/types';
import { Settings, RefreshCw, Save } from 'lucide-react';

export default function SettingsPage() {
  const [settings, setSettings] = useState<DemoSettings>({
    demo_mode: true,
    retry_limit: 3,
    message_limit: 2,
    autonomous_amount_limit: 10000,
    retry_success_probability: 0.65,
    payment_link_success_probability: 0.55,
    reminder_success_probability: 0.35,
  });
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get('/settings')
      .then((res) => {
        setSettings(res as DemoSettings);
        setError(null);
      })
      .catch(() => {
        setError('Backend API unavailable. Start FastAPI on port 8000 to load and save settings.');
      });
  }, []);

  const handleSave = async () => {
    setStatusMessage(null);
    try {
      await api.put('/settings', settings);
      setStatusMessage('Settings validated and saved to backend database.');
      setError(null);
    } catch (err) {
      setError(`Failed to save settings: ${err instanceof Error ? err.message : 'backend error'}`);
    }
  };

  const handleReset = async () => {
    setStatusMessage(null);
    try {
      await api.post('/settings/reset');
      setStatusMessage('Synthetic demo database reset and re-seeded.');
      setError(null);
    } catch (err) {
      setError(`Failed to reset demo data: ${err instanceof Error ? err.message : 'backend error'}`);
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Settings className="w-6 h-6 text-gray-400" /> Demo & Guardrail Settings
        </h2>
      </div>

      {error && (
        <div className="p-4 rounded-xl border border-amber-700/50 bg-amber-950/30 text-amber-200 text-sm">{error}</div>
      )}
      {statusMessage && (
        <div className="p-3 rounded-lg border border-emerald-700/40 bg-emerald-950/30 text-emerald-200 text-sm">
          {statusMessage}
        </div>
      )}

      <div className="bg-[#111827] border border-gray-800 rounded-xl p-6 space-y-6">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">Max Retries (1–5)</label>
            <input
              type="number"
              min={1}
              max={5}
              value={settings.retry_limit}
              onChange={(e) => setSettings({ ...settings, retry_limit: Number(e.target.value) })}
              className="w-full bg-[#0a0e1a] border border-gray-700 rounded-lg px-4 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-500"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-2">Max Customer Messages (0–5)</label>
            <input
              type="number"
              min={0}
              max={5}
              value={settings.message_limit}
              onChange={(e) => setSettings({ ...settings, message_limit: Number(e.target.value) })}
              className="w-full bg-[#0a0e1a] border border-gray-700 rounded-lg px-4 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-500"
            />
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-300 mb-2">
            Simulated Retry Success Probability: {Math.round(settings.retry_success_probability * 100)}%
          </label>
          <input
            type="range"
            min={0.1}
            max={0.95}
            step={0.05}
            value={settings.retry_success_probability}
            onChange={(e) => setSettings({ ...settings, retry_success_probability: parseFloat(e.target.value) })}
            className="w-full accent-blue-500"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-300 mb-2">
            Autonomous Amount Threshold (INR)
          </label>
          <input
            type="number"
            min={500}
            max={100000}
            value={settings.autonomous_amount_limit}
            onChange={(e) => setSettings({ ...settings, autonomous_amount_limit: Number(e.target.value) })}
            className="w-full bg-[#0a0e1a] border border-gray-700 rounded-lg px-4 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-500"
          />
        </div>

        <div className="pt-4 border-t border-gray-800 flex flex-wrap justify-between items-center gap-3">
          <button
            onClick={handleReset}
            className="flex items-center gap-2 px-4 py-2 bg-rose-500/10 text-rose-400 hover:bg-rose-500/20 border border-rose-500/20 rounded-lg text-sm transition-colors"
          >
            <RefreshCw className="w-4 h-4" /> Reset Demo Data
          </button>

          <button
            onClick={handleSave}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-sm transition-colors"
          >
            <Save className="w-4 h-4" /> Save Settings
          </button>
        </div>
      </div>
    </div>
  );
}
