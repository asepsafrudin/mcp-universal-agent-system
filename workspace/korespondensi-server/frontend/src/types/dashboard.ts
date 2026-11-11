/**
 * Type definitions untuk Dashboard
 * File ini berisi semua interface yang digunakan di Dashboard
 */

export interface Metrics {
  // Disposisi PUU Live Stats
  total_disposisi?: number;
  disposisi_belum_proses?: number;
  disposisi_dalam_proses?: number;
  disposisi_selesai?: number;

  // Korespondensi Live Stats
  total_surat?: number;
  total_surat_masuk?: number;
  surat_eksternal?: number;
  surat_internal?: number;
  surat_keluar_puu?: number;
  total_surat_keluar?: number;
  surat_substansi_puu?: number;
  total_laporan?: number;
  total_arsip_raw?: number;
  total_agenda?: number;
  tindak_lanjut_pending?: number;
}

export interface ChartDataItem {
  bidang: string;
  jumlah: number;
}

export interface Activity {
  id: string;
  text: string;
  time: string;
  icon: string;
  color: string;
  status?: string;
}

export interface DashboardResponse {
  metrics: Metrics;
  chart_data: ChartDataItem[];
  activities?: Activity[];
}

export interface UserMetrics {
  // Disposisi Live Stats
  total_disposisi?: number;
  disposisi_belum_proses?: number;
  disposisi_dalam_proses?: number;
  disposisi_selesai?: number;

  // Korespondensi Counts
  total_surat_masuk?: number;
  surat_eksternal?: number;
  surat_internal?: number;
  surat_keluar_puu?: number;
  surat_substansi_puu?: number;
  total_arsip_raw?: number;

  // Legacy/Scoped
  surat_masuk_untuk_saya: number;
  surat_keluar_saya: number;
  agenda_saya: number;
  tindak_lanjut_pending_saya: number;
  kegiatan_bidang_saya: number;
  laporan_saya: number;
}

export interface UserDashboardResponse {
  metrics: UserMetrics;
  chart_data: ChartDataItem[];
  activities: Activity[];
}

export interface StatCardData {
  title: string;
  value: number;
  subtitle?: string;
  icon: React.ComponentType<{ className?: string; size?: number }>;
  color: string;
  bg: string;
  trend?: string;
  trendUp?: boolean | null;
  link?: string;
}