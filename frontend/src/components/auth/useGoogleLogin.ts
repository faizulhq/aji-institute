'use client';

import { useCallback, useState } from 'react';
import { useRouter } from 'next/navigation';
import { authApi, parseApiError } from '@/lib/api';
import { useAuthStore } from '@/lib/auth-store';

/** Kirim credential Google ke backend, simpan sesi, lalu arahkan ke `next`. */
export function useGoogleLogin(next: string) {
  const router = useRouter();
  const setAuth = useAuthStore((s) => s.setAuth);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const onCredential = useCallback(async (credential: string) => {
    setLoading(true);
    setError('');
    try {
      const { data } = await authApi.google(credential);
      setAuth(data.user, data.access, data.refresh);
      router.replace(next);
    } catch (err) {
      setError(parseApiError(err).message || 'Login dengan Google gagal.');
      setLoading(false);
    }
  }, [next, router, setAuth]);

  return { onCredential, loading, error };
}
