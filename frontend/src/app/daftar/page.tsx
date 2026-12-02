'use client';

import Link from 'next/link';
import { Suspense, useEffect, useState, type FormEvent } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { authApi, parseApiError } from '@/lib/api';
import { safeNextPath, useAuthStore, useIsClient } from '@/lib/auth-store';
import { Alert, AuthShell, Field, OrDivider, PageSpinner, SubmitButton } from '@/components/auth/ui';
import { GoogleSignInButton, isGoogleSignInEnabled } from '@/components/auth/GoogleSignInButton';
import { useGoogleLogin } from '@/components/auth/useGoogleLogin';

function DaftarForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNextPath(params.get('next'));
  const isClient = useIsClient();
  const user = useAuthStore((s) => s.user);

  const [form, setForm] = useState({ name: '', email: '', phone: '', password: '' });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  const google = useGoogleLogin(next);

  useEffect(() => {
    if (isClient && user) router.replace(next);
  }, [isClient, user, next, router]);

  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm((f) => ({ ...f, [key]: e.target.value }));

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (!form.name.trim()) errs.name = 'Nama wajib diisi.';
    if (!form.email.trim()) errs.email = 'Email wajib diisi.';
    if (form.password.length < 8) errs.password = 'Password minimal 8 karakter.';
    setFieldErrors(errs);
    setError('');
    if (Object.keys(errs).length) return;

    setLoading(true);
    try {
      const { data } = await authApi.register({
        name: form.name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || undefined,
        password: form.password,
      });
      const q = new URLSearchParams({ email: data.email });
      if (!data.email_sent) q.set('gagal', '1');
      router.push(`/cek-email/?${q.toString()}`);
    } catch (err) {
      const parsed = parseApiError(err);
      setError(parsed.message);
      setFieldErrors(parsed.fields);
      setLoading(false);
    }
  }

  if (isClient && user) return <PageSpinner />;

  return (
    <AuthShell
      title="Buat Akun"
      subtitle="Daftar untuk mengakses kelas, rekaman sesi, dan materi pelatihan Aji Institute."
      footer={<>Sudah punya akun?{' '}
        <Link href={`/masuk/${next !== '/' ? `?next=${encodeURIComponent(next)}` : ''}`}
          className="font-semibold text-[#2348A8] hover:underline">Masuk</Link></>}
    >
      {isGoogleSignInEnabled() && (
        <>
          <GoogleSignInButton context="signup" onCredential={google.onCredential} disabled={google.loading} />
          {google.error && <div className="mt-3"><Alert>{google.error}</Alert></div>}
          <OrDivider />
        </>
      )}

      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error && <Alert>{error}</Alert>}

        <Field label="Nama lengkap" name="name" autoComplete="name" required maxLength={150}
          value={form.name} onChange={set('name')} error={fieldErrors.name}
          hint="Nama ini akan tercetak di sertifikat." />
        <Field label="Email" type="email" name="email" autoComplete="email" required
          value={form.email} onChange={set('email')} error={fieldErrors.email} />
        <Field label="No. WhatsApp (opsional)" type="tel" name="phone" autoComplete="tel" maxLength={20}
          placeholder="08xxxxxxxxxx" value={form.phone} onChange={set('phone')} error={fieldErrors.phone} />
        <Field label="Password" type="password" name="password" autoComplete="new-password" required
          value={form.password} onChange={set('password')} error={fieldErrors.password}
          hint="Minimal 8 karakter, jangan hanya angka atau password umum." />

        <SubmitButton loading={loading || google.loading}>Daftar</SubmitButton>
        <p className="text-xs text-gray-500 text-center leading-relaxed">
          Kami akan mengirim link konfirmasi ke email Anda.
        </p>
      </form>
    </AuthShell>
  );
}

export default function DaftarPage() {
  return (
    <Suspense fallback={<PageSpinner />}>
      <DaftarForm />
    </Suspense>
  );
}
