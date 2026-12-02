'use client';

import Link from 'next/link';
import { Suspense, useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { MailCheck } from 'lucide-react';
import { authApi, parseApiError } from '@/lib/api';
import { Alert, AuthShell, PageSpinner } from '@/components/auth/ui';

const COOLDOWN_SEC = 60;

function CekEmail() {
  const params = useSearchParams();
  const email = params.get('email') ?? '';
  const initialFailed = params.get('gagal') === '1';

  const [cooldown, setCooldown] = useState(initialFailed ? 0 : COOLDOWN_SEC);
  const [sending, setSending] = useState(false);
  const [message, setMessage] = useState<{ tone: 'success' | 'error'; text: string } | null>(
    initialFailed
      ? { tone: 'error', text: 'Akun dibuat, tetapi email konfirmasi gagal terkirim. Klik "Kirim ulang" di bawah.' }
      : null,
  );

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  async function resend() {
    if (!email) return;
    setSending(true);
    setMessage(null);
    try {
      await authApi.resendVerification(email);
      setMessage({ tone: 'success', text: 'Link verifikasi baru sudah dikirim.' });
      setCooldown(COOLDOWN_SEC);
    } catch (err) {
      setMessage({ tone: 'error', text: parseApiError(err).message });
    } finally {
      setSending(false);
    }
  }

  return (
    <AuthShell title="Cek email Anda">
      <div className="flex justify-center mb-5">
        <div className="w-16 h-16 rounded-2xl bg-[#EEF2FB] flex items-center justify-center">
          <MailCheck className="w-8 h-8 text-[#1B3A8C]" />
        </div>
      </div>
      <p className="text-gray-700 text-[15px] leading-relaxed mb-2">
        Kami telah mengirim link konfirmasi ke{' '}
        {email ? <strong className="break-all">{email}</strong> : 'email Anda'}.
      </p>
      <p className="text-gray-500 text-sm leading-relaxed mb-6">
        Klik link tersebut untuk mengaktifkan akun. Link berlaku 24 jam. Tidak menemukannya? Periksa folder
        <em> Spam</em> atau <em>Promosi</em>.
      </p>

      {message && <div className="mb-4"><Alert tone={message.tone}>{message.text}</Alert></div>}

      {email && (
        <button
          type="button"
          onClick={resend}
          disabled={sending || cooldown > 0}
          className="w-full border border-[#1B3A8C] text-[#1B3A8C] hover:bg-[#EEF2FB] font-semibold py-3 rounded-xl
                     transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {sending ? 'Mengirim…' : cooldown > 0 ? `Kirim ulang (${cooldown} dtk)` : 'Kirim ulang link verifikasi'}
        </button>
      )}

      <p className="text-sm text-gray-600 text-center mt-6">
        Salah email? <Link href="/daftar/" className="font-semibold text-[#2348A8] hover:underline">Daftar ulang</Link>
        {' · '}
        <Link href={`/masuk/${email ? `?email=${encodeURIComponent(email)}` : ''}`}
          className="font-semibold text-[#2348A8] hover:underline">Masuk</Link>
      </p>
    </AuthShell>
  );
}

export default function CekEmailPage() {
  return (
    <Suspense fallback={<PageSpinner />}>
      <CekEmail />
    </Suspense>
  );
}
