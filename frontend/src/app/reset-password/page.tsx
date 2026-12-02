'use client';

import Link from 'next/link';
import { Suspense, useState, type FormEvent } from 'react';
import { useSearchParams } from 'next/navigation';
import { CheckCircle2 } from 'lucide-react';
import { authApi, parseApiError } from '@/lib/api';
import { useAuthStore } from '@/lib/auth-store';
import { Alert, AuthShell, Field, PageSpinner, SubmitButton } from '@/components/auth/ui';

function ResetPassword() {
  const params = useSearchParams();
  const uid = params.get('uid') ?? '';
  const token = params.get('token') ?? '';
  const setAuth = useAuthStore((s) => s.setAuth);

  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [linkInvalid, setLinkInvalid] = useState(!uid || !token);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [doneName, setDoneName] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    if (password.length < 8) errs.new_password = 'Password minimal 8 karakter.';
    if (confirm !== password) errs.confirm = 'Konfirmasi password tidak sama.';
    setFieldErrors(errs);
    setError('');
    if (Object.keys(errs).length) return;

    setLoading(true);
    try {
      const { data } = await authApi.confirmPasswordReset({ uid, token, new_password: password });
      setAuth(data.user, data.access, data.refresh);
      setDoneName(data.user.name);
    } catch (err) {
      const parsed = parseApiError(err);
      if (parsed.code === 'token_invalid') setLinkInvalid(true);
      else {
        setError(parsed.message);
        setFieldErrors(parsed.fields);
      }
    } finally {
      setLoading(false);
    }
  }

  if (doneName !== null) {
    return (
      <AuthShell title="Password diperbarui">
        <div className="flex justify-center mb-4"><CheckCircle2 className="w-14 h-14 text-green-600" /></div>
        <p className="text-center text-gray-700 mb-6">
          Password baru tersimpan. Anda sudah masuk sebagai <strong>{doneName}</strong>.
        </p>
        <Link href="/" className="block text-center w-full bg-[#1B3A8C] hover:bg-[#162058] text-white font-semibold py-3 rounded-xl transition-colors">
          Lanjut ke Beranda
        </Link>
      </AuthShell>
    );
  }

  if (linkInvalid) {
    return (
      <AuthShell title="Link tidak berlaku">
        <div className="mb-6">
          <Alert>
            Link reset password tidak valid, sudah digunakan, atau kedaluwarsa (berlaku 1 jam). Silakan minta link baru.
          </Alert>
        </div>
        <Link href="/lupa-password/" className="block text-center w-full bg-[#1B3A8C] hover:bg-[#162058] text-white font-semibold py-3 rounded-xl transition-colors">
          Minta link baru
        </Link>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Buat password baru" subtitle="Masukkan password baru untuk akun Anda.">
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error && <Alert>{error}</Alert>}
        <Field label="Password baru" type="password" name="new-password" autoComplete="new-password" required
          value={password} onChange={(e) => setPassword(e.target.value)} error={fieldErrors.new_password}
          hint="Minimal 8 karakter, jangan hanya angka atau password umum." />
        <Field label="Ulangi password baru" type="password" name="confirm-password" autoComplete="new-password" required
          value={confirm} onChange={(e) => setConfirm(e.target.value)} error={fieldErrors.confirm} />
        <SubmitButton loading={loading}>Simpan password</SubmitButton>
      </form>
    </AuthShell>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<PageSpinner />}>
      <ResetPassword />
    </Suspense>
  );
}
