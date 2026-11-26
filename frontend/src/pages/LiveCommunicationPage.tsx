import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Camera,
  CameraOff,
  Maximize2,
  Minimize2,
  RotateCcw,
  Volume2,
  VolumeX,
  XCircle,
  Wifi,
  WifiOff,
  AlertTriangle,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { communicationApi, WS_BASE_URL } from '../services/api';
import { useSpeechSynthesis } from '../hooks/useSpeechSynthesis';
import { WebcamOverlay } from '../components/WebcamOverlay';
import type { HandLandmark, RecognitionSettings, RecognitionState, WSRecognitionResult } from '../types';

const QUICK_PHRASES = [
  'I need water.',
  'I need help.',
  'I am in pain.',
  'Please call my caregiver.',
  'Yes.',
  'No.',
];

export const LiveCommunicationPage: React.FC = () => {
  const { activeProfile, token } = useAuth();
  const { speak, cancel, repeatLast, isSpeaking, lastPhrase, isSupported: ttsSupported } =
    useSpeechSynthesis();

  const [cameraOn, setCameraOn] = useState(false);
  const [wsStatus, setWsStatus] = useState<'disconnected' | 'connecting' | 'connected'>('disconnected');
  const [landmarks, setLandmarks] = useState<HandLandmark[] | null>(null);
  const [trackingStatus, setTrackingStatus] = useState<string>('no_hand');
  const [predictedGesture, setPredictedGesture] = useState<string | null>(null);
  const [confidence, setConfidence] = useState<number | null>(null);
  const [recState, setRecState] = useState<RecognitionState>('IDLE');
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [rejectionReason, setRejectionReason] = useState<string | null>(null);
  const [currentPhrase, setCurrentPhrase] = useState<string>('Ready to communicate');
  const [pendingPhrase, setPendingPhrase] = useState<string | null>(null);
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [muted, setMuted] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  const [history, setHistory] = useState<Array<{ id: string; phrase: string; time: string }>>([]);
  const [settings, setSettings] = useState<RecognitionSettings | null>(null);
  const [fpsEstimate, setFpsEstimate] = useState(0);

  const wsRef = useRef<WebSocket | null>(null);
  const frameCounterRef = useRef(0);
  const fpsTimestampsRef = useRef<number[]>([]);

  useEffect(() => {
    if (!activeProfile) return;
    communicationApi.getSettings(activeProfile.id).then((s) => {
      setSettings(s);
      setAutoSpeak(s.auto_speak);
    }).catch(() => {});
  }, [activeProfile?.id]);

  // Manage WebSocket lifecycle when camera is on
  useEffect(() => {
    if (!cameraOn || !activeProfile || !token) {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      setWsStatus('disconnected');
      setLandmarks(null);
      return;
    }

    setWsStatus('connecting');
    const url = `${WS_BASE_URL}/ws/v1/recognition?token=${encodeURIComponent(token)}&profile_id=${encodeURIComponent(activeProfile.id)}`;
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => setWsStatus('connected');
    ws.onclose = () => setWsStatus('disconnected');
    ws.onerror = () => setWsStatus('disconnected');

    ws.onmessage = (evt) => {
      try {
        const msg: WSRecognitionResult = JSON.parse(evt.data);
        if (msg.type !== 'recognition') return;

        setTrackingStatus(msg.tracking_status || 'no_hand');
        setLandmarks(msg.hand_landmarks || null);
        setPredictedGesture(msg.predicted_gesture || null);
        setConfidence(msg.confidence ?? null);
        if (msg.recognition_state) setRecState(msg.recognition_state);
        setLatencyMs(msg.inference_latency_ms ?? null);
        setRejectionReason(msg.rejection_reason || null);

        if (msg.confirmed_phrase) {
          const phrase = msg.confirmed_phrase;
          setCurrentPhrase(phrase);
          setHistory((prev) => [
            { id: msg.event_id || String(Date.now()), phrase, time: new Date().toLocaleTimeString() },
            ...prev.slice(0, 19),
          ]);

          if (settings?.confirmation_mode) {
            setPendingPhrase(phrase);
          } else if (autoSpeak && !muted) {
            speak(phrase, {
              rate: settings?.voice_rate ?? 1.0,
              volume: settings?.voice_volume ?? 1.0,
              pitch: settings?.voice_pitch ?? 1.0,
              lang: activeProfile.preferred_language,
            });
          }
        }
      } catch {
        // ignore malformed frame
      }
    };

    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [cameraOn, activeProfile?.id, token, autoSpeak, muted, settings]);

  const handleFrame = useCallback(
    (base64Jpeg: string) => {
      const ws = wsRef.current;
      if (!ws || ws.readyState !== WebSocket.OPEN || !activeProfile) return;

      const now = performance.now();
      fpsTimestampsRef.current = fpsTimestampsRef.current.filter((t) => now - t < 1000);
      fpsTimestampsRef.current.push(now);
      setFpsEstimate(fpsTimestampsRef.current.length);

      frameCounterRef.current += 1;
      ws.send(
        JSON.stringify({
          type: 'frame',
          frame_data: base64Jpeg,
          frame_id: String(frameCounterRef.current),
          timestamp: Date.now() / 1000,
          profile_id: activeProfile.id,
        })
      );
    },
    [activeProfile?.id]
  );

  const triggerManualPhrase = async (phrase: string) => {
    setCurrentPhrase(phrase);
    setPendingPhrase(null);
    if (!muted) {
      speak(phrase, {
        rate: settings?.voice_rate ?? 1.0,
        volume: settings?.voice_volume ?? 1.0,
        pitch: settings?.voice_pitch ?? 1.0,
        lang: activeProfile?.preferred_language,
      });
    }
    setHistory((prev) => [
      { id: String(Date.now()), phrase, time: new Date().toLocaleTimeString() },
      ...prev.slice(0, 19),
    ]);
    if (activeProfile) {
      communicationApi
        .create({
          profile_id: activeProfile.id,
          spoken_phrase: phrase,
          recognition_status: 'manual',
        })
        .catch(() => {});
    }
  };

  return (
    <div className={`space-y-6 ${fullscreen ? 'fixed inset-0 z-50 bg-slate-50 dark:bg-slate-950 p-6 overflow-y-auto' : ''}`}>
      {/* Header Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white">Live Communication Studio</h1>
          <p className="text-sm text-slate-500">
            Model: <span className="font-semibold">{activeProfile?.active_model_version || 'None active (quick buttons ready)'}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setCameraOn((v) => !v)}
            className={`inline-flex items-center gap-2 px-5 py-3 rounded-xl font-semibold text-base ${
              cameraOn
                ? 'bg-red-600 text-white hover:bg-red-700'
                : 'bg-teal-600 text-white hover:bg-teal-700'
            }`}
          >
            {cameraOn ? <CameraOff className="w-5 h-5" /> : <Camera className="w-5 h-5" />}
            {cameraOn ? 'Stop Camera' : 'Start Camera'}
          </button>

          <button
            type="button"
            onClick={() => {
              setMuted((m) => !m);
              if (!muted) cancel();
            }}
            className="inline-flex items-center gap-2 px-4 py-3 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-semibold"
            aria-label={muted ? 'Unmute speech' : 'Mute speech'}
          >
            {muted ? <VolumeX className="w-5 h-5 text-red-600" /> : <Volume2 className="w-5 h-5 text-teal-600" />}
            {muted ? 'Muted' : 'Audio On'}
          </button>

          <button
            type="button"
            onClick={() => setFullscreen((f) => !f)}
            className="p-3 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900"
            aria-label={fullscreen ? 'Exit full screen' : 'Enter full screen'}
          >
            {fullscreen ? <Minimize2 className="w-5 h-5" /> : <Maximize2 className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Main Split View */}
      <div className="grid lg:grid-cols-3 gap-6">
        {/* Camera Panel */}
        <div className="lg:col-span-2 space-y-3">
          <WebcamOverlay
            active={cameraOn}
            fps={12}
            landmarks={landmarks}
            trackingStatus={trackingStatus}
            onFrame={handleFrame}
          />

          {/* Telemetry Bar */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2 text-xs">
            <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center gap-2">
              {wsStatus === 'connected' ? (
                <Wifi className="w-4 h-4 text-emerald-500" />
              ) : (
                <WifiOff className="w-4 h-4 text-slate-400" />
              )}
              <span className="capitalize font-medium">{wsStatus}</span>
            </div>
            <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <span className="text-slate-500 block">State</span>
              <span className="font-bold text-teal-700 dark:text-teal-400">{recState}</span>
            </div>
            <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <span className="text-slate-500 block">Detected</span>
              <span className="font-bold truncate block">{predictedGesture || '—'}</span>
            </div>
            <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <span className="text-slate-500 block">Confidence</span>
              <span className="font-bold">{confidence != null ? `${Math.round(confidence * 100)}%` : '—'}</span>
            </div>
            <div className="p-3 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
              <span className="text-slate-500 block">Latency / FPS</span>
              <span className="font-bold">
                {latencyMs != null ? `${latencyMs}ms` : '—'} · {fpsEstimate} fps
              </span>
            </div>
          </div>

          {rejectionReason && (
            <p className="text-xs text-slate-500">
              Gate status: <span className="font-mono">{rejectionReason}</span>
            </p>
          )}
        </div>

        {/* Speech Output & Controls */}
        <div className="space-y-4">
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Recognized Phrase
              </span>
              <label className="inline-flex items-center gap-2 text-xs font-medium cursor-pointer">
                <input
                  type="checkbox"
                  checked={autoSpeak}
                  onChange={(e) => setAutoSpeak(e.target.checked)}
                  className="rounded text-teal-600"
                />
                Auto-speak
              </label>
            </div>

            <div
              aria-live="polite"
              className="min-h-[6rem] flex items-center justify-center p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 text-center"
            >
              <p className="text-2xl sm:text-3xl font-bold text-navy-900 dark:text-white leading-snug">
                {pendingPhrase || currentPhrase}
              </p>
            </div>

            {!ttsSupported && (
              <p className="text-xs text-amber-600">
                Web Speech Synthesis is unavailable in this browser; phrases are displayed visually.
              </p>
            )}

            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => triggerManualPhrase(pendingPhrase || currentPhrase)}
                className="py-3 px-3 rounded-xl bg-teal-600 text-white font-semibold hover:bg-teal-700 flex items-center justify-center gap-1.5"
              >
                <Volume2 className="w-5 h-5" /> Speak
              </button>
              <button
                type="button"
                onClick={() => {
                  cancel();
                  setPendingPhrase(null);
                }}
                className="py-3 px-3 rounded-xl bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 border border-red-200 dark:border-red-800 font-semibold flex items-center justify-center gap-1.5"
              >
                <XCircle className="w-5 h-5" /> Cancel
              </button>
              <button
                type="button"
                onClick={() => repeatLast()}
                disabled={!lastPhrase}
                className="py-3 px-3 rounded-xl border border-slate-300 dark:border-slate-700 font-semibold disabled:opacity-40 flex items-center justify-center gap-1.5"
              >
                <RotateCcw className="w-5 h-5" /> Repeat
              </button>
            </div>
          </div>

          {/* Speech History */}
          <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 mb-3">
              Session Speech History
            </h2>
            {history.length === 0 ? (
              <p className="text-sm text-slate-500">No phrases spoken in this session.</p>
            ) : (
              <ul className="space-y-2 max-h-48 overflow-y-auto">
                {history.map((item) => (
                  <li
                    key={item.id}
                    className="flex items-center justify-between text-sm py-1.5 border-b border-slate-100 dark:border-slate-800 last:border-0"
                  >
                    <span className="font-medium">{item.phrase}</span>
                    <span className="text-xs text-slate-400">{item.time}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>

      {/* Accessible Quick Communication Buttons */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <h2 className="text-lg font-bold">Quick Communication Buttons</h2>
          <span className="text-xs text-slate-500 flex items-center gap-1">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-500" />
            Spoken locally only — does not contact emergency services.
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {QUICK_PHRASES.map((phrase) => (
            <button
              key={phrase}
              type="button"
              onClick={() => triggerManualPhrase(phrase)}
              className="p-5 rounded-xl border-2 border-slate-200 dark:border-slate-700 hover:border-teal-600 hover:bg-teal-50 dark:hover:bg-teal-900/20 text-left text-lg font-bold transition-colors"
            >
              {phrase}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
