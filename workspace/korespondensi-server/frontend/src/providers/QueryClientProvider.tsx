/**
 * React Query Client Provider
 * Mengelola caching dan data fetching untuk seluruh aplikasi
 */

import { QueryClient, QueryClientProvider as ReactQueryProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';

// Create Query Client dengan default options
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5 * 60 * 1000, // 5 minutes - data dianggap stale setelah 5 menit
      retry: 2, // Retry 2 kali sebelum error
      refetchOnWindowFocus: false, // Jangan refetch saat window focus
      refetchOnReconnect: true, // Refetch saat reconnect
    },
    mutations: {
      retry: 1,
    },
  },
});

interface QueryClientProviderProps {
  children: ReactNode;
}

export function QueryClientProvider({ children }: QueryClientProviderProps) {
  return (
    <ReactQueryProvider client={queryClient}>
      {children}
    </ReactQueryProvider>
  );
}

export { queryClient };