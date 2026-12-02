import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Cek Email Anda',
  robots: { index: false, follow: false },
};

export default function CekEmailLayout({ children }: { children: React.ReactNode }) {
  return children;
}
