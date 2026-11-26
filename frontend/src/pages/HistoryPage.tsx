import React, { useEffect, useState } from 'react';
import { Check, AlertTriangle, X } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { communicationApi } from '../services/api';
import type { CommunicationEvent } from '../types';

export const HistoryPage: React.FC = () => {
  const { activeProfile } = useAuth();
  const [events, setEvents] = useState<CommunicationEvent[]>([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    if (!activeProfile) return;
    setLoading(true);
    try {
      const list = await communicationApi.list(activeProfile.id, 100, 0);
      setEvents(list);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load().catch(() => setLoading(false));
  }, [activeProfile?.id]);

  const handleFeedback = async (eventId: string, fb: 'correct' | 'incorrect' | 'unintended') => {
    await communicationApi.submitFeedback(eventId, { user_feedback: fb });
    setEvents((prev) =>
      prev.map((e) => (e.id === eventId ? { ...e, user_feedback: fb } : e))
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 dark:text-white">Communication History</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
          Review recognized and manual phrases, and mark recognition accuracy for continuous improvement.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-slate-500">Loading history...</div>
        ) : events.length === 0 ? (
          <div className="p-8 text-center text-slate-500">No communication events recorded yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Phrase</th>
                  <th className="px-4 py-3">Source</th>
                  <th className="px-4 py-3">Confidence</th>
                  <th className="px-4 py-3">Latency</th>
                  <th className="px-4 py-3">Time</th>
                  <th className="px-4 py-3">Feedback</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {events.map((ev) => (
                  <tr key={ev.id}>
                    <td className="px-4 py-3 font-semibold">{ev.spoken_phrase}</td>
                    <td className="px-4 py-3 capitalize">{ev.recognition_status}</td>
                    <td className="px-4 py-3">
                      {ev.confidence != null ? `${Math.round(ev.confidence * 100)}%` : '—'}
                    </td>
                    <td className="px-4 py-3">
                      {ev.inference_latency_ms != null ? `${ev.inference_latency_ms} ms` : '—'}
                    </td>
                    <td className="px-4 py-3 text-slate-500">
                      {new Date(ev.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => handleFeedback(ev.id, 'correct')}
                          className={`px-2 py-1 rounded text-xs font-medium border flex items-center gap-1 ${
                            ev.user_feedback === 'correct'
                              ? 'bg-emerald-100 border-emerald-400 text-emerald-800'
                              : 'border-slate-200 dark:border-slate-700'
                          }`}
                        >
                          <Check className="w-3 h-3" /> Correct
                        </button>
                        <button
                          type="button"
                          onClick={() => handleFeedback(ev.id, 'incorrect')}
                          className={`px-2 py-1 rounded text-xs font-medium border flex items-center gap-1 ${
                            ev.user_feedback === 'incorrect'
                              ? 'bg-red-100 border-red-400 text-red-800'
                              : 'border-slate-200 dark:border-slate-700'
                          }`}
                        >
                          <X className="w-3 h-3" /> Incorrect
                        </button>
                        <button
                          type="button"
                          onClick={() => handleFeedback(ev.id, 'unintended')}
                          className={`px-2 py-1 rounded text-xs font-medium border flex items-center gap-1 ${
                            ev.user_feedback === 'unintended'
                              ? 'bg-amber-100 border-amber-400 text-amber-800'
                              : 'border-slate-200 dark:border-slate-700'
                          }`}
                        >
                          <AlertTriangle className="w-3 h-3" /> Unintended
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
