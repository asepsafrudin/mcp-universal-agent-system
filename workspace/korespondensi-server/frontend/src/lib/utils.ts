import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/**
 * Membaca role user yang sedang login dari localStorage.
 * Struktur data bisa `{ user: {...}, access_token }` ataupun flat `{ nama, role }`.
 */
export function getCurrentUserRole(): string {
  try {
    const raw = localStorage.getItem('dashtu_user');
    if (!raw) return '';
    const obj = JSON.parse(raw);
    const user = obj?.user || obj || {};
    return (user?.role || '').toLowerCase();
  } catch {
    return '';
  }
}

/**
 * Membaca subdit_scope user yang sedang login (khusus role 'op_subdit').
 * Kembalikan string scope seperti 'SD.I', 'SD.II', dst, atau '' bila tidak ada.
 */
export function getCurrentUserSubdit(): string {
  try {
    const raw = localStorage.getItem('dashtu_user');
    if (!raw) return '';
    const obj = JSON.parse(raw);
    const user = obj?.user || obj || {};
    return user?.subdit_scope || user?.subdit || '';
  } catch {
    return '';
  }
}

export function formatDateID(d?: string | null): string {
  if (!d || d === '-' || d === 'None') return '-';
  try {
    return new Date(d).toLocaleDateString('id-ID', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
    });
  } catch {
    return d;
  }
}

export function formatDateTimeID(d?: string | null): string {
  if (!d || d === '-' || d === 'None') return '-';
  try {
    return new Date(d).toLocaleString('id-ID', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return d;
  }
}
