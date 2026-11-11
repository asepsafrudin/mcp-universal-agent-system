/**
 * Toast Provider untuk notifikasi user feedback
 * Menggunakan sonner untuk toast notifications
 */

import { Toaster } from 'sonner';

export function ToastProvider() {
  return (
    <Toaster
      position="top-right"
      expand={false}
      richColors
      closeButton
      toastOptions={{
        style: {
          background: 'rgb(15 23 42)',
          border: '1px solid rgb(51 65 85)',
          color: 'rgb(226 232 240)',
        },
        className: 'toast-custom',
      }}
    />
  );
}