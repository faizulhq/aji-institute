'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { ChevronDown, LogIn, LogOut } from 'lucide-react';
import { useAuthStore, useIsClient } from '@/lib/auth-store';
import { cn } from '@/lib/utils';

const AUTH_PAGES = ['/masuk', '/daftar', '/cek-email', '/verifikasi-email', '/lupa-password', '/reset-password'];

/** Link ke /masuk yang membawa halaman saat ini sebagai ?next= */
export function loginHref(pathname: string) {
  const onAuthPage = AUTH_PAGES.some((p) => pathname.startsWith(p));
  return onAuthPage || pathname === '/' ? '/masuk/' : `/masuk/?next=${encodeURIComponent(pathname)}`;
}

/** Tombol Masuk / menu akun untuk navbar desktop. */
export function UserMenu() {
  const isClient = useIsClient();
  const pathname = usePathname();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  // Placeholder selebar tombol agar layout tidak bergeser saat hydrate
  if (!isClient) return <div className="hidden sm:block w-[74px]" aria-hidden />;

  if (!user) {
    return (
      <Link href={loginHref(pathname)}
        className="hidden sm:flex items-center gap-1.5 border border-white/30 hover:bg-white/10 text-white text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors">
        <LogIn className="w-3.5 h-3.5" /> Masuk
      </Link>
    );
  }

  return (
    <div ref={ref} className="relative hidden sm:block">
      <button onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open}
        className="flex items-center gap-1 rounded-full pl-0.5 pr-1.5 py-0.5 hover:bg-white/10 transition-colors">
        <span className="w-8 h-8 rounded-full bg-[#F0A500] text-[#162058] text-xs font-bold flex items-center justify-center">
          {user.avatar || user.name.slice(0, 1).toUpperCase()}
        </span>
        <ChevronDown className={cn('w-3.5 h-3.5 text-white/70 transition-transform', open && 'rotate-180')} />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-full mt-2 w-60 bg-[#0d1632] border border-white/15 rounded-2xl shadow-2xl py-2 z-50">
          <div className="px-4 py-2.5 border-b border-white/10 mb-1">
            <p className="text-white text-sm font-semibold truncate">{user.name}</p>
            <p className="text-white/50 text-xs truncate">{user.email}</p>
          </div>
          <button role="menuitem" onClick={() => { logout(); setOpen(false); }}
            className="w-full flex items-center gap-2.5 px-4 py-2.5 text-sm text-white/70 hover:text-white hover:bg-white/8 transition-colors">
            <LogOut className="w-4 h-4" /> Keluar
          </button>
        </div>
      )}
    </div>
  );
}

/** Bagian akun di menu mobile. */
export function MobileUserSection({ onNavigate }: { onNavigate: () => void }) {
  const isClient = useIsClient();
  const pathname = usePathname();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  if (!isClient) return null;

  if (!user) {
    return (
      <div className="grid grid-cols-2 gap-2">
        <Link href={loginHref(pathname)} onClick={onNavigate}
          className="flex items-center justify-center gap-2 border border-white/25 text-white font-semibold py-2.5 rounded-xl text-sm">
          <LogIn className="w-4 h-4" /> Masuk
        </Link>
        <Link href="/daftar/" onClick={onNavigate}
          className="flex items-center justify-center bg-white/10 text-white font-semibold py-2.5 rounded-xl text-sm">
          Daftar Akun
        </Link>
      </div>
    );
  }

  return (
    <div className="flex items-center gap-3 px-1">
      <span className="w-9 h-9 rounded-full bg-[#F0A500] text-[#162058] text-xs font-bold flex items-center justify-center shrink-0">
        {user.avatar || user.name.slice(0, 1).toUpperCase()}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-white text-sm font-semibold truncate">{user.name}</p>
        <p className="text-white/50 text-xs truncate">{user.email}</p>
      </div>
      <button onClick={() => { logout(); onNavigate(); }}
        className="flex items-center gap-1.5 text-white/70 hover:text-white text-sm px-2 py-1.5 rounded-lg hover:bg-white/8">
        <LogOut className="w-4 h-4" /> Keluar
      </button>
    </div>
  );
}
