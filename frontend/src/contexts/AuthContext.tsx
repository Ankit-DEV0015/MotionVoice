import React, { createContext, useContext, useEffect, useState } from 'react';
import { authApi, profilesApi } from '../services/api';
import type { Profile, User } from '../types';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  profiles: Profile[];
  activeProfile: Profile | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (full_name: string, email: string, password: string, role: string) => Promise<void>;
  logout: () => void;
  setActiveProfile: (profile: Profile | null) => void;
  refreshProfiles: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('mv_token'));
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [activeProfile, setActiveProfileState] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);

  const setActiveProfile = (profile: Profile | null) => {
    setActiveProfileState(profile);
    if (profile) {
      localStorage.setItem('mv_active_profile', profile.id);
    } else {
      localStorage.removeItem('mv_active_profile');
    }
  };

  const refreshProfiles = async () => {
    try {
      const list = await profilesApi.list();
      setProfiles(list);
      const savedId = localStorage.getItem('mv_active_profile');
      const found = list.find((p) => p.id === savedId) || list[0] || null;
      setActiveProfileState(found);
      if (found) localStorage.setItem('mv_active_profile', found.id);
    } catch {
      setProfiles([]);
    }
  };

  useEffect(() => {
    const init = async () => {
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const me = await authApi.me();
        setUser(me);
        await refreshProfiles();
      } catch {
        localStorage.removeItem('mv_token');
        setToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    };
    init();
  }, [token]);

  const login = async (email: string, password: string) => {
    const res = await authApi.login({ email, password });
    localStorage.setItem('mv_token', res.access_token);
    setToken(res.access_token);
    const me = await authApi.me();
    setUser(me);
    await refreshProfiles();
  };

  const register = async (full_name: string, email: string, password: string, role: string) => {
    const res = await authApi.register({ full_name, email, password, role });
    localStorage.setItem('mv_token', res.access_token);
    setToken(res.access_token);
    const me = await authApi.me();
    setUser(me);
    // Automatically create a default profile for convenience
    await profilesApi.create({
      display_name: `${full_name}'s Profile`,
      preferred_language: 'en',
      preferred_hand: 'right',
    });
    await refreshProfiles();
  };

  const logout = () => {
    authApi.logout().catch(() => {});
    localStorage.removeItem('mv_token');
    localStorage.removeItem('mv_active_profile');
    setToken(null);
    setUser(null);
    setProfiles([]);
    setActiveProfileState(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        profiles,
        activeProfile,
        loading,
        login,
        register,
        logout,
        setActiveProfile,
        refreshProfiles,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
