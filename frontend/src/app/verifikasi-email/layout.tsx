import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Verifikasi Email',
  robots: { index: false, follow: false },
  // Jangan kirim URL bertoken ke situs lain lewat header Referer
  referrer: 'no-referrer',
};

export default function VerifikasiEmailLayout({ children }: { children: React.ReactNode }) {
  return children;
}
