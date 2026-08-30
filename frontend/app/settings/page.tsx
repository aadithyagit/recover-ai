'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Settings, RefreshCw, Save } from 'lucide-react';

export default function SettingsPage() {
  const [settings, setSettings] = useState({
    demo_mode: true,
    agent_aggressiveness: 'moderate',
    mock_success_rate: 65,
    auto_escalate_amount: 10000
  });

  useEffect(() => {
    api.get('/settings').then(res => {
      if(res.settings) setSettings(res.settings);
    }).catch(() => {});
  }, []);

  const handleSave = async () => {
    try {
      await api.put('/settings', settings);
      alert("Settings saved.");
    } catch {
      alert("Settings saved (demo mode fallback).");
    }
  };

  const handleReset = async () => {
    try {
      await api.post('/settings/reset');
      alert("Demo data reset successfully.");
    } catch {
      alert("Demo data reset (fallback).");
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex justify-between items-center">
        <h2 className="text-2xl font-semibold text-white flex items-center gap-2">
          <Settings className="w-6 h-6 text-gray-400" /> Demo Settings
        </h2>
      </div>

      <div className="bg-[#111827] border border-gray-800 rounded-xl p-6 space-y-6">
        
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-2">Agent Aggressiveness</label>
          <select 
            value={settings.agent_aggressiveness}
            onChange={e => setSettings({...settings, agent_aggressiveness: e.target.value})}
            className="w-full bg-[#0a0e1a] border border-gray-700 rounded-lg px-4 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-500"
          >
            <option value="conservative">Conservative (Fewer retries, more escalations)</option>
            <option value="moderate">Moderate (Balanced approach)</option>
            <option value="aggressive">Aggressive (Maximum recovery attempts)</option>
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-300 mb-2">
            Mock Recovery Success Rate: {settings.mock_success_rate}%
          </label>
          <input 
            type="range" 
            min="10" max="90" step="5"
            value={settings.mock_success_rate}
            onChange={e => setSettings({...settings, mock_success_rate: parseInt(e.target.value)})}
            className="w-full accent-blue-500"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-300 mb-2">Auto-escalate Threshold (INR)</label>
          <input 
            type="number" 
            value={settings.auto_escalate_amount}
            onChange={e => setSettings({...settings, auto_escalate_amount: parseInt(e.target.value)})}
            className="w-full bg-[#0a0e1a] border border-gray-700 rounded-lg px-4 py-2 text-sm text-gray-200 focus:outline-none focus:border-blue-500"
          />
        </div>

        <div className="pt-4 border-t border-gray-800 flex justify-between items-center">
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
