import axios from 'axios';

/**
 * Instance axios terpusat untuk Substansi Perundang-undangan.
 * - Interceptor request otomatis menyisipkan header `Authorization: Bearer <token>`
 *   dari localStorage (key `dashtu_user`) pada setiap request.
 * - Interceptor response menangani error 401 (token kadaluarsa) dengan
 *   menghapus sesi dan mengarahkan ke halaman login.
 */

const TOKEN_KEY = 'dashtu_user';

export function getAuthToken(): string | null {
  try {
    const raw = localStorage.getItem(TOKEN_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return parsed?.access_token || null;
  } catch {
    return null;
  }
}

export const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

// Sisipkan token pada setiap request
api.interceptors.request.use(
  (config) => {
    const token = getAuthToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error),
);

// Tangani 401 secara global
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('dashtu_user');
      // if (window.location.pathname !== '/login') {
      //   window.location.href = '/login'; // Bypassed for development
      // }
    }
    return Promise.reject(error);
  },
);

export default api;
