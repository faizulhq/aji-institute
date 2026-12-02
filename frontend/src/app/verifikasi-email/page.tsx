'use client';

import Link from 'next/link';
import { Suspense, useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'next/navigation';
import { CheckCircle2, Loader2, XCircle } from 'lucide-react';
import { authApi, parseApiError } from '@/lib/api';
import { useAuthStore } from '@/lib/auth-store';
import type { AuthResponse } from '@/lib/types';
import { Alert, AuthShell, Field, PageSpinner, SubmitButton } from '@/components/auth/ui';

type Result =
  | { status: 'success'; data: AuthResponse }
  | { status: 'expired' | 'invalid' | 'error'; message: string };

// Token hanya sekali pakai. Simpan promise per token di level modul agar
// effect yang jalan dua kali (React StrictMode / remount) tidak mengirim
// request kedua yang pasti ditolak.
const verifications = new Map<string, Promise<Result>>();

function verifyOnce(token: string): Promise<Result> {
  let p = verifications.get(token);
  if (!p) {
    p = authApi.verifyEmail(token).then(
      ({ data }): Result => ({ status: 'success', data }),
      (err): Result => {
        const parsed = parseApiError(err);
        if (parsed.code === 'token_expired') return { status: 'expired', message: parsed.message };
        if (parsed.code === 'token_invalid') return { status: 'invalid', message: parsed.message };
        verifications.delete(token); // error jaringan/server: boleh dicoba lagi
        return { status: 'error', message: parsed.message };
      },
    );
    verifications.set(token, p);
  }
  return p;
}

function ResendForm() {
  const [email, setEmail] = useState('');
  const [state, setState] = useState<'idle' | 'sending' | 'sent'>('idle');
  const [error, setError] = useState('');

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setState('sending');
    setError('');
    try {
      await authApi.resendVerification(email.trim());
      setState('sent');
    } catch (err) {
      setError(parseApiError(err).message);
      setState('idle');
    }
  }

  if (state === 'sent') {
    return <Alert tone="success">Jika email terdaftar dan belum dikonfirmasi, link baru sudah dikirim. Cek inbox Anda.</Alert>;
  }
  return (
    <form onSubmit={onSubmit} className="space-y-3">
      {error && <Alert>{error}</Alert>}
      <Field label="Email akun Anda" type="email" autoComplete="email" required
        value={email} onChange={(e) => setEmail(e.target.value)} />
      <SubmitButton loading={state === 'sending'}>Kirim link baru</SubmitButton>
    </form>
  );
}

function VerifikasiEmail() {
  const params = useSearchParams();
  const token = params.get('token') ?? '';
  const setAuth = useAuthStore((s) => s.setAuth);
  const currentUser = useAuthStore((s) => s.user);
  const [result, setResult] = useState<Result | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!token) return;
    let active = true;
    verifyOnce(token).then((r) => {
      if (!active) return;
      if (r.status === 'success') setAuth(r.data.user, r.data.access, r.data.refresh);
      setResult(r);
    });
    return () => { active = false; };
  }, [token, attempt, setAuth]);

  if (!token) {
    return (
      <AuthShell title="Link tidak lengkap" subtitle="Buka link langsung dari email konfirmasi, atau minta link baru.">
        <ResendForm />
      </AuthShell>
    );
  }

  if (!result) {
    return (
      <AuthShell title="Memverifikasi email…">
        <div className="flex justify-center py-8"><Loader2 className="w-7 h-7 animate-spin text-[#1B3A8C]" /></div>
      </AuthShell>
    );
  }

  if (result.status === 'success') {
    return (
      <AuthShell title="Email terkonfirmasi">
        <div className="flex justify-center mb-4"><CheckCircle2 className="w-14 h-14 text-green-600" /></div>
        <p className="text-center text-gray-700 mb-6">
          Selamat datang, <strong>{result.data.user.name}</strong>! Akun Anda sudah aktif dan Anda sudah masuk.
        </p>
        <Link href="/" className="block text-center w-full bg-[#1B3A8C] hover:bg-[#162058] text-white font-semibold py-3 rounded-xl transition-colors">
          Lanjut ke Beranda
        </Link>
        <Link href="/bootcamp/" className="block text-center text-sm font-semibold text-[#2348A8] hover:underline mt-4">
          Lihat program pelatihan
        </Link>
      </AuthShell>
    );
  }

  // Token sudah dipakai, tapi user ini memang sudah login & terverifikasi
  if (result.status === 'invalid' && currentUser?.email_verified) {
    return (
      <AuthShell title="Email sudah terkonfirmasi">
        <p className="text-gray-700 mb-6">Akun Anda sudah aktif.</p>
        <Link href="/" className="block text-center w-full bg-[#1B3A8C] hover:bg-[#162058] text-white font-semibold py-3 rounded-xl">
          Ke Beranda
        </Link>
      </AuthShell>
    );
  }

  return (
    <AuthShell title={result.status === 'expired' ? 'Link kedaluwarsa' : 'Verifikasi gagal'}>
      <div className="flex justify-center mb-4"><XCircle className="w-12 h-12 text-red-500" /></div>
      <div className="mb-6"><Alert>{result.message}</Alert></div>
      {result.status === 'error' ? (
        <button onClick={() => { setResult(null); setAttempt((a) => a + 1); }}
          className="w-full bg-[#1B3A8C] hover:bg-[#162058] text-white font-semibold py-3 rounded-xl">
          Coba lagi
        </button>
      ) : (
        <>
          <p className="text-sm text-gray-600 mb-3">Akun sudah aktif? <Link href="/masuk/" className="font-semibold text-[#2348A8] hover:underline">Masuk di sini</Link>. Jika belum, minta link baru:</p>
          <ResendForm />
        </>
      )}
    </AuthShell>
  );
}

export default function VerifikasiEmailPage() {
  return (
    <Suspense fallback={<PageSpinner />}>
      <VerifikasiEmail />
    </Suspense>
  );
}
