import React, { useEffect, useState } from 'react';
import { Download, Plus, Trash2, UserPlus } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { caregiversApi, gesturesApi, profilesApi } from '../services/api';

export const CaregiversPage: React.FC = () => {
  const { profiles, activeProfile, setActiveProfile, refreshProfiles } = useAuth();
  const [newName, setNewName] = useState('');
  const [newLang, setNewLang] = useState('en');
  const [newHand, setNewHand] = useState<'left' | 'right' | 'both'>('right');
  const [caregiverEmail, setCaregiverEmail] = useState('');
  const [caregivers, setCaregivers] = useState<
    Array<{ id: string; caregiver_name: string; caregiver_email: string; permission_level: string; status: string }>
  >([]);
  const [msg, setMsg] = useState<string | null>(null);

  const loadCaregivers = async () => {
    if (!activeProfile) return;
    try {
      const list = await caregiversApi.list(activeProfile.id);
      setCaregivers(list);
    } catch {
      setCaregivers([]);
    }
  };

  useEffect(() => {
    loadCaregivers();
  }, [activeProfile?.id]);

  const handleCreateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    const p = await profilesApi.create({
      display_name: newName,
      preferred_language: newLang,
      preferred_hand: newHand,
    });
    setNewName('');
    await refreshProfiles();
    setActiveProfile(p);
  };

  const handleGrantCaregiver = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProfile) return;
    setMsg(null);
    try {
      await caregiversApi.grant(activeProfile.id, {
        caregiver_email: caregiverEmail,
        permission_level: 'write',
      });
      setCaregiverEmail('');
      await loadCaregivers();
      setMsg('Caregiver access granted.');
    } catch (err: unknown) {
      const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setMsg(detail || 'Failed to grant caregiver access.');
    }
  };

  const handleExportDataset = async () => {
    if (!activeProfile) return;
    const data = await gesturesApi.exportDataset(activeProfile.id);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `motionvoice_${activeProfile.display_name}_dataset.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDeleteProfile = async (id: string) => {
    await profilesApi.remove(id);
    await refreshProfiles();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 dark:text-white">
          Communication Profiles & Caregivers
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
          Manage isolated user profiles, authorize caregivers, or export personal landmark datasets.
        </p>
      </div>

      {/* Create Profile */}
      <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 max-w-2xl">
        <h2 className="text-lg font-bold mb-4">Create Communication Profile</h2>
        <form onSubmit={handleCreateProfile} className="grid sm:grid-cols-3 gap-3">
          <input
            type="text"
            required
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Profile name"
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          />
          <select
            value={newLang}
            onChange={(e) => setNewLang(e.target.value)}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          >
            <option value="en">English (en)</option>
            <option value="hi">Hindi (hi)</option>
            <option value="kn">Kannada (kn)</option>
            <option value="te">Telugu (te)</option>
          </select>
          <select
            value={newHand}
            onChange={(e) => setNewHand(e.target.value as 'left' | 'right' | 'both')}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
          >
            <option value="right">Right hand</option>
            <option value="left">Left hand</option>
            <option value="both">Both hands</option>
          </select>
          <button
            type="submit"
            className="sm:col-span-3 justify-self-start px-5 py-2.5 rounded-xl bg-teal-600 text-white font-semibold text-sm flex items-center gap-2"
          >
            <Plus className="w-4 h-4" /> Create Profile
          </button>
        </form>
      </div>

      {/* Profiles List */}
      <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold">Your Profiles</h2>
          {activeProfile && (
            <button
              type="button"
              onClick={handleExportDataset}
              className="px-3.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-semibold flex items-center gap-1.5"
            >
              <Download className="w-4 h-4" /> Export Active Dataset
            </button>
          )}
        </div>
        {profiles.map((p) => (
          <div
            key={p.id}
            className="p-4 rounded-xl border border-slate-200 dark:border-slate-700 flex flex-wrap items-center justify-between gap-3"
          >
            <div>
              <p className="font-bold">
                {p.display_name}{' '}
                {activeProfile?.id === p.id && (
                  <span className="text-xs ml-2 px-2 py-0.5 rounded bg-teal-100 text-teal-800">Active</span>
                )}
              </p>
              <p className="text-xs text-slate-500">
                Hand: {p.preferred_hand} · Language: {p.preferred_language} · Gestures: {p.gesture_count}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {activeProfile?.id !== p.id && (
                <button
                  type="button"
                  onClick={() => setActiveProfile(p)}
                  className="px-3 py-1.5 rounded-lg border text-xs font-semibold"
                >
                  Select
                </button>
              )}
              <button
                type="button"
                onClick={() => handleDeleteProfile(p.id)}
                className="p-2 rounded-lg border border-red-200 text-red-600 hover:bg-red-50"
                aria-label={`Delete ${p.display_name}`}
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Caregiver Permissions */}
      {activeProfile && (
        <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-4 max-w-2xl">
          <h2 className="text-lg font-bold">Authorized Caregivers for {activeProfile.display_name}</h2>
          <form onSubmit={handleGrantCaregiver} className="flex gap-2">
            <input
              type="email"
              required
              value={caregiverEmail}
              onChange={(e) => setCaregiverEmail(e.target.value)}
              placeholder="Caregiver registered email"
              className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-semibold flex items-center gap-1.5"
            >
              <UserPlus className="w-4 h-4" /> Grant Access
            </button>
          </form>
          {msg && <p className="text-sm text-teal-700 dark:text-teal-400">{msg}</p>}

          {caregivers.length === 0 ? (
            <p className="text-sm text-slate-500">No caregivers authorized for this profile.</p>
          ) : (
            <ul className="space-y-2">
              {caregivers.map((c) => (
                <li
                  key={c.id}
                  className="flex items-center justify-between p-3 rounded-lg bg-slate-50 dark:bg-slate-800 text-sm"
                >
                  <span>
                    <strong>{c.caregiver_name}</strong> ({c.caregiver_email})
                  </span>
                  <button
                    type="button"
                    onClick={async () => {
                      await caregiversApi.revoke(c.id);
                      await loadCaregivers();
                    }}
                    className="text-xs text-red-600 font-semibold hover:underline"
                  >
                    Revoke
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
};
