import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  CheckCircle2,
  Circle,
  Cpu,
  Play,
  Plus,
  RefreshCw,
  ShieldAlert,
  Square,
  Trash2,
  Video,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { gesturesApi, trainingApi, WS_BASE_URL } from '../services/api';
import { WebcamOverlay } from '../components/WebcamOverlay';
import type { DatasetQuality, Gesture, HandLandmark, ModelVersion, TrainingJob } from '../types';

const STEPS = [
  '1. Define Gesture',
  '2. Record Examples',
  '3. Validate Dataset',
  '4. Train Model',
  '5. Test & Calibrate',
  '6. Activate Model',
];

export const TrainingStudioPage: React.FC = () => {
  const { activeProfile, token, refreshProfiles } = useAuth();
  const [step, setStep] = useState(0);
  const [gestures, setGestures] = useState<Gesture[]>([]);
  const [selectedGestureId, setSelectedGestureId] = useState<string>('');
  const [isNeutralMode, setIsNeutralMode] = useState(false);

  // Step 1 form
  const [name, setName] = useState('');
  const [phrase, setPhrase] = useState('');
  const [description, setDescription] = useState('');
  const [gestureType, setGestureType] = useState<'static' | 'dynamic'>('static');
  const [category, setCategory] = useState('general');
  const [requiresConfirmation, setRequiresConfirmation] = useState(false);
  const [creating, setCreating] = useState(false);

  // Step 2 recording
  const [cameraOn, setCameraOn] = useState(false);
  const [landmarks, setLandmarks] = useState<HandLandmark[] | null>(null);
  const [trackingStatus, setTrackingStatus] = useState('no_hand');
  const [countdown, setCountdown] = useState<number | null>(null);
  const [recording, setRecording] = useState(false);
  const [recordedFrames, setRecordedFrames] = useState<Array<Record<string, unknown>>>([]);
  const [timestamps, setTimestamps] = useState<number[]>([]);
  const [lastSampleMsg, setLastSampleMsg] = useState<string | null>(null);

  // Step 3 quality
  const [quality, setQuality] = useState<DatasetQuality | null>(null);

  // Step 4 training
  const [architecture, setArchitecture] = useState<'gru' | 'random_forest'>('gru');
  const [epochs, setEpochs] = useState(40);
  const [activeJob, setActiveJob] = useState<TrainingJob | null>(null);
  const [trainError, setTrainError] = useState<string | null>(null);

  // Step 5 & 6 models
  const [models, setModels] = useState<ModelVersion[]>([]);

  const wsRef = useRef<WebSocket | null>(null);
  const recordingRef = useRef(false);
  const framesBufferRef = useRef<Array<Record<string, unknown>>>([]);
  const timestampsBufferRef = useRef<number[]>([]);
  const recordStartRef = useRef<number>(0);

  const loadGestures = useCallback(async () => {
    if (!activeProfile) return;
    const list = await gesturesApi.list(activeProfile.id);
    setGestures(list);
    if (!selectedGestureId && list.length > 0) {
      setSelectedGestureId(list[0].id);
    }
  }, [activeProfile?.id, selectedGestureId]);

  const loadQuality = useCallback(async () => {
    if (!activeProfile) return;
    const q = await gesturesApi.datasetQuality(activeProfile.id);
    setQuality(q);
  }, [activeProfile?.id]);

  const loadModels = useCallback(async () => {
    if (!activeProfile) return;
    const m = await trainingApi.listModels(activeProfile.id);
    setModels(m);
  }, [activeProfile?.id]);

  useEffect(() => {
    loadGestures().catch(() => {});
    loadQuality().catch(() => {});
    loadModels().catch(() => {});
  }, [activeProfile?.id]);

  // Landmark extraction WebSocket during Step 2
  useEffect(() => {
    if (!cameraOn || !token) {
      wsRef.current?.close();
      wsRef.current = null;
      return;
    }
    const ws = new WebSocket(`${WS_BASE_URL}/ws/v1/landmarks?token=${encodeURIComponent(token)}`);
    wsRef.current = ws;
    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.type === 'landmarks') {
          setTrackingStatus(msg.tracking_status || 'no_hand');
          const hand = msg.landmarks?.[0] || null;
          setLandmarks(hand);
          if (recordingRef.current) {
            framesBufferRef.current.push({ landmarks: hand || [], timestamp: msg.timestamp });
            timestampsBufferRef.current.push(msg.timestamp);
          }
        }
      } catch {
        // ignore
      }
    };
    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [cameraOn, token]);

  const handleFrame = useCallback((b64: string) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ type: 'frame', frame_data: b64, frame_id: String(Date.now()) }));
  }, []);

  const handleCreateGesture = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProfile) return;
    setCreating(true);
    try {
      const created = await gesturesApi.create(activeProfile.id, {
        name,
        phrase,
        description: description || undefined,
        gesture_type: gestureType,
        category,
        preferred_hand: activeProfile.preferred_hand,
        requires_confirmation: requiresConfirmation,
      });
      setName('');
      setPhrase('');
      setDescription('');
      await loadGestures();
      setSelectedGestureId(created.id);
      setStep(1);
    } finally {
      setCreating(false);
    }
  };

  const startRecordingSample = () => {
    if (!selectedGestureId && !isNeutralMode) return;
    if (!selectedGestureId && gestures.length === 0) return;
    setLastSampleMsg(null);
    setCountdown(2);
    const cdTimer = window.setInterval(() => {
      setCountdown((prev) => {
        if (prev === null || prev <= 1) {
          window.clearInterval(cdTimer);
          beginCapture();
          return null;
        }
        return prev - 1;
      });
    }, 800);
  };

  const beginCapture = () => {
    framesBufferRef.current = [];
    timestampsBufferRef.current = [];
    recordStartRef.current = Date.now();
    recordingRef.current = true;
    setRecording(true);

    // Record for 2.2 seconds
    window.setTimeout(async () => {
      recordingRef.current = false;
      setRecording(false);
      const frames = framesBufferRef.current;
      const ts = timestampsBufferRef.current;
      const durationMs = Date.now() - recordStartRef.current;
      setRecordedFrames(frames);
      setTimestamps(ts);

      const targetGestureId = selectedGestureId || gestures[0]?.id;
      if (!targetGestureId || frames.length === 0) {
        setLastSampleMsg('No frames captured. Ensure camera is on and connected.');
        return;
      }

      try {
        await gesturesApi.uploadRecording(targetGestureId, {
          session_id: `session_${Date.now()}`,
          landmark_sequence: frames,
          frame_timestamps: ts,
          handedness: activeProfile?.preferred_hand || 'right',
          is_neutral: isNeutralMode,
          duration_ms: durationMs,
        });
        setLastSampleMsg(
          `Saved ${isNeutralMode ? 'neutral' : 'gesture'} sample (${frames.length} frames).`
        );
        await loadGestures();
        await loadQuality();
      } catch {
        setLastSampleMsg('Failed to save recording.');
      }
    }, 2200);
  };

  // Poll training job
  useEffect(() => {
    if (!activeJob || (activeJob.status !== 'pending' && activeJob.status !== 'running')) return;
    const timer = window.setInterval(async () => {
      try {
        const updated = await trainingApi.getJob(activeJob.id);
        setActiveJob(updated);
        if (updated.status === 'completed') {
          await loadModels();
          setStep(4);
        }
      } catch {
        // ignore
      }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [activeJob?.id, activeJob?.status]);

  const handleStartTraining = async () => {
    if (!activeProfile) return;
    setTrainError(null);
    try {
      const job = await trainingApi.start(activeProfile.id, {
        architecture,
        epochs,
        batch_size: 16,
        learning_rate: 0.001,
      });
      setActiveJob(job);
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setTrainError(msg || 'Failed to start training.');
    }
  };

  const handleActivateModel = async (modelId: string) => {
    await trainingApi.activateModel(modelId);
    await loadModels();
    await refreshProfiles();
  };

  if (!activeProfile) {
    return <div className="p-6 bg-white rounded-xl border">Select or create a profile first.</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 dark:text-white">
          Personalized Gesture Training Studio
        </h1>
        <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
          Define gestures comfortable for your range of motion, record 20–30 samples per gesture, and train a personal model.
        </p>
      </div>

      {/* Stepper */}
      <div className="flex flex-wrap gap-2">
        {STEPS.map((label, idx) => (
          <button
            key={label}
            type="button"
            onClick={() => setStep(idx)}
            className={`px-3.5 py-2 rounded-lg text-xs sm:text-sm font-semibold border transition-colors ${
              step === idx
                ? 'bg-teal-600 text-white border-teal-600'
                : 'bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-50'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Step 1: Define */}
      {step === 0 && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 max-w-2xl">
          <h2 className="text-lg font-bold mb-4">Define a Personalized Gesture</h2>
          <form onSubmit={handleCreateGesture} className="space-y-4">
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium mb-1">Gesture Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g., Gentle Wave"
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Type</label>
                <select
                  value={gestureType}
                  onChange={(e) => setGestureType(e.target.value as 'static' | 'dynamic')}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2"
                >
                  <option value="static">Static (held posture)</option>
                  <option value="dynamic">Dynamic (movement)</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Spoken Phrase</label>
              <input
                type="text"
                required
                value={phrase}
                onChange={(e) => setPhrase(e.target.value)}
                placeholder="e.g., I would like some water please."
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2"
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Description (optional)</label>
              <textarea
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Notes on how the gesture is performed"
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2"
              />
            </div>
            <div className="flex items-center justify-between pt-2">
              <label className="inline-flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={requiresConfirmation}
                  onChange={(e) => setRequiresConfirmation(e.target.checked)}
                />
                Require manual confirmation before speaking
              </label>
              <button
                type="submit"
                disabled={creating}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-teal-600 text-white font-semibold hover:bg-teal-700"
              >
                <Plus className="w-4 h-4" /> {creating ? 'Saving...' : 'Create & Record'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Step 2: Record */}
      {step === 1 && (
        <div className="grid lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-4">
            <WebcamOverlay
              active={cameraOn}
              fps={12}
              landmarks={landmarks}
              trackingStatus={trackingStatus}
              onFrame={handleFrame}
            />
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => setCameraOn((v) => !v)}
                className="px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 font-semibold flex items-center gap-2"
              >
                <Video className="w-4 h-4" />
                {cameraOn ? 'Turn Off Camera' : 'Turn On Camera'}
              </button>
              <button
                type="button"
                disabled={!cameraOn || recording || countdown !== null || gestures.length === 0}
                onClick={startRecordingSample}
                className="px-5 py-2.5 rounded-xl bg-teal-600 text-white font-semibold hover:bg-teal-700 disabled:opacity-50 flex items-center gap-2"
              >
                {recording ? <Square className="w-4 h-4" /> : <Play className="w-4 h-4" />}
                {countdown !== null
                  ? `Starting in ${countdown}...`
                  : recording
                  ? 'Recording (2.2s)...'
                  : isNeutralMode
                  ? 'Record Neutral Movement'
                  : 'Record Gesture Sample'}
              </button>
            </div>
            {lastSampleMsg && (
              <p className="text-sm font-medium text-teal-700 dark:text-teal-400">{lastSampleMsg}</p>
            )}
          </div>

          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 space-y-4">
            <h2 className="font-bold text-base">Recording Target</h2>
            <label className="flex items-center gap-2 p-3 rounded-lg bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-sm font-medium cursor-pointer">
              <input
                type="checkbox"
                checked={isNeutralMode}
                onChange={(e) => setIsNeutralMode(e.target.checked)}
              />
              Record Neutral / Resting Movements
            </label>

            {!isNeutralMode && (
              <div>
                <label className="block text-xs font-semibold uppercase text-slate-500 mb-1.5">
                  Select Gesture
                </label>
                <select
                  value={selectedGestureId}
                  onChange={(e) => setSelectedGestureId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2 text-sm"
                >
                  {gestures.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name} ({g.recording_count} samples)
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="text-xs text-slate-500 space-y-1.5 pt-2 border-t border-slate-200 dark:border-slate-800">
              <p className="font-semibold text-slate-700 dark:text-slate-300">Tips for Best Accuracy:</p>
              <p>• Record 20–30 independent samples per gesture.</p>
              <p>• Vary hand distance, position, and speed naturally.</p>
              <p>• Record 10+ neutral resting/repositioning samples.</p>
            </div>
          </div>
        </div>
      )}

      {/* Step 3: Validate */}
      {step === 2 && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold">Dataset Quality Check</h2>
            <button
              type="button"
              onClick={() => loadQuality()}
              className="px-3 py-1.5 rounded-lg border text-sm font-medium flex items-center gap-1.5"
            >
              <RefreshCw className="w-4 h-4" /> Refresh
            </button>
          </div>
          {quality && (
            <div className="space-y-4">
              <div className="grid sm:grid-cols-3 gap-4">
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800">
                  <span className="text-xs text-slate-500">Total Gesture Samples</span>
                  <p className="text-2xl font-bold">{quality.total_recordings}</p>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800">
                  <span className="text-xs text-slate-500">Neutral Samples</span>
                  <p className="text-2xl font-bold">{quality.neutral_count}</p>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800">
                  <span className="text-xs text-slate-500">Tracking Loss</span>
                  <p className="text-2xl font-bold">{Math.round(quality.missing_landmark_ratio * 100)}%</p>
                </div>
              </div>

              {quality.errors.map((err, i) => (
                <div key={i} className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
                  {err}
                </div>
              ))}
              {quality.warnings.map((w, i) => (
                <div key={i} className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 text-sm">
                  {w}
                </div>
              ))}
              {quality.is_sufficient && (
                <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm font-medium">
                  Dataset meets minimum requirements for training!
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Step 4: Train */}
      {step === 3 && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 space-y-5 max-w-2xl">
          <h2 className="text-lg font-bold">Train Personalized Model</h2>
          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">Model Architecture</label>
              <select
                value={architecture}
                onChange={(e) => setArchitecture(e.target.value as 'gru' | 'random_forest')}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2"
              >
                <option value="gru">Temporal PyTorch GRU (Recommended)</option>
                <option value="random_forest">Random Forest Baseline</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Epochs (GRU)</label>
              <input
                type="number"
                min={5}
                max={200}
                value={epochs}
                onChange={(e) => setEpochs(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-3 py-2"
              />
            </div>
          </div>

          {trainError && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm">{trainError}</div>
          )}

          <button
            type="button"
            onClick={handleStartTraining}
            disabled={activeJob?.status === 'running' || activeJob?.status === 'pending'}
            className="px-6 py-3 rounded-xl bg-teal-600 text-white font-semibold hover:bg-teal-700 disabled:opacity-50 flex items-center gap-2"
          >
            <Cpu className="w-5 h-5" />
            {activeJob?.status === 'running' ? 'Training in Progress...' : 'Start Training Job'}
          </button>

          {activeJob && (
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 space-y-2">
              <div className="flex justify-between text-sm font-semibold">
                <span className="capitalize">Status: {activeJob.status}</span>
                <span>{activeJob.progress}%</span>
              </div>
              <div className="w-full h-2.5 bg-slate-200 dark:bg-slate-700 rounded-full overflow-hidden">
                <div className="h-full bg-teal-600 transition-all" style={{ width: `${activeJob.progress}%` }} />
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs text-slate-600 dark:text-slate-400 pt-1">
                <span>Epoch: {activeJob.current_epoch}/{activeJob.total_epochs}</span>
                <span>Val Acc: {activeJob.val_accuracy != null ? `${Math.round(activeJob.val_accuracy * 100)}%` : '—'}</span>
                <span>F1: {activeJob.f1_score != null ? activeJob.f1_score.toFixed(2) : '—'}</span>
              </div>
              {activeJob.error_message && (
                <p className="text-xs text-red-600">{activeJob.error_message}</p>
              )}
            </div>
          )}
        </div>
      )}

      {/* Step 5 & 6: Test & Activate */}
      {(step === 4 || step === 5) && (
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 space-y-4">
          <h2 className="text-lg font-bold">Trained Model Versions</h2>
          {models.length === 0 ? (
            <p className="text-sm text-slate-500">No trained models yet. Complete Step 4 to train your first model.</p>
          ) : (
            <div className="space-y-3">
              {models.map((m) => (
                <div
                  key={m.id}
                  className="p-4 rounded-xl border border-slate-200 dark:border-slate-700 flex flex-wrap items-center justify-between gap-4"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-base">{m.version}</span>
                      <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 uppercase font-semibold">
                        {m.architecture}
                      </span>
                      {m.is_active && (
                        <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
                          Active
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      Classes: {m.num_classes} · Val Accuracy:{' '}
                      {m.evaluation_metrics.val_accuracy != null
                        ? `${Math.round(m.evaluation_metrics.val_accuracy * 100)}%`
                        : m.evaluation_metrics.train_accuracy != null
                        ? `${Math.round(m.evaluation_metrics.train_accuracy * 100)}% (train)`
                        : '—'}
                      {m.evaluation_metrics.val_f1_weighted != null &&
                        ` · F1: ${m.evaluation_metrics.val_f1_weighted.toFixed(2)}`}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {!m.is_active && (
                      <button
                        type="button"
                        onClick={() => handleActivateModel(m.id)}
                        className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-semibold hover:bg-teal-700 flex items-center gap-1.5"
                      >
                        <CheckCircle2 className="w-4 h-4" /> Activate
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
