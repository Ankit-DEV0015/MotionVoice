import { useCallback, useEffect, useRef, useState } from 'react';

export interface SpeechOptions {
  rate?: number;
  pitch?: number;
  volume?: number;
  lang?: string;
  voiceURI?: string;
}

export function useSpeechSynthesis() {
  const isSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [lastPhrase, setLastPhrase] = useState<string | null>(null);
  const lastSpokenTimeRef = useRef<number>(0);

  useEffect(() => {
    if (!isSupported) return;
    const loadVoices = () => {
      const v = window.speechSynthesis.getVoices();
      setVoices(v);
    };
    loadVoices();
    window.speechSynthesis.onvoiceschanged = loadVoices;
    return () => {
      window.speechSynthesis.onvoiceschanged = null;
    };
  }, [isSupported]);

  const cancel = useCallback(() => {
    if (!isSupported) return;
    window.speechSynthesis.cancel();
    setIsSpeaking(false);
  }, [isSupported]);

  const speak = useCallback(
    (text: string, options: SpeechOptions = {}) => {
      if (!text.trim()) return;
      const now = Date.now();
      // Prevent accidental duplicate speech within 400ms
      if (text === lastPhrase && now - lastSpokenTimeRef.current < 400) {
        return;
      }
      setLastPhrase(text);
      lastSpokenTimeRef.current = now;

      if (!isSupported) return;
      window.speechSynthesis.cancel();

      const utterance = new SpeechSynthesisUtterance(text);
      utterance.rate = options.rate ?? 1.0;
      utterance.pitch = options.pitch ?? 1.0;
      utterance.volume = options.volume ?? 1.0;
      if (options.lang) utterance.lang = options.lang;
      if (options.voiceURI) {
        const match = voices.find((v) => v.voiceURI === options.voiceURI);
        if (match) utterance.voice = match;
      }

      utterance.onstart = () => setIsSpeaking(true);
      utterance.onend = () => setIsSpeaking(false);
      utterance.onerror = () => setIsSpeaking(false);

      window.speechSynthesis.speak(utterance);
    },
    [isSupported, voices, lastPhrase]
  );

  const repeatLast = useCallback(
    (options: SpeechOptions = {}) => {
      if (lastPhrase) {
        lastSpokenTimeRef.current = 0;
        speak(lastPhrase, options);
      }
    },
    [lastPhrase, speak]
  );

  return {
    isSupported,
    voices,
    isSpeaking,
    lastPhrase,
    speak,
    cancel,
    repeatLast,
  };
}
