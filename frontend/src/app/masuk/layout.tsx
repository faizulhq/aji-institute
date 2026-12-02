import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Masuk',
  description: 'Masuk ke akun Aji Institute Anda.',
  robots: { index: false, follow: false },
};

export default function MasukLayout({ children }: { children: React.ReactNode }) {
  return children;
}
