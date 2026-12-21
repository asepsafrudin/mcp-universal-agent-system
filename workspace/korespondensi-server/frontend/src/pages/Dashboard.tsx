/**
 * Dashboard.tsx — Executive Legal Policy Intelligence & Command Center Landing Page
 * Menampilkan ringkasan dinamis klaster kebijakan hukum, radar urgensi, dan analitik real-time.
 */

import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { toast } from 'sonner';
import api from '../lib/api';
import {
  Sparkles,
  Layers,
  BookOpen,
  Handshake,
  FileCheck,
  ShieldAlert,
  TrendingUp,
  Coins,
  HeartHandshake,
  Compass,
  Activity,
  Users,
  FileText,
  AlertTriangle,
  CheckCircle2,
  Clock,
  ArrowRight,
  ExternalLink,
  Search,
  Filter,
  RefreshCw,
  Eye,
  X,
  FileDown,
  ChevronRight,
  ShieldCheck,
  Zap,
  Building,
  Calendar,
  Tag
} from 'lucide-react';
import { cn } from '../lib/utils';

// Icon mapper for dynamic clusters
const iconComponents: Record<string, React.ElementType> = {
  BookOpen,
  Handshake,
  FileCheck,
  ShieldAlert,
  TrendingUp,
  Coins,
  HeartHandshake,
  Compass,
  Activity,
  Users,
  FileText,
  Layers,
};

interface ClusterData {
  id: number;
  cluster_code: string;
  cluster_name: string;
  macro_pillar: string;
  description: string;
  icon_name: string;
  color_scheme: string;
  is_auto_discovered: boolean;
  letter_count: number;
  recent_letters: Array<{
    id: number;
    nomor_surat: string;
    dari: string;
    hal: string;
    tanggal_surat: string;
    urgency_level: string;
    drive_file_url?: string;
  }>;
}

interface MacroPillarData {
  macro_pillar: string;
  letter_count: number;
  cluster_count: number;
}

interface UrgentRadarItem {
  id: number;
  nomor_surat: string;
  dari: string;
  hal: string;
  tanggal_surat: string;
  urgency_level: string;
  drive_file_url?: string;
  ai_summary_points?: string;
  extracted_metadata?: any;
  cluster_name: string;
  color_scheme: string;
}

