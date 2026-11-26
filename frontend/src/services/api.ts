import axios from 'axios';
import type {
  AnalyticsData,
  CommunicationEvent,
  DashboardSummary,
  DatasetQuality,
  Gesture,
  GestureRecording,
  ModelVersion,
  Profile,
  RecognitionSettings,
  TokenResponse,
  TrainingJob,
  User,
} from '../types';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export const WS_BASE_URL =
  import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000';

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('mv_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('mv_token');
    }
    return Promise.reject(err);
  }
);

// Auth
export const authApi = {
  register: (data: { full_name: string; email: string; password: string; role: string }) =>
    api.post<TokenResponse>('/auth/register', data).then((r) => r.data),
  login: (data: { email: string; password: string }) =>
    api.post<TokenResponse>('/auth/login', data).then((r) => r.data),
  logout: () => api.post('/auth/logout'),
  me: () => api.get<User>('/auth/me').then((r) => r.data),
};

// Profiles
export const profilesApi = {
  list: () => api.get<Profile[]>('/profiles').then((r) => r.data),
  create: (data: { display_name: string; preferred_language: string; preferred_hand: string }) =>
    api.post<Profile>('/profiles', data).then((r) => r.data),
  get: (id: string) => api.get<Profile>(`/profiles/${id}`).then((r) => r.data),
  update: (id: string, data: Partial<Profile>) =>
    api.patch<Profile>(`/profiles/${id}`, data).then((r) => r.data),
  remove: (id: string) => api.delete(`/profiles/${id}`),
  dashboard: (id: string) => api.get<DashboardSummary>(`/profiles/${id}/dashboard`).then((r) => r.data),
};

// Gestures & Recordings
export const gesturesApi = {
  list: (profileId: string) =>
    api.get<Gesture[]>(`/profiles/${profileId}/gestures`).then((r) => r.data),
  create: (
    profileId: string,
    data: {
      name: string;
      phrase: string;
      description?: string;
      gesture_type: 'static' | 'dynamic';
      category: string;
      preferred_hand: string;
      requires_confirmation: boolean;
    }
  ) => api.post<Gesture>(`/profiles/${profileId}/gestures`, data).then((r) => r.data),
  update: (gestureId: string, data: Partial<Gesture>) =>
    api.patch<Gesture>(`/gestures/${gestureId}`, data).then((r) => r.data),
  remove: (gestureId: string) => api.delete(`/gestures/${gestureId}`),
  uploadRecording: (
    gestureId: string,
    data: {
      session_id: string;
      landmark_sequence: Array<Record<string, unknown>>;
      frame_timestamps: number[];
      handedness: string;
      is_neutral: boolean;
      duration_ms: number;
    }
  ) => api.post<GestureRecording>(`/gestures/${gestureId}/recordings`, data).then((r) => r.data),
  listRecordings: (gestureId: string) =>
    api.get<GestureRecording[]>(`/gestures/${gestureId}/recordings`).then((r) => r.data),
  deleteRecording: (recordingId: string) => api.delete(`/recordings/${recordingId}`),
  datasetQuality: (profileId: string) =>
    api.get<DatasetQuality>(`/profiles/${profileId}/dataset/quality`).then((r) => r.data),
  exportDataset: (profileId: string) =>
    api.get(`/profiles/${profileId}/dataset/export`).then((r) => r.data),
};

// Training & Models
export const trainingApi = {
  start: (
    profileId: string,
    data: { architecture: 'gru' | 'random_forest'; epochs: number; batch_size: number; learning_rate: number }
  ) => api.post<TrainingJob>(`/profiles/${profileId}/training`, data).then((r) => r.data),
  getJob: (jobId: string) => api.get<TrainingJob>(`/training/${jobId}`).then((r) => r.data),
  cancelJob: (jobId: string) => api.post<TrainingJob>(`/training/${jobId}/cancel`).then((r) => r.data),
  listJobs: (profileId: string) =>
    api.get<TrainingJob[]>(`/profiles/${profileId}/training`).then((r) => r.data),
  listModels: (profileId: string) =>
    api.get<ModelVersion[]>(`/profiles/${profileId}/models`).then((r) => r.data),
  getMetrics: (modelId: string) =>
    api.get<ModelVersion>(`/models/${modelId}/metrics`).then((r) => r.data),
  activateModel: (modelId: string) =>
    api.post(`/models/${modelId}/activate`).then((r) => r.data),
  deleteModel: (modelId: string) => api.delete(`/models/${modelId}`),
};

// Communications, Settings, Analytics
export const communicationApi = {
  list: (profileId: string, limit = 50, offset = 0) =>
    api
      .get<CommunicationEvent[]>(`/profiles/${profileId}/communications`, { params: { limit, offset } })
      .then((r) => r.data),
  create: (data: {
    profile_id: string;
    gesture_id?: string;
    model_version_id?: string;
    spoken_phrase: string;
    confidence?: number;
    inference_latency_ms?: number;
    recognition_status: string;
  }) => api.post<CommunicationEvent>('/communications', data).then((r) => r.data),
  submitFeedback: (
    eventId: string,
    data: { user_feedback: 'correct' | 'incorrect' | 'unintended'; consent_to_retain?: boolean }
  ) => api.patch<CommunicationEvent>(`/communications/${eventId}/feedback`, data).then((r) => r.data),
  getSettings: (profileId: string) =>
    api.get<RecognitionSettings>(`/profiles/${profileId}/settings`).then((r) => r.data),
  updateSettings: (profileId: string, data: Partial<RecognitionSettings>) =>
    api.patch<RecognitionSettings>(`/profiles/${profileId}/settings`, data).then((r) => r.data),
  getAnalytics: (profileId: string) =>
    api.get<AnalyticsData>(`/profiles/${profileId}/analytics`).then((r) => r.data),
};

// Caregivers
export const caregiversApi = {
  list: (profileId: string) =>
    api.get<Array<{ id: string; caregiver_id: string; caregiver_name: string; caregiver_email: string; permission_level: string; status: string; created_at: string }>>(`/profiles/${profileId}/caregivers`).then((r) => r.data),
  grant: (profileId: string, data: { caregiver_email: string; permission_level: string }) =>
    api.post(`/profiles/${profileId}/caregivers`, data).then((r) => r.data),
  revoke: (permissionId: string) => api.delete(`/caregivers/${permissionId}`),
};
