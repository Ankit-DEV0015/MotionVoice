export interface User {
  id: string;
  full_name: string;
  email: string;
  role: 'patient' | 'caregiver' | 'admin';
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user_id: string;
  role: string;
  full_name: string;
}

export interface Profile {
  id: string;
  owner_user_id: string;
  display_name: string;
  preferred_language: string;
  preferred_hand: 'left' | 'right' | 'both';
  accessibility_settings?: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
  gesture_count: number;
  active_model_version?: string | null;
}

export interface Gesture {
  id: string;
  profile_id: string;
  name: string;
  phrase: string;
  description?: string | null;
  gesture_type: 'static' | 'dynamic';
  category: string;
  preferred_hand: 'left' | 'right' | 'both';
  requires_confirmation: boolean;
  enabled: boolean;
  recording_count: number;
  created_at: string;
  updated_at: string;
}

export interface GestureRecording {
  id: string;
  gesture_id: string;
  profile_id: string;
  session_id: string;
  landmark_file_path: string;
  frame_count: number;
  duration_ms: number;
  tracking_quality: number;
  handedness: string;
  is_neutral: boolean;
  created_at: string;
}

export interface DatasetQuality {
  total_recordings: number;
  gesture_counts: Record<string, number>;
  neutral_count: number;
  min_recordings_per_gesture: number;
  max_recordings_per_gesture: number;
  missing_landmark_ratio: number;
  warnings: string[];
  errors: string[];
  is_sufficient: boolean;
}

export interface TrainingJob {
  id: string;
  profile_id: string;
  status: 'pending' | 'running' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  current_epoch: number;
  total_epochs: number;
  training_loss?: number | null;
  val_loss?: number | null;
  val_accuracy?: number | null;
  f1_score?: number | null;
  error_message?: string | null;
  architecture: string;
  created_at: string;
  completed_at?: string | null;
}

export interface ModelVersion {
  id: string;
  version: string;
  architecture: string;
  is_active: boolean;
  num_classes: number;
  evaluation_metrics: {
    val_accuracy?: number;
    train_accuracy?: number;
    val_f1_weighted?: number;
    val_loss?: number;
    num_train_samples?: number;
    num_val_samples?: number;
    confusion_matrix?: number[][];
    class_report?: Record<string, { precision: number; recall: number; 'f1-score': number; support: number }>;
    training_history?: Array<{ epoch: number; train_loss: number; val_loss: number; val_accuracy: number; f1: number }>;
    early_stopped?: boolean;
    warnings?: string[];
  };
  class_mapping: Record<string, string>;
  dataset_version: string;
  created_at: string;
}

export interface CommunicationEvent {
  id: string;
  profile_id: string;
  gesture_id?: string | null;
  model_version_id?: string | null;
  spoken_phrase: string;
  confidence?: number | null;
  inference_latency_ms?: number | null;
  recognition_status: 'confirmed' | 'rejected' | 'manual' | 'cancelled';
  user_feedback?: 'correct' | 'incorrect' | 'unintended' | null;
  created_at: string;
}

export interface RecognitionSettings {
  id: string;
  profile_id: string;
  confidence_threshold: number;
  probability_margin: number;
  stability_duration_ms: number;
  cooldown_ms: number;
  smoothing_enabled: boolean;
  smoothing_alpha: number;
  confirmation_mode: boolean;
  auto_speak: boolean;
  voice_rate: number;
  voice_volume: number;
  voice_pitch: number;
}

export interface AnalyticsData {
  total_communications: number;
  confirmed_communications: number;
  rejected_attempts: number;
  manual_communications: number;
  avg_confidence?: number | null;
  avg_latency_ms?: number | null;
  p95_latency_ms?: number | null;
  most_used_phrases: Array<{ phrase: string; count: number }>;
  feedback_summary: { correct: number; incorrect: number; unintended: number };
  daily_activity: Array<{ date: string; count: number }>;
}

export interface DashboardSummary {
  profile: Profile | null;
  gesture_count: number;
  training_status?: string | null;
  last_recognized_phrase?: string | null;
  total_communications: number;
  avg_latency_ms?: number | null;
  camera_ready: boolean;
  active_model_version?: string | null;
  active_model_id?: string | null;
}

export interface HandLandmark {
  x: number;
  y: number;
  z: number;
  visibility?: number;
}

export type RecognitionState =
  | 'IDLE'
  | 'TRACKING'
  | 'CANDIDATE'
  | 'CONFIRMING'
  | 'CONFIRMED'
  | 'SPEAKING'
  | 'COOLDOWN';

export interface WSRecognitionResult {
  type: 'recognition' | 'dropped' | 'error' | 'pong' | 'config_ack';
  frame_id?: string;
  timestamp?: number;
  tracking_status?: 'tracking' | 'no_hand' | 'lost';
  hand_landmarks?: HandLandmark[] | null;
  predicted_gesture?: string | null;
  predicted_gesture_id?: string | null;
  confidence?: number | null;
  probability_margin?: number | null;
  recognition_state?: RecognitionState;
  confirmed_phrase?: string | null;
  event_id?: string | null;
  model_version?: string | null;
  inference_latency_ms?: number | null;
  rejection_reason?: string | null;
}
