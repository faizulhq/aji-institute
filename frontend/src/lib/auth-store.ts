'use client';

import { useSyncExternalStore } from 'react';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { User } from './types';

interface AuthState {
  user: User | null;
  accessToken: string | null;
  setAuth: (user: User, access: string, refresh: string) => void;
  setUser: (user: User) => void;
  setAccessToken: (access: string) => void;
  logout: () => void;
  isAuthenticated: () => boolean;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      accessToken: null,

      setAuth: (user, access, refresh) => {
        localStorage.setItem('access_token', access);
        localStorage.setItem('refresh_token', refresh);
        set({ user, accessToken: access });
      },

      setUser: (user) => set({ user }),

      setAccessToken: (access) => {
        localStorage.setItem('access_token', access);
        set({ accessToken: access });
      },

      logout: () => {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        set({ user: null, accessToken: null });
      },

      isAuthenticated: () => !!get().user && !!get().accessToken,
    }),
    {
      name: 'ajistat-auth',
      partialize: (state) => ({ user: state.user, accessToken: state.accessToken }),
    }
  )
);

const noopSubscribe = () => () => {};

/**
 * true setelah komponen ter-mount di browser. Halaman di-prerender (static
 * export) tanpa state login, jadi UI yang bergantung pada auth baru boleh
 * dirender setelah hydrate — mencegah hydration mismatch.
 */
export function useIsClient() {
  return useSyncExternalStore(noopSubscribe, () => true, () => false);
}

/** Validasi parameter ?next= agar tidak bisa dipakai untuk open redirect. */
export function safeNextPath(next: string | null | undefined, fallback = '/') {
  if (!next || !next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) return fallback;
  return next;
}
