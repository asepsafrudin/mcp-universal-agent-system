/**
 * Zustand Store untuk Dashboard
 * Mengelola state global untuk metrics dan chart data
 */

import { create } from 'zustand';
import { api } from '../lib/api';
import type { Metrics, UserMetrics, ChartDataItem, Activity } from '../types/dashboard';

interface DashboardState {
  // State
  metrics: Metrics | UserMetrics | null;
  chartData: ChartDataItem[];
  activities: Activity[];
  isLoading: boolean;
  error: string | null;
  lastFetched: number | null;

  // Actions
  fetchMetrics: () => Promise<void>;
  fetchUserMetrics: () => Promise<void>;
  refresh: () => Promise<void>;
  refreshUser: () => Promise<void>;
  reset: () => void;
}

// Cache duration: 5 minutes
const CACHE_DURATION = 5 * 60 * 1000;

export const useDashboardStore = create<DashboardState>((set, get) => ({
  // Initial state
  metrics: null,
  chartData: [],
  activities: [],
  isLoading: false,
  error: null,
  lastFetched: null,

  // Fetch global metrics (overview admin)
  fetchMetrics: async () => {
    const state = get();

    if (state.lastFetched && Date.now() - state.lastFetched < CACHE_DURATION) {
      return;
    }

    set({ isLoading: true, error: null });
    try {
      const res = await api.get('/dashboard/metrics');
      set({
        metrics: res.data.metrics,
        chartData: res.data.chart_data,
        activities: res.data.activities || [],
        lastFetched: Date.now(),
        isLoading: false,
      });
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Gagal memuat data';
      set({
        error: errorMessage,
        isLoading: false,
      });
      throw error;
    }
  },

  // Fetch user-scoped metrics (dashboard logged-in user)
  fetchUserMetrics: async () => {
    const state = get();

    if (state.lastFetched && Date.now() - state.lastFetched < CACHE_DURATION) {
      return;
    }

    set({ isLoading: true, error: null });
    try {
      const res = await api.get('/dashboard/summary');
      set({
        // Prioritaskan metrics (UserMetrics shape) atas stats (legacy aggregate)
        metrics: res.data.metrics || res.data.stats || null,
        chartData: res.data.chart_data || [],
        activities: res.data.activities || [],
        lastFetched: Date.now(),
        isLoading: false,
      });
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Gagal memuat data';
      set({
        error: errorMessage,
        isLoading: false,
      });
      throw error;
    }
  },

  // Force refresh global metrics
  refresh: async () => {
    set({ lastFetched: null });
    await get().fetchMetrics();
  },

  // Force refresh user metrics
  refreshUser: async () => {
    set({ lastFetched: null });
    await get().fetchUserMetrics();
  },

  // Reset state
  reset: () => {
    set({
      metrics: null,
      chartData: [],
      activities: [],
      isLoading: false,
      error: null,
      lastFetched: null,
    });
  },
}));