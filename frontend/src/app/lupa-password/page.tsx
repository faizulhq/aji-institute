'use client';

import Link from 'next/link';
import { Suspense, useState, type FormEvent } from 'react';
import { useSearchParams } from 'next/navigation';
import { MailCheck } from 'lucide-react';
import { authApi, parseApiError } from '@/lib/api';
import { Alert, AuthShell, Field, PageSpinner, SubmitButton } from '@/components/auth/ui';

function LupaPassword() {
  const params = useSearchParams();
  const [email, setEmail] = useState(params.get('email') ?? '');
  const [loading, setLoading] = useState(false);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [fieldError, setFieldError] = useState('');

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!email.trim()) {
      setFieldError('Email wajib diisi.');
      return;
    }
    setLoading(true);
    setError('');
    setFieldError('');
    try {
      await authApi.requestPasswordReset(email.trim());
      setSentTo(email.trim());
    } catch (err) {
      const parsed = parseApiError(err);
      setError(parsed.message);
      setFieldError(parsed.fields.email ?? '');
    } finally {
      setLoading(false);
    }
  }

  if (sentTo) {
    return (
      <AuthShell title="Cek email Anda">
        <div className="flex justify-center mb-5">
          <div className="w-16 h-16 rounded-2xl bg-[#EEF2FB] flex items-center justify-center">
            <MailCheck className="w-8 h-8 text-[#1B3A8C]" />
          </div>
        </div>
        <p className="text-gray-700 text-[15px] leading-relaxed mb-2">
          Jika <strong className="break-all">{sentTo}</strong> terdaftar, kami telah mengirim link untuk membuat
          password baru.
        </p>
        <p className="text-gray-500 text-sm leading-relaxed mb-6">
          Link berlaku 1 jam. Tidak menemukannya? Periksa folder <em>Spam</em> atau <em>Promosi</em>.
        </p>
        <button type="button" onClick={() => setSentTo(null)}
          className="w-full border border-[#1B3A8C] text-[#1B3A8C] hover:bg-[#EEF2FB] font-semibold py-3 rounded-xl transition-colors">
          Kirim ke email lain
        </button>
        <p className="text-sm text-gray-600 text-center mt-6">
          <Link href="/masuk/" className="font-semibold text-[#2348A8] hover:underline">Kembali ke halaman masuk</Link>
        </p>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Lupa password"
      subtitle="Masukkan email akun Anda. Kami akan mengirim link untuk membuat password baru."
      footer={<>Ingat password?{' '}
        <Link href="/masuk/" className="font-semibold text-[#2348A8] hover:underline">Masuk</Link></>}
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        {error && <Alert>{error}</Alert>}
        <Field label="Email" type="email" name="email" autoComplete="email" required
          value={email} onChange={(e) => setEmail(e.target.value)} error={fieldError} />
        <SubmitButton loading={loading}>Kirim link reset</SubmitButton>
      </form>
    </AuthShell>
  );
}

export default function LupaPasswordPage() {
  return (
    <Suspense fallback={<PageSpinner />}>
      <LupaPassword />
    </Suspense>
  );
}
