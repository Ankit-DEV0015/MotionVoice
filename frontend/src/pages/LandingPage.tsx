import React from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Camera,
  Cpu,
  ShieldCheck,
  Sliders,
  Sparkles,
  Volume2,
  AlertCircle,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';

export const LandingPage: React.FC = () => {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-white text-slate-900">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white/95 sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-teal-600 text-white flex items-center justify-center">
              <Activity className="w-5 h-5" />
            </div>
            <span className="font-bold text-xl text-navy-900 tracking-tight">MotionVoice</span>
          </Link>
          <div className="flex items-center gap-3">
            {user ? (
              <Link
                to="/dashboard"
                className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-semibold hover:bg-teal-700"
              >
                Open Dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-4 py-2 rounded-lg text-sm font-semibold text-slate-700 hover:bg-slate-100"
                >
                  Log in
                </Link>
                <Link
                  to="/register"
                  className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-semibold hover:bg-teal-700"
                >
                  Get Started
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="py-16 sm:py-24 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto">
        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-teal-50 text-teal-700 border border-teal-200 text-xs font-semibold mb-6">
            Personalized Assistive Communication Prototype
          </div>
          <h1 className="text-4xl sm:text-6xl font-extrabold text-navy-900 tracking-tight leading-tight">
            Your movements. Your voice.
          </h1>
          <p className="mt-6 text-lg sm:text-xl text-slate-600 leading-relaxed">
            MotionVoice turns personalized hand movements into spoken phrases using standard webcam computer vision and user-specific temporal machine learning — designed for individuals with speech or motor impairments who cannot use standardized sign language or keyboards.
          </p>
          <div className="mt-8 flex flex-wrap gap-4">
            <Link
              to={user ? '/communicate' : '/register'}
              className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-teal-600 text-white font-semibold text-base hover:bg-teal-700 shadow-sm"
            >
              Start Communicating
              <ArrowRight className="w-5 h-5" />
            </Link>
            <Link
              to={user ? '/train' : '/login'}
              className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white text-navy-900 border border-slate-300 font-semibold text-base hover:bg-slate-50"
            >
              Train Your Gestures
            </Link>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="py-16 bg-slate-50 border-y border-slate-200 px-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto">
          <h2 className="text-2xl sm:text-3xl font-bold text-navy-900">How It Works</h2>
          <p className="mt-2 text-slate-600 max-w-2xl">
            Every person moves differently. Instead of forcing you to learn a fixed vocabulary, MotionVoice adapts to the gestures that are comfortable for you.
          </p>
          <div className="mt-10 grid md:grid-cols-4 gap-6">
            {[
              {
                icon: Camera,
                title: '1. Capture Landmarks',
                desc: 'A standard webcam extracts 21 3D hand landmarks using MediaPipe without storing raw video.',
              },
              {
                icon: Sparkles,
                title: '2. Record Your Gestures',
                desc: 'Define phrases and record 20–30 natural examples plus neutral resting movements.',
              },
              {
                icon: Cpu,
                title: '3. Train Personal Model',
                desc: 'Train a PyTorch temporal GRU network or Random Forest baseline tailored to your hand.',
              },
              {
                icon: Volume2,
                title: '4. Intent-Verified Speech',
                desc: 'Confidence gating, stability checks, and cooldowns prevent unintended activations.',
              },
            ].map((step) => (
              <div key={step.title} className="bg-white p-6 rounded-xl border border-slate-200">
                <step.icon className="w-8 h-8 text-teal-600 mb-4" />
                <h3 className="font-bold text-navy-900 text-lg">{step.title}</h3>
                <p className="mt-2 text-sm text-slate-600 leading-relaxed">{step.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Core Technology & Accessibility */}
      <section className="py-16 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto grid md:grid-cols-2 gap-8">
        <div className="p-8 rounded-2xl border border-slate-200 bg-white">
          <Sliders className="w-8 h-8 text-teal-600 mb-4" />
          <h3 className="text-xl font-bold text-navy-900">Built for Motor Variability</h3>
          <p className="mt-3 text-slate-600 text-sm leading-relaxed">
            Includes configurable temporal smoothing (EMA / One Euro filtering), adjustable stability windows, repeat suppression, large accessible quick-communication buttons that work even without a camera, high-contrast mode, and Web Speech Synthesis.
          </p>
        </div>
        <div className="p-8 rounded-2xl border border-slate-200 bg-white">
          <ShieldCheck className="w-8 h-8 text-teal-600 mb-4" />
          <h3 className="text-xl font-bold text-navy-900">Privacy-First Architecture</h3>
          <p className="mt-3 text-slate-600 text-sm leading-relaxed">
            Raw camera frames are processed in memory and discarded immediately. Only extracted landmark coordinates are saved with explicit user consent, and profile access is strictly isolated between patients and authorized caregivers.
          </p>
        </div>
      </section>

      {/* Prototype Limitations */}
      <section className="pb-16 px-4 sm:px-6 lg:px-8 max-w-7xl mx-auto">
        <div className="p-6 rounded-xl bg-amber-50 border border-amber-200 flex items-start gap-4">
          <AlertCircle className="w-6 h-6 text-amber-700 shrink-0 mt-0.5" />
          <div className="text-sm text-amber-900 space-y-1">
            <p className="font-bold">Important Prototype Limitations</p>
            <p>
              MotionVoice is an assistive communication prototype, not a clinically validated medical device or diagnostic tool. Spoken emergency phrases (such as &ldquo;I need help&rdquo;) are local audio outputs only and do not automatically contact emergency services.
            </p>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-200 py-8 px-4 text-center text-sm text-slate-500">
        MotionVoice — Personalized Gesture-to-Speech Communication Assistant
      </footer>
    </div>
  );
};
