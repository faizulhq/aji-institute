import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Daftar Akun',
  description: 'Buat akun Aji Institute untuk mengakses kelas, rekaman, dan materi pelatihan.',
  robots: { index: false, follow: false },
};

export default function DaftarLayout({ children }: { children: React.ReactNode }) {
  return children;
}
