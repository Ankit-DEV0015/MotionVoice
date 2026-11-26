import React, { useEffect, useState } from 'react';
import { Save } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useAccessibility } from '../contexts/AccessibilityContext';
import { communicationApi } from '../services/api';
import type { RecognitionSettings } from '../types';

export const SettingsPage: React.FC = () => {
  const { activeProfile } = useAuth();
  const {
    darkMode,
    toggleDarkMode,
    highContrast,
    toggleHighContrast,
    reducedMotion,
    toggleReducedMotion,
    fontSize,
    setFontSize,
  } = useAccessibility();

  const [settings, setSettings] = useState<RecognitionSettings | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!activeProfile) return;
    communicationApi.getSettings(activeProfile.id).then(setSettings).catch(() => {});
  }, [activeProfile?.id]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProfile || !settings) return;
    const updated = await communicationApi.updateSettings(activeProfile.id, {
      confidence_threshold: settings.confidence_threshold,
      probability_margin: settings.probability_margin,
      stability_duration_ms: settings.stability_duration_ms,
      cooldown_ms: settings.cooldown_ms,
      smoothing_enabled: settings.smoothing_enabled,
      smoothing_alpha: settings.smoothing_alpha,
      confirmation_mode: settings.confirmation_mode,
      auto_speak: settings.auto_speak,
      voice_rate: settings.voice_rate,
      voice_volume: settings.voice_volume,
      voice_pitch: settings.voice_pitch,
    });
    setSettings(updated);
    setSavedMsg('Settings saved.');
    window.setTimeout(() => setSavedMsg(null), 2500);
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 dark:text-white">Settings</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
          Configure recognition intent thresholds, tremor smoothing, speech synthesis, and accessibility options.
        </p>
      </div>

      {/* Accessibility */}
      <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-4">
        <h2 className="text-lg font-bold">Accessibility Preferences</h2>
        <div className="grid sm:grid-cols-2 gap-4 text-sm">
          <label className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-700">
            <span>Dark Mode</span>
            <input type="checkbox" checked={darkMode} onChange={toggleDarkMode} />
          </label>
          <label className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-700">
            <span>High Contrast Mode</span>
            <input type="checkbox" checked={highContrast} onChange={toggleHighContrast} />
          </label>
          <label className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-700">
            <span>Reduced Motion</span>
            <input type="checkbox" checked={reducedMotion} onChange={toggleReducedMotion} />
          </label>
          <div className="flex items-center justify-between p-3 rounded-lg border border-slate-200 dark:border-slate-700">
            <span>Font Size</span>
            <select
              value={fontSize}
              onChange={(e) => setFontSize(e.target.value as 'normal' | 'large' | 'xl')}
              className="rounded border border-slate-300 dark:border-slate-700 bg-transparent px-2 py-1"
            >
              <option value="normal">Normal</option>
              <option value="large">Large</option>
              <option value="xl">Extra Large</option>
            </select>
          </div>
        </div>
      </div>

      {/* Recognition & Speech */}
      {settings && (
        <form
          onSubmit={handleSave}
          className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-5"
        >
          <h2 className="text-lg font-bold">Intent Recognition & Speech</h2>

          <div className="grid sm:grid-cols-2 gap-4 text-sm">
            <div>
              <label className="block font-medium mb-1">
                Confidence Threshold ({Math.round(settings.confidence_threshold * 100)}%)
              </label>
              <input
                type="range"
                min={0.5}
                max={0.99}
                step={0.01}
                value={settings.confidence_threshold}
                onChange={(e) =>
                  setSettings({ ...settings, confidence_threshold: Number(e.target.value) })
                }
                className="w-full"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">
                Probability Margin ({settings.probability_margin.toFixed(2)})
              </label>
              <input
                type="range"
                min={0.0}
                max={0.5}
                step={0.05}
                value={settings.probability_margin}
                onChange={(e) =>
                  setSettings({ ...settings, probability_margin: Number(e.target.value) })
                }
                className="w-full"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">
                Stability Duration ({settings.stability_duration_ms} ms)
              </label>
              <input
                type="range"
                min={200}
                max={2000}
                step={100}
                value={settings.stability_duration_ms}
                onChange={(e) =>
                  setSettings({ ...settings, stability_duration_ms: Number(e.target.value) })
                }
                className="w-full"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">Cooldown ({settings.cooldown_ms} ms)</label>
              <input
                type="range"
                min={500}
                max={5000}
                step={250}
                value={settings.cooldown_ms}
                onChange={(e) => setSettings({ ...settings, cooldown_ms: Number(e.target.value) })}
                className="w-full"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">Speech Rate ({settings.voice_rate.toFixed(1)}x)</label>
              <input
                type="range"
                min={0.5}
                max={2.0}
                step={0.1}
                value={settings.voice_rate}
                onChange={(e) => setSettings({ ...settings, voice_rate: Number(e.target.value) })}
                className="w-full"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">Speech Volume ({Math.round(settings.voice_volume * 100)}%)</label>
              <input
                type="range"
                min={0.0}
                max={1.0}
                step={0.05}
                value={settings.voice_volume}
                onChange={(e) => setSettings({ ...settings, voice_volume: Number(e.target.value) })}
                className="w-full"
              />
            </div>
          </div>

          <div className="flex flex-wrap gap-4 text-sm pt-2">
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={settings.smoothing_enabled}
                onChange={(e) => setSettings({ ...settings, smoothing_enabled: e.target.checked })}
              />
              Enable Landmark Smoothing
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={settings.confirmation_mode}
                onChange={(e) => setSettings({ ...settings, confirmation_mode: e.target.checked })}
              />
              Require Manual Confirmation
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="checkbox"
                checked={settings.auto_speak}
                onChange={(e) => setSettings({ ...settings, auto_speak: e.target.checked })}
              />
              Auto-Speak Confirmed Phrases
            </label>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="submit"
              className="px-5 py-2.5 rounded-xl bg-teal-600 text-white font-semibold flex items-center gap-2 hover:bg-teal-700"
            >
              <Save className="w-4 h-4" /> Save Settings
            </button>
            {savedMsg && <span className="text-sm text-teal-600 font-medium">{savedMsg}</span>}
          </div>
        </form>
      )}
    </div>
  );
};