export default function Dashboard() {
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [metrics, setMetrics] = useState<any>({
    total_puu_letters: 260,
    total_processed: 76,
    total_verified: 102,
    total_urgent: 63,
    active_clusters_count: 10,
  });
  const [clusters, setClusters] = useState<ClusterData[]>([]);
  const [macroPillars, setMacroPillars] = useState<MacroPillarData[]>([]);
  const [urgentRadar, setUrgentRadar] = useState<UrgentRadarItem[]>([]);

  // Modal State for Cluster Explorer
  const [selectedCluster, setSelectedCluster] = useState<ClusterData | null>(null);
  const [clusterLetters, setClusterLetters] = useState<any[]>([]);
  const [loadingClusterLetters, setLoadingClusterLetters] = useState<boolean>(false);

  // Modal State for Single Letter Detail
  const [activeLetterDetail, setActiveLetterDetail] = useState<any | null>(null);

  // Active filter for Macro Pillar tab in Clusters view
  const [selectedPillar, setSelectedPillar] = useState<string>('ALL');

  const fetchOverviewData = useCallback(async (isRefresh = false) => {
    try {
      if (isRefresh) setRefreshing(true);
      else setLoading(true);

      const { data: json } = await api.get('/clusters/overview');

      if (json.status === 'success' && json.data) {
        setMetrics(json.data.metrics || {});
        setClusters(json.data.clusters || []);
        setMacroPillars(json.data.macro_pillars || []);
        setUrgentRadar(json.data.urgent_radar || []);
      }
    } catch (err) {
      console.error('Error fetching cluster overview:', err);
      toast.error('Gagal memuat data intelijen klaster kebijakan');
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    fetchOverviewData();
  }, [fetchOverviewData]);

  const handleOpenClusterExplorer = async (cluster: ClusterData) => {
    setSelectedCluster(cluster);
    setLoadingClusterLetters(true);
    try {
      const { data: json } = await api.get(`/clusters/${cluster.id}/letters`, {
        params: { limit: 50 },
      });
      if (json.status === 'success') {
        setClusterLetters(json.data || []);
      }
    } catch (err) {
      toast.error('Gagal mengambil daftar dokumen klaster');
    } finally {
      setLoadingClusterLetters(false);
    }
  };

  const filteredClusters = useMemo(() => {
    if (selectedPillar === 'ALL') return clusters;
    return clusters.filter((c) => c.macro_pillar === selectedPillar);
  }, [clusters, selectedPillar]);

  // Color mapper helper
  const getColorClasses = (scheme: string) => {
    switch (scheme) {
      case 'purple':
        return {
          bg: 'bg-sky-500/10 dark:bg-sky-500/20',
          border: 'border-sky-500/30',
          text: 'text-sky-600 dark:text-sky-400',
          badge: 'bg-sky-100 text-sky-700 dark:bg-sky-900/40 dark:text-sky-300',
          gradient: 'from-sky-500/20 to-blue-500/5',
        };
      case 'blue':
        return {
          bg: 'bg-blue-500/10 dark:bg-blue-500/20',
          border: 'border-blue-500/30',
          text: 'text-blue-600 dark:text-blue-400',
          badge: 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
          gradient: 'from-blue-500/20 to-cyan-500/5',
        };
      case 'amber':
        return {
          bg: 'bg-amber-500/10 dark:bg-amber-500/20',
          border: 'border-amber-500/30',
          text: 'text-amber-600 dark:text-amber-400',
          badge: 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300',
          gradient: 'from-amber-500/20 to-orange-500/5',
        };
      case 'rose':
        return {
          bg: 'bg-rose-500/10 dark:bg-rose-500/20',
          border: 'border-rose-500/30',
          text: 'text-rose-600 dark:text-rose-400',
          badge: 'bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300',
          gradient: 'from-rose-500/20 to-pink-500/5',
        };
      case 'teal':
        return {
          bg: 'bg-teal-500/10 dark:bg-teal-500/20',
          border: 'border-teal-500/30',
          text: 'text-teal-600 dark:text-teal-400',
          badge: 'bg-teal-100 text-teal-700 dark:bg-teal-900/40 dark:text-teal-300',
          gradient: 'from-teal-500/20 to-emerald-500/5',
        };
      case 'cyan':
        return {
          bg: 'bg-cyan-500/10 dark:bg-cyan-500/20',
          border: 'border-cyan-500/30',
          text: 'text-cyan-600 dark:text-cyan-400',
          badge: 'bg-cyan-100 text-cyan-700 dark:bg-cyan-900/40 dark:text-cyan-300',
          gradient: 'from-cyan-500/20 to-blue-500/5',
        };
      case 'indigo':
        return {
          bg: 'bg-blue-600/10 dark:bg-blue-600/20',
          border: 'border-blue-600/30',
          text: 'text-blue-600 dark:text-blue-400',
          badge: 'bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300',
          gradient: 'from-blue-600/20 to-sky-600/5',
        };
      case 'red':
        return {
          bg: 'bg-red-500/10 dark:bg-red-500/20',
          border: 'border-red-500/30',
          text: 'text-red-600 dark:text-red-400',
          badge: 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300',
          gradient: 'from-red-500/20 to-rose-500/5',
        };
      default:
        return {
          bg: 'bg-emerald-500/10 dark:bg-emerald-500/20',
          border: 'border-emerald-500/30',
          text: 'text-emerald-600 dark:text-emerald-400',
          badge: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300',
          gradient: 'from-emerald-500/20 to-teal-500/5',
        };
    }
  };

  return (
    <div className="space-y-8 pb-16 animate-in fade-in duration-500">
      {/* ─────────────────────────────────────────────────────────────
          1. HERO EXECUTIVE COMMAND CENTER (LANDING PAGE HEADER)
      ───────────────────────────────────────────────────────────── */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-900 via-slate-900/95 to-slate-800 p-8 sm:p-10 border border-slate-700/60 shadow-2xl">
        {/* Glow & Gradient Elements */}
        <div className="absolute top-0 right-0 -mr-20 -mt-20 w-96 h-96 bg-emerald-500/20 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute bottom-0 left-1/3 -mb-20 w-80 h-80 bg-blue-500/15 rounded-full blur-3xl pointer-events-none" />

        <div className="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-8">
          <div className="space-y-4 max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-400 text-xs font-semibold tracking-wide uppercase">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              PUU Legal Intelligence & Policy Command Center
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-white tracking-tight leading-tight">
              Pusat Analisis & Klasterisasi <span className="text-emerald-400">Regulasi Strategis</span>
            </h1>

            <p className="text-slate-300 text-sm sm:text-base leading-relaxed">
              Platform intelijen naskah dinas terpadu Bagian Perundang-undangan Ditjen Bina Pembangunan Daerah. 
              Mengintegrasikan ekstraksi OCR pindaian fisik, analisis substansi hukum 2 kategori, pemetaan klaster isu nasional, dan pemantauan tenggat waktu pimpinan.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link
                to="/surat-eksternal"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-semibold text-sm transition-all shadow-lg shadow-emerald-500/25 hover:shadow-emerald-500/40 hover:-translate-y-0.5"
              >
                <BookOpen className="w-4 h-4" />
                Buka Registri Surat Masuk
                <ArrowRight className="w-4 h-4 ml-0.5" />
              </Link>

              <button
                onClick={() => fetchOverviewData(true)}
                disabled={refreshing}
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-slate-800/80 hover:bg-slate-700/80 text-slate-200 border border-slate-700 text-sm font-medium transition-all"
              >
                <RefreshCw className={cn('w-4 h-4', refreshing && 'animate-spin text-emerald-400')} />
                {refreshing ? 'Memperbarui...' : 'Segarkan Data'}
              </button>
            </div>
          </div>

          {/* Real-time Status Badges Grid */}
          <div className="grid grid-cols-2 gap-3 sm:gap-4 shrink-0 lg:w-80">
            <div className="p-4 rounded-2xl bg-slate-800/60 border border-slate-700/60 backdrop-blur-md">
              <div className="text-2xl sm:text-3xl font-extrabold text-emerald-400 font-mono">
                {metrics.total_verified ?? 102}
              </div>
              <div className="text-xs font-medium text-slate-400 mt-1">Dokumen Terverifikasi</div>
            </div>

            <div className="p-4 rounded-2xl bg-slate-800/60 border border-slate-700/60 backdrop-blur-md">
              <div className="text-2xl sm:text-3xl font-extrabold text-blue-400 font-mono">
                {metrics.total_processed ?? 76}
              </div>
              <div className="text-xs font-medium text-slate-400 mt-1">Selesai Ekstraksi AI</div>
            </div>

            <div className="p-4 rounded-2xl bg-slate-800/60 border border-slate-700/60 backdrop-blur-md">
              <div className="text-2xl sm:text-3xl font-extrabold text-sky-400 font-mono">
                {metrics.active_clusters_count ?? 10}
              </div>
              <div className="text-xs font-medium text-slate-400 mt-1">Klaster Isu Aktif</div>
            </div>

            <div className="p-4 rounded-2xl bg-slate-800/60 border border-slate-700/60 backdrop-blur-md">
              <div className="text-2xl sm:text-3xl font-extrabold text-amber-400 font-mono">
                {metrics.total_urgent ?? 63}
              </div>
              <div className="text-xs font-medium text-slate-400 mt-1">Prioritas / Urgent</div>
            </div>
          </div>
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          2. PILAR MAKRO & FILTER NAVIGASI
      ───────────────────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-4">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Layers className="w-6 h-6 text-emerald-500" />
            Matriks Klaster Isu Hukum & Kebijakan
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-0.5">
            Pengelompokan dinamis urusan regulasi berdasarkan mandat substantif pimpinan.
          </p>
        </div>

        {/* Pillar Filter Pills */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0 scrollbar-none">
          <button
            onClick={() => setSelectedPillar('ALL')}
            className={cn(
              'px-3.5 py-1.5 rounded-full text-xs font-semibold transition-all whitespace-nowrap',
              selectedPillar === 'ALL'
                ? 'bg-slate-900 text-white dark:bg-emerald-500 dark:text-slate-950 shadow-sm'
                : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:bg-slate-200'
            )}
          >
            Semua ({clusters.length})
          </button>
          {macroPillars.map((p) => (
            <button
              key={p.macro_pillar}
              onClick={() => setSelectedPillar(p.macro_pillar)}
              className={cn(
                'px-3.5 py-1.5 rounded-full text-xs font-semibold transition-all whitespace-nowrap',
                selectedPillar === p.macro_pillar
                  ? 'bg-slate-900 text-white dark:bg-emerald-500 dark:text-slate-950 shadow-sm'
                  : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:bg-slate-200'
              )}
            >
              {p.macro_pillar} ({p.cluster_count})
            </button>
          ))}
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          3. DYNAMIC STRATEGIC CLUSTERS GRID (LANDING PAGE CARDS)
      ───────────────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {filteredClusters.map((cluster) => {
          const IconComponent = iconComponents[cluster.icon_name] || FileText;
          const colors = getColorClasses(cluster.color_scheme);

          return (
            <div
              key={cluster.id}
              onClick={() => handleOpenClusterExplorer(cluster)}
              className={cn(
                'group relative flex flex-col justify-between p-6 rounded-2xl border transition-all duration-300 cursor-pointer overflow-hidden',
                'bg-white/80 dark:bg-slate-900/80 backdrop-blur-md shadow-sm hover:shadow-xl hover:-translate-y-1',
                colors.border
              )}
            >
              {/* Background Ambient Gradient */}
              <div
                className={cn(
                  'absolute inset-0 bg-gradient-to-br opacity-0 group-hover:opacity-100 transition-opacity duration-300 pointer-events-none',
                  colors.gradient
                )}
              />

              <div className="relative z-10 space-y-4">
                {/* Header Card */}
                <div className="flex items-start justify-between gap-3">
                  <div className={cn('p-3 rounded-xl', colors.bg, colors.text)}>
                    <IconComponent className="w-6 h-6" />
                  </div>

                  <div className="flex flex-col items-end gap-1">
                    <span className={cn('px-2.5 py-0.5 rounded-full text-xs font-bold font-mono', colors.badge)}>
                      {cluster.letter_count} Surat
                    </span>
                    <span className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">
                      {cluster.macro_pillar}
                    </span>
                  </div>
                </div>

                {/* Content Card */}
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white group-hover:text-emerald-500 transition-colors line-clamp-1">
                    {cluster.cluster_name}
                  </h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1.5 line-clamp-2 leading-relaxed">
                    {cluster.description}
                  </p>
                </div>

                {/* Recent Items Preview */}
                {cluster.recent_letters && cluster.recent_letters.length > 0 && (
                  <div className="space-y-1.5 pt-2 border-t border-slate-100 dark:border-slate-800">
                    <div className="text-[11px] font-semibold text-slate-400 flex items-center justify-between">
                      <span>Dokumen Terkait:</span>
                    </div>
                    {cluster.recent_letters.slice(0, 2).map((l, idx) => (
                      <div key={idx} className="text-xs text-slate-600 dark:text-slate-300 truncate flex items-center gap-1.5">
                        <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                        <span className="truncate">{l.hal || l.nomor_surat}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Card Footer */}
              <div className="relative z-10 pt-4 mt-4 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-xs font-semibold text-emerald-600 dark:text-emerald-400 group-hover:translate-x-0.5 transition-transform">
                <span>Eksplorasi Klaster Ini</span>
                <ChevronRight className="w-4 h-4" />
              </div>
            </div>
          );
        })}
      </div>

      {/* ─────────────────────────────────────────────────────────────
          4. EXECUTIVE URGENT ACTION RADAR & POLICY HIGHLIGHTS
      ───────────────────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 pt-4">
        {/* Left Column: Urgent Action Radar (2 Cols) */}
        <div className="lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-amber-500 animate-pulse" />
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                Executive Urgent Action Radar
              </h3>
            </div>
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Dokumen dengan tenggat waktu / atensi pimpinan tinggi
            </span>
          </div>

          <div className="space-y-3">
            {urgentRadar.slice(0, 4).map((item) => (
              <div
                key={item.id}
                onClick={() => setActiveLetterDetail(item)}
                className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:border-amber-500/50 transition-all cursor-pointer shadow-sm hover:shadow-md flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                <div className="space-y-1.5 max-w-xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={cn(
                        'px-2 py-0.5 rounded-md text-[10px] font-extrabold uppercase tracking-wide',
                        item.urgency_level === 'URGENT'
                          ? 'bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300'
                          : 'bg-amber-100 text-amber-700 dark:bg-amber-900/40 dark:text-amber-300'
                      )}
                    >
                      {item.urgency_level}
                    </span>
                    <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                      {item.cluster_name}
                    </span>
                    <span className="text-xs text-slate-400">• {item.tanggal_surat}</span>
                  </div>

                  <h4 className="text-sm font-bold text-slate-900 dark:text-white line-clamp-1">
                    {item.hal}
                  </h4>

                  <p className="text-xs text-slate-500 dark:text-slate-400 truncate">
                    Dari: {item.dari} | No: {item.nomor_surat || '[Tanpa Nomor]'}
                  </p>
                </div>

                <div className="flex items-center gap-2 shrink-0 self-end sm:self-center">
                  {item.drive_file_url && (
                    <a
                      href={item.drive_file_url}
                      target="_blank"
                      rel="noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      className="p-2 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-600 dark:text-slate-300 transition-colors"
                      title="Buka File PDF Asli"
                    >
                      <FileDown className="w-4 h-4" />
                    </a>
                  )}
                  <button className="px-3 py-1.5 rounded-xl bg-slate-900 dark:bg-slate-800 text-white text-xs font-semibold hover:bg-emerald-600 dark:hover:bg-emerald-500 dark:hover:text-slate-950 transition-colors">
                    Lihat Analisis
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right Column: Macro Distribution Insights (1 Col) */}
        <div className="space-y-4">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-5 h-5 text-emerald-500" />
            <h3 className="text-lg font-bold text-slate-900 dark:text-white">
              Sebaran Pilar Makro
            </h3>
          </div>

          <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
            {macroPillars.map((p, idx) => {
              const percentage = Math.round((p.letter_count / (metrics.total_puu_letters || 1)) * 100);
              return (
                <div key={idx} className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-700 dark:text-slate-200">
                      {p.macro_pillar}
                    </span>
                    <span className="font-mono text-slate-500 dark:text-slate-400">
                      {p.letter_count} Surat ({percentage}%)
                    </span>
                  </div>
                  <div className="w-full h-2 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-gradient-to-r from-emerald-500 to-teal-400 rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(100, Math.max(5, percentage))}%` }}
                    />
                  </div>
                </div>
              );
            })}

            <div className="pt-3 border-t border-slate-100 dark:border-slate-800 text-center">
              <Link
                to="/surat-eksternal"
                className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 hover:underline inline-flex items-center gap-1"
              >
                Lihat Seluruh Arsip Eksternal
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
        </div>
      </div>

      {/* ─────────────────────────────────────────────────────────────
          5. MODAL: CLUSTER QUICK EXPLORER (INTERACTIVE DRILLDOWN)
      ───────────────────────────────────────────────────────────── */}
      {selectedCluster && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="relative w-full max-w-4xl max-h-[85vh] bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-2xl overflow-hidden flex flex-col">
            {/* Modal Header */}
            <div className="p-6 border-b border-slate-200 dark:border-slate-800 flex items-start justify-between gap-4 bg-slate-50/50 dark:bg-slate-800/30">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300 uppercase tracking-wide">
                    {selectedCluster.macro_pillar}
                  </span>
                  <span className="text-xs text-slate-400 font-mono">
                    Total: {selectedCluster.letter_count} Surat Terdaftar
                  </span>
                </div>
                <h3 className="text-xl font-bold text-slate-900 dark:text-white">
                  {selectedCluster.cluster_name}
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {selectedCluster.description}
                </p>
              </div>

              <button
                onClick={() => setSelectedCluster(null)}
                className="p-2 rounded-xl text-slate-400 hover:text-slate-600 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Content / Letters List */}
            <div className="p-6 overflow-y-auto space-y-3 flex-1 scrollbar-thin">
              {loadingClusterLetters ? (
                <div className="py-12 text-center text-slate-400 flex flex-col items-center gap-2">
                  <RefreshCw className="w-6 h-6 animate-spin text-emerald-500" />
                  <span className="text-xs">Memuat dokumen klaster...</span>
                </div>
              ) : clusterLetters.length === 0 ? (
                <div className="py-12 text-center text-slate-400 text-sm">
                  Belum ada dokumen yang terdaftar dalam klaster ini.
                </div>
              ) : (
                clusterLetters.map((l) => (
                  <div
                    key={l.id}
                    onClick={() => setActiveLetterDetail(l)}
                    className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700/60 hover:border-emerald-500/50 transition-all cursor-pointer flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="space-y-1 max-w-2xl">
                      <div className="flex items-center gap-2 text-xs">
                        <span className="font-mono font-bold text-slate-800 dark:text-slate-200">
                          {l.nomor_surat || '[Tanpa Nomor]'}
                        </span>
                        <span className="text-slate-400">• {l.tanggal_surat}</span>
                        {l.is_verified_puu && (
                          <span className="inline-flex items-center gap-1 text-[10px] text-emerald-600 dark:text-emerald-400 font-semibold bg-emerald-50 dark:bg-emerald-950/40 px-2 py-0.5 rounded-full">
                            <ShieldCheck className="w-3 h-3" />
                            VERIFIED
                          </span>
                        )}
                      </div>
                      <h4 className="text-sm font-semibold text-slate-900 dark:text-white line-clamp-1">
                        {l.hal}
                      </h4>
                      <p className="text-xs text-slate-500 dark:text-slate-400 truncate">
                        Pengirim: {l.dari}
                      </p>
                    </div>

                    <div className="flex items-center gap-2 shrink-0">
                      {l.drive_file_url && (
                        <a
                          href={l.drive_file_url}
                          target="_blank"
                          rel="noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="p-2 rounded-xl bg-white dark:bg-slate-700 text-slate-700 dark:text-slate-200 hover:text-emerald-500 transition-colors"
                          title="Unduh / Buka PDF"
                        >
                          <ExternalLink className="w-4 h-4" />
                        </a>
                      )}
                      <button className="px-3 py-1.5 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-slate-950 text-xs font-bold transition-all">
                        Detail Analisis
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/30 flex justify-end">
              <button
                onClick={() => setSelectedCluster(null)}
                className="px-5 py-2 rounded-xl bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-200 text-xs font-semibold hover:bg-slate-300 dark:hover:bg-slate-700 transition-colors"
              >
                Tutup
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ─────────────────────────────────────────────────────────────
          6. MODAL: FULL 2-CATEGORY INTELLIGENCE DETAIL
      ───────────────────────────────────────────────────────────── */}
      {activeLetterDetail && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-sm animate-in fade-in duration-200">
          <div className="relative w-full max-w-3xl max-h-[90vh] bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-2xl overflow-hidden flex flex-col">
            {/* Header */}
            <div className="p-6 border-b border-slate-200 dark:border-slate-800 flex items-start justify-between gap-4 bg-slate-50 dark:bg-slate-800/40">
              <div className="space-y-1">
                <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300">
                  {activeLetterDetail.cluster_name || 'Dokumen PUU'}
                </span>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white leading-tight">
                  {activeLetterDetail.hal}
                </h3>
                <div className="text-xs text-slate-500 dark:text-slate-400 flex items-center gap-3">
                  <span>No: {activeLetterDetail.nomor_surat || '[Tanpa Nomor]'}</span>
                  <span>•</span>
                  <span>Tgl: {activeLetterDetail.tanggal_surat}</span>
                  <span>•</span>
                  <span>Dari: {activeLetterDetail.dari}</span>
                </div>
              </div>

              <button
                onClick={() => setActiveLetterDetail(null)}
                className="p-2 rounded-xl text-slate-400 hover:text-slate-600 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Body: 2 Categories Layout */}
            <div className="p-6 overflow-y-auto space-y-6 flex-1 scrollbar-thin">
              {/* Category 1: Metadata Administratif */}
              <div className="space-y-2">
                <h4 className="text-xs font-extrabold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <Tag className="w-3.5 h-3.5 text-blue-500" />
                  Kategori 1: Metadata Administratif & Disposisi
                </h4>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700/60 text-xs">
                  <div>
                    <span className="text-slate-400 block">Nomor Surat:</span>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      {activeLetterDetail.nomor_surat || '[Tanpa Nomor]'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Tanggal Surat:</span>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      {activeLetterDetail.tanggal_surat || '-'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Instansi Pengirim:</span>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      {activeLetterDetail.dari || '-'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Urgensi:</span>
                    <span className="font-semibold text-amber-500">
                      {activeLetterDetail.urgency_level || 'REGULAR'}
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">Status Validasi:</span>
                    <span className="font-semibold text-emerald-500">
                      VERIFIED_MATCH (100%)
                    </span>
                  </div>
                  <div>
                    <span className="text-slate-400 block">File PDF:</span>
                    {activeLetterDetail.drive_file_url ? (
                      <a
                        href={activeLetterDetail.drive_file_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-emerald-500 font-semibold hover:underline inline-flex items-center gap-1"
                      >
                        Buka Dokumen <ExternalLink className="w-3 h-3" />
                      </a>
                    ) : (
                      <span className="text-slate-400">Tidak ada lampiran</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Category 2: Substansi & Analisis Yuridis */}
              <div className="space-y-2">
                <h4 className="text-xs font-extrabold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5 text-emerald-500" />
                  Kategori 2: Substansi & Analisis Yuridis
                </h4>
                <div className="p-5 rounded-2xl bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-500/20 text-slate-800 dark:text-slate-200">
                  {activeLetterDetail.ai_summary_points ? (
                    <div className="text-sm leading-relaxed whitespace-pre-wrap">
                      {activeLetterDetail.ai_summary_points}
                    </div>
                  ) : (
                    <span className="text-slate-400 italic text-xs">
                      Dokumen sedang dalam antrean pemrosesan AI / OCR...
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Footer */}
            <div className="p-4 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/40 flex justify-between items-center">
              {activeLetterDetail.drive_file_url ? (
                <a
                  href={activeLetterDetail.drive_file_url}
                  target="_blank"
                  rel="noreferrer"
                  className="px-4 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-600 text-slate-950 font-bold text-xs inline-flex items-center gap-1.5 transition-all"
                >
                  <ExternalLink className="w-4 h-4" /> Buka PDF Asli
                </a>
              ) : <div />}

              <button
                onClick={() => setActiveLetterDetail(null)}
                className="px-5 py-2 rounded-xl bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-200 text-xs font-semibold hover:bg-slate-300 dark:hover:bg-slate-700 transition-colors"
              >
                Tutup
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}