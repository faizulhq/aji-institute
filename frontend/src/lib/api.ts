import axios, { isAxiosError, type InternalAxiosRequestConfig } from 'axios';
import { useAuthStore } from './auth-store';
import type { AuthResponse, RegisterResponse, User } from './types';

/**
 * Pilih base URL API:
 * - Browser (termasuk via Cloudflare HTTPS): gunakan SAME-ORIGIN /api
 *   → Next.js akan proxy ke Django di server-side (aman, tidak ada mixed-content)
 * - SSR di server: langsung ke Django localhost
 */
function getApiBase(): string {
  // Override opsional. Konvensi yang sama dengan komponen lain:
  // NEXT_PUBLIC_API_URL = host backend TANPA /api (mis. http://localhost:8010)
  const override = process.env.NEXT_PUBLIC_API_URL;
  if (override && override !== '/api') return `${override.replace(/\/$/, '')}/api`;
  // Gunakan backend lokal (Django) saat development agar perubahan lokal terbaca
  if (process.env.NODE_ENV === 'development') {
    return 'http://localhost:8000/api';
  }
  return 'https://api.aji-institute.com/api';
}

const api = axios.create({
  // Tidak ada baseURL statis — di-set dinamis di interceptor
  headers: { 'Content-Type': 'application/json' },
  withCredentials: false,
});

// ─── Request interceptor: set baseURL + JWT token ─────────────
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  // Set baseURL setiap request (penting: instance dibuat saat SSR tapi dipakai di browser)
  config.baseURL = getApiBase();

  // Attach JWT token jika ada
  if (typeof window !== 'undefined' && !(config as { _skipAuth?: boolean })._skipAuth) {
    const token = localStorage.getItem('access_token');
    if (token) config.headers.set('Authorization', `Bearer ${token}`);
  }

  return config;
});

// ─── Response interceptor: auto-refresh JWT ───────────────────
// Satu proses refresh dipakai bersama oleh semua request yang kena 401.
let refreshing: Promise<string> | null = null;

function refreshAccessToken(): Promise<string> {
  if (!refreshing) {
    refreshing = (async () => {
      const refresh = localStorage.getItem('refresh_token');
      if (!refresh) throw new Error('No refresh token');
      const { data } = await axios.post(`${getApiBase()}/auth/refresh/`, { refresh });
      // ROTATE_REFRESH_TOKENS=True → backend mengirim refresh token baru
      if (data.refresh) localStorage.setItem('refresh_token', data.refresh);
      useAuthStore.getState().setAccessToken(data.access);
      return data.access as string;
    })().finally(() => {
      refreshing = null;
    });
  }
  return refreshing;
}

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    const original = err.config;
    const hadToken = !!(original?.headers?.get?.('Authorization') ?? original?.headers?.Authorization);
    if (err.response?.status === 401 && original && hadToken && !original._retry) {
      original._retry = true;
      try {
        const access = await refreshAccessToken();
        original.headers['Authorization'] = `Bearer ${access}`;
        return api(original);
      } catch {
        // Sesi habis: bersihkan login, lalu ulangi request TANPA token agar
        // halaman publik tetap jalan (token kedaluwarsa membuat endpoint
        // publik pun membalas 401). Halaman member menangani sendiri
        // redirect ke /masuk.
        useAuthStore.getState().logout();
        if (typeof original.headers?.delete === 'function') original.headers.delete('Authorization');
        else delete original.headers['Authorization'];
        original._skipAuth = true;
        return api(original);
      }
    }
    return Promise.reject(err);
  }
);

