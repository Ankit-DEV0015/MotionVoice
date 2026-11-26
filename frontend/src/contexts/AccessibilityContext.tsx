import React, { createContext, useContext, useEffect, useState } from 'react';

interface AccessibilityState {
  darkMode: boolean;
  highContrast: boolean;
  reducedMotion: boolean;
  fontSize: 'normal' | 'large' | 'xl';
  toggleDarkMode: () => void;
  toggleHighContrast: () => void;
  toggleReducedMotion: () => void;
  setFontSize: (size: 'normal' | 'large' | 'xl') => void;
}

const AccessibilityContext = createContext<AccessibilityState | undefined>(undefined);

export const AccessibilityProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('mv_dark') === 'true');
  const [highContrast, setHighContrast] = useState(() => localStorage.getItem('mv_hc') === 'true');
  const [reducedMotion, setReducedMotion] = useState(() => localStorage.getItem('mv_rm') === 'true');
  const [fontSize, setFontSizeState] = useState<'normal' | 'large' | 'xl'>(
    () => (localStorage.getItem('mv_fs') as 'normal' | 'large' | 'xl') || 'normal'
  );

  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('dark', darkMode);
    root.classList.toggle('high-contrast', highContrast);
    root.classList.toggle('reduced-motion', reducedMotion);
    root.style.fontSize = fontSize === 'xl' ? '20px' : fontSize === 'large' ? '18px' : '16px';
  }, [darkMode, highContrast, reducedMotion, fontSize]);

  const toggleDarkMode = () => {
    setDarkMode((v) => {
      localStorage.setItem('mv_dark', String(!v));
      return !v;
    });
  };
  const toggleHighContrast = () => {
    setHighContrast((v) => {
      localStorage.setItem('mv_hc', String(!v));
      return !v;
    });
  };
  const toggleReducedMotion = () => {
    setReducedMotion((v) => {
      localStorage.setItem('mv_rm', String(!v));
      return !v;
    });
  };
  const setFontSize = (size: 'normal' | 'large' | 'xl') => {
    localStorage.setItem('mv_fs', size);
    setFontSizeState(size);
  };

  return (
    <AccessibilityContext.Provider
      value={{
        darkMode,
        highContrast,
        reducedMotion,
        fontSize,
        toggleDarkMode,
        toggleHighContrast,
        toggleReducedMotion,
        setFontSize,
      }}
    >
      {children}
    </AccessibilityContext.Provider>
  );
};

export function useAccessibility() {
  const ctx = useContext(AccessibilityContext);
  if (!ctx) throw new Error('useAccessibility must be used inside AccessibilityProvider');
  return ctx;
}
