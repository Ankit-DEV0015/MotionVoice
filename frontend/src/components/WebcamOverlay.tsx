import React, { useEffect, useRef, useState } from 'react';
import { Camera, CameraOff, AlertTriangle } from 'lucide-react';
import type { HandLandmark } from '../types';

const HAND_CONNECTIONS: Array<[number, number]> = [
  [0, 1], [1, 2], [2, 3], [3, 4],       // Thumb
  [0, 5], [5, 6], [6, 7], [7, 8],       // Index
  [0, 9], [9, 10], [10, 11], [11, 12],  // Middle
  [0, 13], [13, 14], [14, 15], [15, 16],// Ring
  [0, 17], [17, 18], [18, 19], [19, 20],// Pinky
  [5, 9], [9, 13], [13, 17],            // Palm
];

interface WebcamOverlayProps {
  active: boolean;
  fps?: number;
  landmarks?: HandLandmark[] | null;
  trackingStatus?: string;
  onFrame?: (base64Jpeg: string) => void;
  onCameraError?: (msg: string | null) => void;
  className?: string;
  mirrored?: boolean;
}

export const WebcamOverlay: React.FC<WebcamOverlayProps> = ({
  active,
  fps = 12,
  landmarks,
  trackingStatus,
  onFrame,
  onCameraError,
  className = '',
  mirrored = true,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const overlayCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const captureCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cameraReady, setCameraReady] = useState(false);

  // Start / stop camera stream
  useEffect(() => {
    let cancelled = false;

    const stopStream = () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      if (videoRef.current) {
        videoRef.current.srcObject = null;
      }
      setCameraReady(false);
    };

    if (!active) {
      stopStream();
      return;
    }

    const startCamera = async () => {
      setError(null);
      onCameraError?.(null);
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        const msg = 'Browser camera API (MediaDevices) is not available.';
        setError(msg);
        onCameraError?.(msg);
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
          audio: false,
        });
        if (cancelled) {
          stream.getTracks().forEach((t) => t.stop());
          return;
        }
        streamRef.current = stream;
        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          await videoRef.current.play();
          setCameraReady(true);
        }
      } catch (err: unknown) {
        const e = err as { name?: string; message?: string };
        let msg = 'Unable to access camera.';
        if (e.name === 'NotAllowedError' || e.name === 'PermissionDeniedError') {
          msg = 'Camera permission denied. Please allow webcam access in your browser settings.';
        } else if (e.name === 'NotFoundError' || e.name === 'DevicesNotFoundError') {
          msg = 'No camera detected. Connect a webcam or use quick communication buttons below.';
        } else if (e.message) {
          msg = e.message;
        }
        setError(msg);
        onCameraError?.(msg);
      }
    };

    startCamera();
    return () => {
      cancelled = true;
      stopStream();
    };
  }, [active]);

  // Capture frames at configured FPS
  useEffect(() => {
    if (!active || !cameraReady || !onFrame) return;

    if (!captureCanvasRef.current) {
      captureCanvasRef.current = document.createElement('canvas');
    }
    const intervalMs = Math.max(50, Math.round(1000 / fps));
    const timer = window.setInterval(() => {
      const video = videoRef.current;
      const canvas = captureCanvasRef.current;
      if (!video || !canvas || video.readyState < 2) return;

      canvas.width = 480;
      canvas.height = 360;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      const dataUrl = canvas.toDataURL('image/jpeg', 0.72);
      onFrame(dataUrl);
    }, intervalMs);

    return () => window.clearInterval(timer);
  }, [active, cameraReady, fps, onFrame]);

  // Draw MediaPipe landmarks onto overlay canvas
  useEffect(() => {
    const canvas = overlayCanvasRef.current;
    const video = videoRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const w = video?.videoWidth || 640;
    const h = video?.videoHeight || 480;
    if (canvas.width !== w) canvas.width = w;
    if (canvas.height !== h) canvas.height = h;

    ctx.clearRect(0, 0, w, h);

    if (!landmarks || landmarks.length < 21) return;

    const mapX = (x: number) => (mirrored ? (1 - x) * w : x * w);
    const mapY = (y: number) => y * h;

    // Connections
    ctx.strokeStyle = '#14b8a6';
    ctx.lineWidth = 3;
    for (const [i, j] of HAND_CONNECTIONS) {
      const a = landmarks[i];
      const b = landmarks[j];
      ctx.beginPath();
      ctx.moveTo(mapX(a.x), mapY(a.y));
      ctx.lineTo(mapX(b.x), mapY(b.y));
      ctx.stroke();
    }

    // Joints
    for (let i = 0; i < landmarks.length; i++) {
      const lm = landmarks[i];
      ctx.beginPath();
      ctx.arc(mapX(lm.x), mapY(lm.y), i === 0 ? 6 : 4, 0, Math.PI * 2);
      ctx.fillStyle = i === 0 ? '#0ea5e9' : '#f8fafc';
      ctx.fill();
      ctx.strokeStyle = '#0f172a';
      ctx.lineWidth = 1.5;
      ctx.stroke();
    }
  }, [landmarks, mirrored]);

  return (
    <div
      className={`relative overflow-hidden rounded-xl bg-slate-900 border border-slate-700 aspect-video flex items-center justify-center ${className}`}
    >
      <video
        ref={videoRef}
        playsInline
        muted
        className={`w-full h-full object-cover ${mirrored ? '-scale-x-100' : ''} ${
          active && cameraReady && !error ? 'block' : 'hidden'
        }`}
      />
      <canvas
        ref={overlayCanvasRef}
        aria-hidden="true"
        className="absolute inset-0 w-full h-full pointer-events-none"
      />

      {!active && (
        <div className="flex flex-col items-center gap-3 text-slate-400 p-6 text-center">
          <CameraOff className="w-12 h-12" />
          <p className="text-base font-medium">Camera is turned off</p>
          <p className="text-sm text-slate-500">Turn on the camera to begin hand tracking, or use quick buttons.</p>
        </div>
      )}

      {active && error && (
        <div role="alert" className="flex flex-col items-center gap-3 text-amber-300 p-6 text-center max-w-md">
          <AlertTriangle className="w-12 h-12" />
          <p className="text-base font-semibold">Camera Unavailable</p>
          <p className="text-sm text-slate-300">{error}</p>
        </div>
      )}

      {active && !error && !cameraReady && (
        <div className="flex flex-col items-center gap-2 text-slate-300">
          <Camera className="w-10 h-10 animate-pulse" />
          <p className="text-sm">Initializing camera...</p>
        </div>
      )}

      {active && cameraReady && trackingStatus && (
        <div className="absolute top-3 left-3 flex items-center gap-2 px-3 py-1 rounded-full bg-slate-950/80 text-xs font-medium text-white border border-slate-700">
          <span
            className={`w-2.5 h-2.5 rounded-full ${
              trackingStatus === 'tracking' ? 'bg-emerald-400' : 'bg-amber-400'
            }`}
          />
          {trackingStatus === 'tracking' ? 'Hand Detected' : 'Searching for Hand'}
        </div>
      )}
    </div>
  );
};
