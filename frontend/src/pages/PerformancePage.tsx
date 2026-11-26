import React, { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts';
import { CheckCircle2, Trash2 } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { communicationApi, trainingApi } from '../services/api';
import type { AnalyticsData, ModelVersion } from '../types';

export const PerformancePage: React.FC = () => {
  const { activeProfile, refreshProfiles } = useAuth();
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);
  const [models, setModels] = useState<ModelVersion[]>([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    if (!activeProfile) return;
    setLoading(true);
    try {
      const [a, m] = await Promise.all([
        communicationApi.getAnalytics(activeProfile.id),
        trainingApi.listModels(activeProfile.id),
      ]);
      setAnalytics(a);
      setModels(m);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load().catch(() => setLoading(false));
  }, [activeProfile?.id]);

  const handleActivate = async (modelId: string) => {
    await trainingApi.activateModel(modelId);
    await load();
    await refreshProfiles();
  };

  const handleDeleteModel = async (modelId: string) => {
    await trainingApi.deleteModel(modelId);
    await load();
  };

  const activeModel = models.find((m) => m.is_active) || models[0] || null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 dark:text-white">
          Model Performance & Analytics
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
          Real-world communication metrics and validation performance from recorded sessions.
        </p>
      </div>

      {loading ? (
        <div className="p-8 bg-white dark:bg-slate-900 rounded-xl border text-center text-slate-500">
          Loading analytics...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
              <span className="text-xs font-semibold uppercase text-slate-500">Confirmed Phrases</span>
              <p className="mt-2 text-3xl font-bold">{analytics?.confirmed_communications ?? 0}</p>
              <span className="text-xs text-slate-500">
                Total events: {analytics?.total_communications ?? 0}
              </span>
            </div>
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
              <span className="text-xs font-semibold uppercase text-slate-500">Avg / p95 Latency</span>
              <p className="mt-2 text-2xl font-bold">
                {analytics?.avg_latency_ms != null ? `${Math.round(analytics.avg_latency_ms)} ms` : '—'}
              </p>
              <span className="text-xs text-slate-500">
                p95: {analytics?.p95_latency_ms != null ? `${Math.round(analytics.p95_latency_ms)} ms` : '—'}
              </span>
            </div>
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
              <span className="text-xs font-semibold uppercase text-slate-500">Avg Confidence</span>
              <p className="mt-2 text-3xl font-bold">
                {analytics?.avg_confidence != null ? `${Math.round(analytics.avg_confidence * 100)}%` : '—'}
              </p>
            </div>
            <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
              <span className="text-xs font-semibold uppercase text-slate-500">User Feedback</span>
              <p className="mt-2 text-sm font-semibold">
                Correct: {analytics?.feedback_summary.correct ?? 0} · Incorrect:{' '}
                {analytics?.feedback_summary.incorrect ?? 0} · Unintended:{' '}
                {analytics?.feedback_summary.unintended ?? 0}
              </p>
            </div>
          </div>

          {/* Most Used Phrases Chart */}
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800">
              <h2 className="text-base font-bold mb-4">Most Frequently Used Phrases</h2>
              {analytics && analytics.most_used_phrases.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics.most_used_phrases}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="phrase" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#0d9488" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-sm text-slate-500">No communication events recorded yet.</p>
              )}
            </div>

            <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800">
              <h2 className="text-base font-bold mb-4">Daily Communication Activity</h2>
              {analytics && analytics.daily_activity.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={analytics.daily_activity}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} />
                      <Tooltip />
                      <Bar dataKey="count" fill="#0284c7" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <p className="text-sm text-slate-500">No daily activity data yet.</p>
              )}
            </div>
          </div>

          {/* Model Versions & Rollback */}
          <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-4">
            <h2 className="text-lg font-bold">Model Versions & Evaluation Metrics</h2>
            {models.length === 0 ? (
              <p className="text-sm text-slate-500">No trained models available.</p>
            ) : (
              <div className="space-y-3">
                {models.map((m) => (
                  <div
                    key={m.id}
                    className="p-4 rounded-xl border border-slate-200 dark:border-slate-700 flex flex-wrap items-center justify-between gap-4"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-bold">{m.version}</span>
                        <span className="text-xs px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 uppercase">
                          {m.architecture}
                        </span>
                        {m.is_active && (
                          <span className="text-xs px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-semibold">
                            Active
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-500 mt-1">
                        Validation Acc:{' '}
                        {m.evaluation_metrics.val_accuracy != null
                          ? `${Math.round(m.evaluation_metrics.val_accuracy * 100)}%`
                          : '—'}{' '}
                        · Samples: {m.evaluation_metrics.num_train_samples ?? '—'} train /{' '}
                        {m.evaluation_metrics.num_val_samples ?? '—'} val
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      {!m.is_active && (
                        <>
                          <button
                            type="button"
                            onClick={() => handleActivate(m.id)}
                            className="px-3.5 py-2 rounded-lg bg-teal-600 text-white text-xs font-semibold flex items-center gap-1"
                          >
                            <CheckCircle2 className="w-4 h-4" /> Activate / Restore
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteModel(m.id)}
                            className="p-2 rounded-lg border border-red-200 text-red-600 hover:bg-red-50"
                            aria-label="Delete model"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {activeModel?.evaluation_metrics.confusion_matrix && (
              <div className="pt-4 border-t border-slate-200 dark:border-slate-800">
                <h3 className="text-sm font-bold mb-2">
                  Confusion Matrix ({activeModel.version})
                </h3>
                <div className="overflow-x-auto">
                  <table className="text-xs border-collapse">
                    <tbody>
                      {activeModel.evaluation_metrics.confusion_matrix.map((row, rIdx) => (
                        <tr key={rIdx}>
                          <td className="pr-3 py-1 font-semibold text-slate-500">
                            {activeModel.class_mapping[String(rIdx)] || rIdx}
                          </td>
                          {row.map((val, cIdx) => (
                            <td
                              key={cIdx}
                              className={`w-10 h-8 text-center border border-slate-200 dark:border-slate-700 ${
                                rIdx === cIdx ? 'bg-teal-50 dark:bg-teal-900/30 font-bold' : ''
                              }`}
                            >
                              {val}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};
