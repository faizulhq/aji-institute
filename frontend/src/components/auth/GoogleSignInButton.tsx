'use client';

import Script from 'next/script';
import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Tombol "Sign in with Google" (Google Identity Services).
 * Browser menerima ID token (credential) → diteruskan ke onCredential, yang
 * mengirimnya ke backend /api/auth/google/ untuk diverifikasi.
 *
 * Client ID di-bake saat build: NEXT_PUBLIC_GOOGLE_CLIENT_ID.
 * Origin (https://aji-institute.com, http://localhost:3003, …) harus terdaftar
 * di "Authorized JavaScript origins" pada Google Cloud Console.
 */

const CLIENT_ID = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID ?? '';

interface GoogleCredentialResponse { credential: string }
interface GoogleAccountsId {
  initialize(config: {
    client_id: string;
    callback: (res: GoogleCredentialResponse) => void;
    ux_mode?: 'popup' | 'redirect';
    auto_select?: boolean;
    cancel_on_tap_outside?: boolean;
    context?: 'signin' | 'signup' | 'use';
    itp_support?: boolean;
    use_fedcm_for_button?: boolean;
  }): void;
  renderButton(parent: HTMLElement, options: Record<string, unknown>): void;
}
declare global {
  interface Window { google?: { accounts: { id: GoogleAccountsId } } }
}

export function isGoogleSignInEnabled() {
  return CLIENT_ID.length > 0;
}

export function GoogleSignInButton({ onCredential, context = 'signin', disabled }: {
  onCredential: (credential: string) => void;
  context?: 'signin' | 'signup';
  disabled?: boolean;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const callbackRef = useRef(onCredential);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    callbackRef.current = onCredential;
  }, [onCredential]);

  const render = useCallback(() => {
    const gsi = window.google?.accounts?.id;
    const el = containerRef.current;
    if (!gsi || !el) return;
    gsi.initialize({
      client_id: CLIENT_ID,
      callback: (res) => callbackRef.current(res.credential),
      ux_mode: 'popup',
      context,
      itp_support: true,
      use_fedcm_for_button: true,
    });
    el.innerHTML = '';
    gsi.renderButton(el, {
      type: 'standard',
      theme: 'outline',
      size: 'large',
      shape: 'pill',
      text: context === 'signup' ? 'signup_with' : 'signin_with',
      logo_alignment: 'center',
      locale: 'id',
      width: Math.min(400, Math.max(200, el.clientWidth || 320)),
    });
  }, [context]);

  if (!CLIENT_ID) {
    if (process.env.NODE_ENV === 'development') {
      return (
        <p className="text-xs text-center text-gray-400">
          Login Google nonaktif: set <code>NEXT_PUBLIC_GOOGLE_CLIENT_ID</code> di <code>.env.local</code>.
        </p>
      );
    }
    return null;
  }

  return (
    <>
      <Script
        src="https://accounts.google.com/gsi/client"
        strategy="afterInteractive"
        onReady={render}
        onError={() => setFailed(true)}
      />
      <div className={disabled ? 'pointer-events-none opacity-60' : undefined}>
        <div ref={containerRef} className="flex justify-center min-h-[44px]" />
      </div>
      {failed && (
        <p className="text-xs text-center text-red-600 mt-2">
          Gagal memuat tombol Google. Periksa koneksi atau ekstensi pemblokir iklan.
        </p>
      )}
    </>
  );
}
