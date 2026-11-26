import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, Cpu, Edit3, Plus, Trash2, Volume2 } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { gesturesApi } from '../services/api';
import { useSpeechSynthesis } from '../hooks/useSpeechSynthesis';
import type { Gesture } from '../types';

export const GestureLibraryPage: React.FC = () => {
  const { activeProfile } = useAuth();
  const { speak } = useSpeechSynthesis();
  const [gestures, setGestures] = useState<Gesture[]>([]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editPhrase, setEditPhrase] = useState('');
  const [needsRetrain, setNeedsRetrain] = useState(false);

  const load = async () => {
    if (!activeProfile) return;
    const list = await gesturesApi.list(activeProfile.id);
    setGestures(list);
  };

  useEffect(() => {
    load().catch(() => {});
  }, [activeProfile?.id]);

  const handleSavePhrase = async (id: string) => {
    await gesturesApi.update(id, { phrase: editPhrase });
    setEditingId(null);
    // Editing only the mapped phrase does NOT require retraining
    await load();
  };

  const handleToggleEnabled = async (g: Gesture) => {
    await gesturesApi.update(g.id, { enabled: !g.enabled });
    setNeedsRetrain(true);
    await load();
  };

  const handleDelete = async (id: string) => {
    await gesturesApi.remove(id);
    setNeedsRetrain(true);
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 dark:text-white">Gesture Library</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Manage trained gestures and mapped phrases. Editing a phrase takes effect immediately without retraining.
          </p>
        </div>
        <Link
          to="/train"
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-teal-600 text-white font-semibold hover:bg-teal-700"
        >
          <Plus className="w-4 h-4" /> Add Gesture
        </Link>
      </div>

      {needsRetrain && (
        <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-medium">
            <AlertTriangle className="w-5 h-5 text-amber-600" />
            <span>Gesture classes were enabled, disabled, or deleted. Retrain your model to apply changes.</span>
          </div>
          <Link
            to="/train?step=train"
            className="px-4 py-2 rounded-lg bg-amber-600 text-white text-sm font-semibold hover:bg-amber-700 flex items-center gap-1.5"
          >
            <Cpu className="w-4 h-4" /> Retrain Model
          </Link>
        </div>
      )}

      {gestures.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-8 text-center">
          <p className="text-slate-600 dark:text-slate-400">No gestures defined yet.</p>
          <Link to="/train" className="mt-3 inline-block text-teal-600 font-semibold hover:underline">
            Create your first gesture →
          </Link>
        </div>
      ) : (
        <div className="grid gap-4">
          {gestures.map((g) => (
            <div
              key={g.id}
              className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 flex flex-wrap items-center justify-between gap-4"
            >
              <div className="space-y-1 flex-1 min-w-[220px]">
                <div className="flex items-center gap-2">
                  <h2 className="text-lg font-bold">{g.name}</h2>
                  <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 capitalize">
                    {g.gesture_type}
                  </span>
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full font-semibold ${
                      g.enabled ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200 text-slate-600'
                    }`}
                  >
                    {g.enabled ? 'Enabled' : 'Disabled'}
                  </span>
                </div>

                {editingId === g.id ? (
                  <div className="flex items-center gap-2 pt-1">
                    <input
                      type="text"
                      value={editPhrase}
                      onChange={(e) => setEditPhrase(e.target.value)}
                      className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <button
                      type="button"
                      onClick={() => handleSavePhrase(g.id)}
                      className="px-3 py-1.5 rounded-lg bg-teal-600 text-white text-sm font-semibold"
                    >
                      Save
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="px-3 py-1.5 rounded-lg border text-sm"
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <p className="text-slate-700 dark:text-slate-300 font-medium">&ldquo;{g.phrase}&rdquo;</p>
                )}

                <p className="text-xs text-slate-500">
                  {g.recording_count} recordings · Updated {new Date(g.updated_at).toLocaleDateString()}
                </p>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => speak(g.phrase)}
                  className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
                  aria-label={`Preview phrase for ${g.name}`}
                >
                  <Volume2 className="w-4 h-4 text-teal-600" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setEditingId(g.id);
                    setEditPhrase(g.phrase);
                  }}
                  className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
                  aria-label={`Edit phrase for ${g.name}`}
                >
                  <Edit3 className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  onClick={() => handleToggleEnabled(g)}
                  className="px-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-semibold"
                >
                  {g.enabled ? 'Disable' : 'Enable'}
                </button>
                <button
                  type="button"
                  onClick={() => handleDelete(g.id)}
                  className="p-2.5 rounded-lg border border-red-200 text-red-600 hover:bg-red-50"
                  aria-label={`Delete ${g.name}`}
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
