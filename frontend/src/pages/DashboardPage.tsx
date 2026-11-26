import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  Camera,
  Cpu,
  History,
  MessageSquare,
  Plus,
  Sparkles,
  Users,
  Video,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { profilesApi } from '../services/api';
import type { DashboardSummary } from '../types';

export const DashboardPage: React.FC = () => {
  const { activeProfile } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeProfile) {
      setLoading(false);
      return;
    }
    setLoading(true);
    profilesApi
      .dashboard(activeProfile.id)
      .then((data) => {
        setSummary(data);
        setError(null);
      })
      .catch(() => setError('Failed to load dashboard metrics.'))
      .finally(() => setLoading(false));
  }, [activeProfile?.id]);

  if (!activeProfile) {
    return (
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-8 text-center">
        <h1 className="text-xl font-bold">No Communication Profile Selected</h1>
        <p className="mt-2 text-slate-600 dark:text-slate-400">
          Create or select a communication profile to get started.
        </p>
        <Link
          to="/caregivers"
          className="mt-4 inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-teal-600 text-white font-semibold"
        >
          <Users className="w-4 h-4" /> Manage Profiles
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 dark:text-white">
            Overview — {activeProfile.display_name}
          </h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Preferred hand: <span className="capitalize font-medium">{activeProfile.preferred_hand}</span> · Language:{' '}
            <span className="uppercase font-medium">{activeProfile.preferred_language}</span>
          </p>
        </div>
        <Link
          to="/communicate"
          className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-teal-600 text-white font-semibold hover:bg-teal-700"
        >
          <Video className="w-5 h-5" /> Start Communication
        </Link>
      </div>

      {error && (
        <div role="alert" className="p-4 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm">
          {error}
        </div>
      )}

      {/* Metrics Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between text-slate-500 text-sm font-medium">
            <span>Trained Gestures</span>
            <Sparkles className="w-4 h-4 text-teal-600" />
          </div>
          <p className="mt-2 text-3xl font-bold">{loading ? '—' : summary?.gesture_count ?? 0}</p>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between text-slate-500 text-sm font-medium">
            <span>Active Model</span>
            <Cpu className="w-4 h-4 text-teal-600" />
          </div>
          <p className="mt-2 text-lg font-bold truncate">
            {loading ? '—' : summary?.active_model_version || 'No active model'}
          </p>
          <p className="text-xs text-slate-500 mt-1 capitalize">
            Training: {summary?.training_status || 'none'}
          </p>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between text-slate-500 text-sm font-medium">
            <span>Confirmed Phrases</span>
            <MessageSquare className="w-4 h-4 text-teal-600" />
          </div>
          <p className="mt-2 text-3xl font-bold">{loading ? '—' : summary?.total_communications ?? 0}</p>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <div className="flex items-center justify-between text-slate-500 text-sm font-medium">
            <span>Avg Inference Latency</span>
            <Activity className="w-4 h-4 text-teal-600" />
          </div>
          <p className="mt-2 text-3xl font-bold">
            {loading
              ? '—'
              : summary?.avg_latency_ms != null
              ? `${Math.round(summary.avg_latency_ms)} ms`
              : 'No data'}
          </p>
        </div>
      </div>

      {/* Last Recognized Phrase & Camera Status */}
      <div className="grid md:grid-cols-2 gap-4">
        <div className="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-200 dark:border-slate-800">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
            Last Recognized Phrase
          </h2>
          <p className="mt-3 text-2xl font-bold text-navy-900 dark:text-white">
            {summary?.last_recognized_phrase || 'No phrases spoken yet'}
          </p>
        </div>

        <div className="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
              Hardware Readiness
            </h2>
            <p className="mt-2 text-base font-medium">
              Browser MediaDevices:{' '}
              <span className="text-teal-600 font-semibold">
                {typeof navigator !== 'undefined' && navigator.mediaDevices ? 'Available' : 'Unavailable'}
              </span>
            </p>
            <p className="text-sm text-slate-500 mt-1">
              Quick communication buttons remain available even without a camera.
            </p>
          </div>
          <Camera className="w-10 h-10 text-teal-600 shrink-0" />
        </div>
      </div>

      {/* Quick Actions */}
      <div className="bg-white dark:bg-slate-900 p-6 rounded-xl border border-slate-200 dark:border-slate-800">
        <h2 className="text-lg font-bold mb-4">Quick Actions</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <Link
            to="/communicate"
            className="flex items-center gap-3 p-4 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-teal-500 hover:bg-teal-50/40 dark:hover:bg-teal-900/20 font-medium"
          >
            <Video className="w-5 h-5 text-teal-600" />
            <span>Start Communication</span>
          </Link>
          <Link
            to="/train"
            className="flex items-center gap-3 p-4 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-teal-500 hover:bg-teal-50/40 dark:hover:bg-teal-900/20 font-medium"
          >
            <Plus className="w-5 h-5 text-teal-600" />
            <span>Create New Gesture</span>
          </Link>
          <Link
            to="/train?step=train"
            className="flex items-center gap-3 p-4 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-teal-500 hover:bg-teal-50/40 dark:hover:bg-teal-900/20 font-medium"
          >
            <Cpu className="w-5 h-5 text-teal-600" />
            <span>Train Model</span>
          </Link>
          <Link
            to="/history"
            className="flex items-center gap-3 p-4 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-teal-500 hover:bg-teal-50/40 dark:hover:bg-teal-900/20 font-medium"
          >
            <History className="w-5 h-5 text-teal-600" />
            <span>View History</span>
          </Link>
          <Link
            to="/caregivers"
            className="flex items-center gap-3 p-4 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-teal-500 hover:bg-teal-50/40 dark:hover:bg-teal-900/20 font-medium"
          >
            <Users className="w-5 h-5 text-teal-600" />
            <span>Manage Profile</span>
          </Link>
        </div>
      </div>
    </div>
  );
};
