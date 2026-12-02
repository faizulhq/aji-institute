'use client';

import Link from 'next/link';
import { Suspense, useEffect, useState, type FormEvent } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { authApi, parseApiError } from '@/lib/api';
import { safeNextPath, useAuthStore, useIsClient } from '@/lib/auth-store';
import { Alert, AuthShell, Field, OrDivider, PageSpinner, SubmitButton } from '@/components/auth/ui';
import { GoogleSignInButton, isGoogleSignInEnabled } from '@/components/auth/GoogleSignInButton';
import { useGoogleLogin } from '@/components/auth/useGoogleLogin';

function MasukForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNextPath(params.get('next'));
  const isClient = useIsClient();
  const user = useAuthStore((s) => s.user);
  const setAuth = useAuthStore((s) => s.setAuth);

  const [email, setEmail] = useState(params.get('email') ?? '');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [unverifiedEmail, setUnverifiedEmail] = useState<string | null>(null);
  const [resendState, setResendState] = useState<'idle' | 'sending' | 'sent'>('idle');

  const google = useGoogleLogin(next);

  // Sudah login → langsung lanjut
  useEffect(() => {
    if (isClient && user) router.replace(next);
  }, [isClient, user, next, router]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError('');
    setFieldErrors({});
    setUnverifiedEmail(null);
    try {
      const { data } = await authApi.login({ email, password });
      setAuth(data.user, data.access, data.refresh);
      router.replace(next);
    } catch (err) {
      const parsed = parseApiError(err);
      if (parsed.code === 'email_not_verified') {
        setUnverifiedEmail(typeof parsed.data?.email === 'string' ? parsed.data.email : email);
        setResendState('idle');
      } else {
        setError(parsed.message);
        setFieldErrors(parsed.fields);
      }
      setLoading(false);
    }
  }

  async function resend() {
    if (!unverifiedEmail) return;
    setResendState('sending');
    try {
      await authApi.resendVerification(unverifiedEmail);
      setResendState('sent');
    } catch (err) {
      setError(parseApiError(err).message);
      setResendState('idle');
    }
  }

  if (isClient && user) return <PageSpinner />;

  return (
    <AuthShell
      title="Masuk"
      subtitle="Masuk untuk mengakses kelas dan materi Anda."
      footer={<>Belum punya akun?{' '}
        <Link href={`/daftar/${next !== '/' ? `?next=${encodeURIComponent(next)}` : ''}`}
          className="font-semibold text-[#2348A8] hover:underline">Daftar sekarang</Link></>}
    >
      {isGoogleSignInEnabled() && (
        <>
          <GoogleSignInButton onCredential={google.onCredential} disabled={google.loading} />
          {google.error && <div className="mt-3"><Alert>{google.error}</Alert></div>}
          <OrDivider />
        </>
      )}

      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {unverifiedEmail && (
          <Alert tone="info">
            Email <strong>{unverifiedEmail}</strong> belum dikonfirmasi. Klik link di email yang kami kirim.{' '}
            {resendState === 'sent' ? (
              <span className="font-semibold">Link baru sudah dikirim — cek inbox &amp; folder spam.</span>
            ) : (
              <button type="button" onClick={resend} disabled={resendState === 'sending'}
                className="font-semibold underline disabled:opacity-60">
                {resendState === 'sending' ? 'Mengirim…' : 'Kirim ulang link verifikasi'}
              </button>
            )}
          </Alert>
        )}
        {error && <Alert>{error}</Alert>}

        <Field label="Email" type="email" name="email" autoComplete="email" required
          value={email} onChange={(e) => setEmail(e.target.value)} error={fieldErrors.email} />
        <Field label="Password" type="password" name="password" autoComplete="current-password" required
          value={password} onChange={(e) => setPassword(e.target.value)} error={fieldErrors.password} />
        <div className="flex justify-end -mt-2">
          <Link href={`/lupa-password/${email.trim() ? `?email=${encodeURIComponent(email.trim())}` : ''}`}
            className="text-sm font-semibold text-[#2348A8] hover:underline">
            Lupa password?
          </Link>
        </div>

        <SubmitButton loading={loading || google.loading}>Masuk</SubmitButton>
      </form>
    </AuthShell>
  );
}

export default function MasukPage() {
  return (
    <Suspense fallback={<PageSpinner />}>
      <MasukForm />
    </Suspense>
  );
}
