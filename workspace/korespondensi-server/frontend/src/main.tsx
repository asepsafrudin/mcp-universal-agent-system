import {StrictMode} from 'react';
import {createRoot} from 'react-dom/client';
import axios from 'axios';
import App from './App.tsx';
import './index.css';

// 4000: Global interceptor untuk menyisipkan token autentikasi pada semua request axios.
// Token diambil dari localStorage (key `dashtu_user`) yang diisi saat login.
const TOKEN_KEY = 'dashtu_user';

axios.interceptors.request.use(
  (config) => {
    try {
      const raw = localStorage.getItem(TOKEN_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        const token = parsed?.access_token;
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
      }
    } catch {
      // abaikan jika localStorage tidak bisa dibaca
    }
    return config;
  },
  (error) => Promise.reject(error),
);

// Tangani 401 global: hapus sesi lalu arahkan ke halaman login.
axios.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && window.location.pathname !== '/login') {
      localStorage.removeItem('dashtu_user');
      // window.location.href = '/login'; // Bypassed for development
    }
    return Promise.reject(error);
  },
);

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