// ─── Auth ─────────────────────────────────────────────────────
export const authApi = {
  register: (data: { email: string; name: string; phone?: string; password: string }) =>
    api.post<RegisterResponse>('/auth/register/', data),
  login: (data: { email: string; password: string }) =>
    api.post<AuthResponse>('/auth/login/', data),
  google: (credential: string) =>
    api.post<AuthResponse>('/auth/google/', { credential }),
  verifyEmail: (token: string) =>
    api.post<AuthResponse>('/auth/verify-email/', { token }),
  resendVerification: (email: string) =>
    api.post<{ detail: string }>('/auth/resend-verification/', { email }),
  requestPasswordReset: (email: string) =>
    api.post<{ detail: string }>('/auth/password/reset/', { email }),
  confirmPasswordReset: (data: { uid: string; token: string; new_password: string }) =>
    api.post<AuthResponse>('/auth/password/reset/confirm/', data),
  me: () => api.get<User>('/auth/me/'),
};

/**
 * Ubah error axios dari DRF menjadi pesan umum + error per field.
 * DRF mengirim {field: [msg]}, {non_field_errors: [msg]} atau {detail, code}.
 */
export function parseApiError(err: unknown): {
  message: string;
  code?: string;
  status?: number;
  fields: Record<string, string>;
  data?: Record<string, unknown>;
} {
  const fields: Record<string, string> = {};
  if (!isAxiosError(err)) return { message: 'Terjadi kesalahan. Coba lagi.', fields };
  const status = err.response?.status;
  const data = err.response?.data as Record<string, unknown> | undefined;

  if (!err.response) {
    return { message: 'Tidak dapat terhubung ke server. Periksa koneksi internet Anda.', fields };
  }
  if (status === 429) {
    return { message: 'Terlalu banyak percobaan. Silakan tunggu beberapa saat lalu coba lagi.', status, fields };
  }

  let message = '';
  if (data && typeof data === 'object') {
    for (const [key, value] of Object.entries(data)) {
      if (key === 'detail' || key === 'non_field_errors') {
        message = Array.isArray(value) ? value.join(' ') : String(value);
      } else if (Array.isArray(value)) {
        // Hanya array yang merupakan error per field (mis. {"password": ["..."]});
        // string biasa seperti "code"/"email" di respons 403 adalah metadata.
        fields[key] = value.join(' ');
      }
    }
  }
  if (!message && Object.keys(fields).length === 0) {
    message = status && status >= 500 ? 'Server sedang bermasalah. Coba lagi nanti.' : 'Terjadi kesalahan. Coba lagi.';
  }
  return {
    message,
    code: typeof data?.code === 'string' ? data.code : undefined,
    status,
    fields,
    data,
  };
}

// ─── Programs ─────────────────────────────────────────────────────
export const programsApi = {
  list: (params?: { type?: string; search?: string; featured?: boolean }) =>
    api.get('/programs/', { params }),
  detail: (slug: string) => api.get(`/programs/${slug}/`),
  testimonials: () => api.get('/programs/testimonials/all/'),
};

// ─── Blog ───────────────────────────────────────────────────────────
export const blogApi = {
  list: (params?: { category?: string }) =>
    api.get('/blog/', { params }),
};

// ─── Announcements ──────────────────────────────────────────────
export const announcementsApi = {
  active: () => api.get('/announcements/'),
};

// ─── Riset Projects ───────────────────────────────────────────
export const risetApi = {
  list: (params?: { featured?: boolean }) =>
    api.get('/riset/', { params }),
};

// ─── CMS ──────────────────────────────────────────────────────
export const cmsApi = {
  config: () => api.get('/cms/config/'),
  teams: () => api.get('/cms/teams/'),
  banners: () => api.get('/cms/banners/'),
  testimonials: () => api.get('/cms/testimonials/'),
  tools: () => api.get('/cms/tools/'),
  videos: () => api.get('/cms/videos/'),
};

// ─── Cart ─────────────────────────────────────────────────────
export const cartApi = {
  get: () => api.get('/cart/'),
  add: (program_id: number) => api.post('/cart/', { program_id }),
  remove: (item_id: number) => api.delete(`/cart/${item_id}/`),
};

// ─── Orders ───────────────────────────────────────────────────
export const ordersApi = {
  checkout: (notes?: string) => api.post('/checkout/', { notes }),
  list: () => api.get('/orders/'),
};

export default api;
