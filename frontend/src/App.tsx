import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import { AccessibilityProvider } from './contexts/AccessibilityContext';
import { ProtectedRoute } from './components/ProtectedRoute';
import { AppLayout } from './components/AppLayout';
import { LandingPage } from './pages/LandingPage';
import { LoginPage, RegisterPage } from './pages/AuthPages';
import { DashboardPage } from './pages/DashboardPage';
import { LiveCommunicationPage } from './pages/LiveCommunicationPage';
import { TrainingStudioPage } from './pages/TrainingStudioPage';
import { GestureLibraryPage } from './pages/GestureLibraryPage';
import { HistoryPage } from './pages/HistoryPage';
import { PerformancePage } from './pages/PerformancePage';
import { CaregiversPage } from './pages/CaregiversPage';
import { SettingsPage } from './pages/SettingsPage';

export function App() {
  return (
    <AccessibilityProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <DashboardPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/communicate"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <LiveCommunicationPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/train"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <TrainingStudioPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/gestures"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <GestureLibraryPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/history"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <HistoryPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/performance"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <PerformancePage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/caregivers"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <CaregiversPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route
              path="/settings"
              element={
                <ProtectedRoute>
                  <AppLayout>
                    <SettingsPage />
                  </AppLayout>
                </ProtectedRoute>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </AccessibilityProvider>
  );
}

export default App;
