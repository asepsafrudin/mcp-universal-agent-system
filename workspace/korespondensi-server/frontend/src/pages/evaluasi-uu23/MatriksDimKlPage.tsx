import React, { useState, useEffect, useMemo } from 'react';
import axios from 'axios';
import { 
  Building2, Scale, FileText, Search, Filter, ExternalLink, ChevronRight,
  Download, Sparkles, Layers, ShieldAlert, CheckCircle2, FolderOpen, Eye,
  BookOpen, Tag, Calendar, UserCheck, RefreshCw, X, ArrowUpDown, ChevronLeft,
  LayoutGrid, Table as TableIcon, FileSpreadsheet, AlertCircle, Link as LinkIcon
} from 'lucide-react';
import { cn } from '../../lib/utils';

interface CitationSource {
  tipe: string;
  label: string;
  deskripsi: string;
  url: string;
  target: string;
  kategori: string;
}

interface DimItem {
  id_dim: string;
  instansi: string;
  nomor_surat: string;
  tanggal_surat: string;
  penandatangan: string;
  pasal_terkait: string;
  pokok_substansi: string;
  permasalahan: string;
  usulan_perubahan: string;
  pilar_dim: string;
  kategori_aksi: string;
  status_inventarisasi: string;
  gdrive_url: string;
  sumber_kutipan?: CitationSource[];
}

interface DimSummaryData {
  judul?: string;
  regulasi_target?: string;
  tanggal_kompilasi?: string;
  total_instansi: number;
  total_butir_dim: number;
  distribusi_pilar: Record<string, number>;
  distribusi_status_inventarisasi: Record<string, number>;
  daftar_instansi: string[];
  folder_master_gdrive?: string;
}

export default function MatriksDimKlPage() {
  const [summary, setSummary] = useState<DimSummaryData | null>(null);
  const [items, setItems] = useState<DimItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters & State
  const [search, setSearch] = useState('');
  const [selectedInstansi, setSelectedInstansi] = useState('SEMUA');
  const [selectedPilar, setSelectedPilar] = useState('SEMUA');
  const [selectedStatus, setSelectedStatus] = useState('SEMUA');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(15);
  const [totalRecords, setTotalRecords] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  // View Mode & Modal Drawer
  const [viewMode, setViewMode] = useState<'table' | 'cards'>('table');
  const [selectedItem, setSelectedItem] = useState<DimItem | null>(null);

  // Fetch Summary
  const fetchSummary = async () => {
    try {
      setSummaryLoading(true);
      const res = await axios.get('/api/uu23/dim/summary');
      if (res.data?.status === 'success') {
        setSummary(res.data.data);
      }
    } catch (err: any) {
      console.error('Gagal mengambil summary DIM:', err);
    } finally {
      setSummaryLoading(false);
    }
  };

  // Fetch Items
  const fetchItems = async () => {
    try {
      setLoading(true);
      setError(null);
      const params: Record<string, any> = {
        page,
        page_size: pageSize
      };
      if (search) params.search = search;
      if (selectedInstansi !== 'SEMUA') params.instansi = selectedInstansi;
      if (selectedPilar !== 'SEMUA') params.pilar = selectedPilar;
      if (selectedStatus !== 'SEMUA') params.status = selectedStatus;

      const res = await axios.get('/api/uu23/dim/items', { params });
      if (res.data?.status === 'success') {
        setItems(res.data.data || []);
        setTotalRecords(res.data.total_records || 0);
        setTotalPages(res.data.total_pages || 1);
      }
    } catch (err: any) {
      console.error('Gagal mengambil data DIM:', err);
      setError('Gagal memuat data inventarisasi masalah dari server.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  useEffect(() => {
    fetchItems();
  }, [search, selectedInstansi, selectedPilar, selectedStatus, page, pageSize]);

  // Pillar Styling Configuration
  const getPillarBadge = (pilar: string) => {
    if (pilar.includes('Pilar 1')) {
      return {
        bg: 'bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 border-blue-200 dark:border-blue-800',
        label: 'Pilar 1: Hierarki'
      };
    } else if (pilar.includes('Pilar 2')) {
      return {
        bg: 'bg-slate-50 dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-800',
        label: 'Pilar 2: Drafting'
      };
    } else if (pilar.includes('Pilar 3')) {
      return {
        bg: 'bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 border-indigo-200 dark:border-indigo-800',
        label: 'Pilar 3: Kewenangan'
      };
    } else if (pilar.includes('Pilar 4')) {
      return {
        bg: 'bg-purple-50 dark:bg-purple-950/40 text-purple-700 dark:text-purple-300 border-purple-200 dark:border-purple-800',
        label: 'Pilar 4: Kelembagaan'
      };
    } else if (pilar.includes('Pilar 5')) {
      return {
        bg: 'bg-teal-50 dark:bg-teal-950/40 text-teal-700 dark:text-teal-300 border-teal-200 dark:border-teal-800',
        label: 'Pilar 5: SPBE & Siber'
      };
    } else if (pilar.includes('Pilar 6')) {
      return {
        bg: 'bg-cyan-50 dark:bg-cyan-950/40 text-cyan-700 dark:text-cyan-300 border-cyan-200 dark:border-cyan-800',
        label: 'Pilar 6: KAD'
      };
    } else if (pilar.includes('Pilar 7')) {
      return {
        bg: 'bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800',
        label: 'Pilar 7: Fiskal & SPM'
      };
    }
    return {
      bg: 'bg-gray-50 text-gray-700 border-gray-200',
      label: pilar
    };
  };

  // Status Styling Configuration
  const getStatusBadge = (status: string) => {
    if (status.includes('Terinventarisasi')) {
      return 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800';
    } else if (status.includes('Harmonisasi')) {
      return 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800';
    } else if (status.includes('Delegasi')) {
      return 'bg-purple-50 dark:bg-purple-950/50 text-purple-700 dark:text-purple-300 border-purple-200 dark:border-purple-800';
    }
    return 'bg-slate-100 text-slate-700 border-slate-200';
  };

  return (
    <div className="space-y-7 pb-16">
      {/* 🌟 1. EXECUTIVE METRICS & KPI HEADER */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm relative overflow-hidden group hover:border-indigo-400 transition-all">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Kementerian / Lembaga</span>
            <span className="p-2 bg-indigo-50 dark:bg-indigo-950 text-indigo-600 rounded-xl">
              <Building2 size={18} />
            </span>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-3xl font-bold text-slate-900 dark:text-white">
              {summary ? summary.total_instansi : 24}
            </span>
            <span className="text-xs font-medium text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/60 px-2 py-0.5 rounded-full">
              100% Selesai
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">24 Berkas Naskah Dinas Terverifikasi</p>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm relative overflow-hidden group hover:border-blue-400 transition-all">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Total Butir DIM Terpetakan</span>
            <span className="p-2 bg-blue-50 dark:bg-blue-950 text-blue-600 rounded-xl">
              <FileSpreadsheet size={18} />
            </span>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-3xl font-bold text-slate-900 dark:text-white">
              {summary ? summary.total_butir_dim : 109}
            </span>
            <span className="text-xs font-medium text-blue-600 dark:text-blue-400 bg-blue-50 dark:bg-blue-950/60 px-2 py-0.5 rounded-full">
              7 Pilar DIM
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">Rekomendasi Revisi Batang Tubuh & Lampiran</p>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm relative overflow-hidden group hover:border-emerald-400 transition-all">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Status Inventarisasi</span>
            <span className="p-2 bg-emerald-50 dark:bg-emerald-950 text-emerald-600 rounded-xl">
              <CheckCircle2 size={18} />
            </span>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-3xl font-bold text-emerald-600 dark:text-emerald-400">
              {summary?.distribusi_status_inventarisasi?.['Terinventarisasi (Bahan Pembahasan)'] || 103}
            </span>
            <span className="text-xs text-slate-500">/ 109 Usulan</span>
          </div>
          <p className="mt-1 text-xs text-slate-500">Siap Jadi Bahan Pembahasan Antar-K/L (PAK)</p>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm relative overflow-hidden group hover:border-amber-400 transition-all">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Repositori GDrive Master</span>
            <span className="p-2 bg-amber-50 dark:bg-amber-950 text-amber-600 rounded-xl">
              <FolderOpen size={18} />
            </span>
          </div>
          <div className="mt-3 flex items-center gap-2">
            <a 
              href="https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0" 
              target="_blank" 
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gradient-to-r from-amber-500 to-amber-600 text-white text-xs font-semibold rounded-lg shadow-sm hover:from-amber-600 hover:to-amber-700 transition"
            >
              <ExternalLink size={13} /> Buka Folder Asli GDrive
            </a>
          </div>
          <p className="mt-1 text-xs text-slate-500">37 File PDF & Spreadsheet Asli Terarsip</p>
        </div>
      </div>

      {/* 📥 2. ACTION BAR (DOWNLOAD MASTER EXPORT & REFRESH) */}
      <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-blue-950 p-4 rounded-2xl text-white flex flex-col md:flex-row items-start md:items-center justify-between gap-4 shadow-lg border border-indigo-900/40">
        <div className="flex items-center gap-3">
          <div className="p-2.5 bg-blue-500/20 text-blue-300 rounded-xl border border-blue-400/30">
            <Sparkles size={20} />
          </div>
          <div>
            <h3 className="text-sm font-bold text-white">Grand Master Daftar Inventarisasi Masalah (DIM) Nasional</h3>
            <p className="text-xs text-blue-200/80">Kompilasi usulan revisi UU 23/2014 lintas 24 Kementerian & Lembaga Negara</p>
          </div>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <a
            href="/api/uu23/dim/export/json"
            target="_blank"
            download
            className="px-3 py-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-medium rounded-lg border border-white/20 flex items-center gap-1.5 transition"
          >
            <Download size={13} /> Ekspor Master JSON
          </a>
          <a
            href="/api/uu23/dim/export/markdown"
            target="_blank"
            download
            className="px-3 py-1.5 bg-white/10 hover:bg-white/20 text-white text-xs font-medium rounded-lg border border-white/20 flex items-center gap-1.5 transition"
          >
            <Download size={13} /> Ekspor Naskah Markdown
          </a>
          <button
            onClick={() => { fetchSummary(); fetchItems(); }}
            className="p-1.5 bg-white/10 hover:bg-white/20 text-white rounded-lg border border-white/20 transition"
            title="Muat Ulang Data"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} />
          </button>
        </div>
      </div>

      {/* 🔍 3. MULTI-FACETED CONTROLS & FILTER BAR */}
      <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {/* Search Box */}
          <div className="relative">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
            <input
              type="text"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              placeholder="Cari pasal, masalah, atau usulan..."
              className="w-full pl-9 pr-4 py-2 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-sm rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:text-white"
            />
            {search && (
              <button 
                onClick={() => setSearch('')}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
              >
                <X size={14} />
              </button>
            )}
          </div>

          {/* Instansi Dropdown Selector */}
          <div className="relative">
            <Building2 className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
            <select
              value={selectedInstansi}
              onChange={(e) => { setSelectedInstansi(e.target.value); setPage(1); }}
              className="w-full pl-9 pr-8 py-2 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-sm rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:text-white appearance-none cursor-pointer"
            >
              <option value="SEMUA">🏛️ Semua Instansi (24 Kementerian/Lembaga)</option>
              {summary?.daftar_instansi?.map((inst, i) => (
                <option key={i} value={inst}>{inst}</option>
              ))}
            </select>
          </div>

          {/* Status Dropdown Selector */}
          <div className="flex items-center gap-2">
            <select
              value={selectedStatus}
              onChange={(e) => { setSelectedStatus(e.target.value); setPage(1); }}
              className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-sm rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500 dark:text-white cursor-pointer"
            >
              <option value="SEMUA">🏷️ Semua Status Inventarisasi</option>
              <option value="Terinventarisasi">✅ Terinventarisasi (Bahan Pembahasan)</option>
              <option value="Harmonisasi">⚠️ Perlu Harmonisasi Lintas-K/L</option>
              <option value="Delegasi">📜 Delegasi Regulasi Teknis (PP/Permen)</option>
            </select>

            {/* View Switcher */}
            <div className="flex items-center bg-slate-100 dark:bg-slate-800 p-1 rounded-xl border border-slate-200 dark:border-slate-700">
              <button
                onClick={() => setViewMode('table')}
                className={cn(
                  "p-1.5 rounded-lg text-xs font-semibold transition",
                  viewMode === 'table' ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm" : "text-slate-500 hover:text-slate-900"
                )}
                title="Tampilan Tabel"
              >
                <TableIcon size={16} />
              </button>
              <button
                onClick={() => setViewMode('cards')}
                className={cn(
                  "p-1.5 rounded-lg text-xs font-semibold transition",
                  viewMode === 'cards' ? "bg-white dark:bg-slate-900 text-indigo-600 dark:text-indigo-400 shadow-sm" : "text-slate-500 hover:text-slate-900"
                )}
                title="Tampilan Kartu"
              >
                <LayoutGrid size={16} />
              </button>
            </div>
          </div>
        </div>

        {/* Horizontal 7 Pillars Pills */}
        <div className="pt-2 border-t border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1 scrollbar-thin">
            <button
              onClick={() => { setSelectedPilar('SEMUA'); setPage(1); }}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-lg border whitespace-nowrap transition",
                selectedPilar === 'SEMUA' 
                  ? "bg-slate-900 text-white border-slate-900 dark:bg-indigo-600 dark:border-indigo-600" 
                  : "bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100"
              )}
            >
              Semua Pilar ({summary?.total_butir_dim || 109})
            </button>

            {[
              { id: '1', name: 'Pilar 1: Keselarasan Hierarki', count: 17, color: 'hover:border-blue-300' },
              { id: '2', name: 'Pilar 2: Akuntabilitas & Drafting', count: 1, color: 'hover:border-slate-300' },
              { id: '3', name: 'Pilar 3: Kewenangan Konkuren', count: 35, color: 'hover:border-indigo-300' },
              { id: '4', name: 'Pilar 4: Kelembagaan & OPD', count: 4, color: 'hover:border-purple-300' },
              { id: '5', name: 'Pilar 5: SPBE & Keamanan Siber', count: 20, color: 'hover:border-teal-300' },
              { id: '6', name: 'Pilar 6: Kerja Sama Daerah (KAD)', count: 2, color: 'hover:border-cyan-300' },
              { id: '7', name: 'Pilar 7: Fiskal, Pangan & SPM', count: 30, color: 'hover:border-amber-300' }
            ].map((p) => {
              const active = selectedPilar.includes(p.id);
              return (
                <button
                  key={p.id}
                  onClick={() => { setSelectedPilar(active ? 'SEMUA' : `Pilar ${p.id}`); setPage(1); }}
                  className={cn(
                    "px-3 py-1.5 text-xs font-semibold rounded-lg border whitespace-nowrap transition flex items-center gap-1.5",
                    active
                      ? "bg-indigo-600 text-white border-indigo-600 shadow-sm"
                      : "bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700",
                    p.color
                  )}
                >
                  <span>{p.name}</span>
                  <span className={cn("px-1.5 py-0.2 rounded-full text-[10px]", active ? "bg-white/20 text-white" : "bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300")}>
                    {p.count}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* 📋 4. DATA PRESENTATION (TABLE OR CARD VIEW) */}
      {loading ? (
        <div className="bg-white dark:bg-slate-900 p-12 rounded-2xl border border-slate-200 dark:border-slate-800 text-center space-y-3">
          <RefreshCw className="animate-spin text-indigo-600 mx-auto" size={32} />
          <p className="text-sm font-medium text-slate-600 dark:text-slate-400">Memuat basis data Daftar Inventarisasi Masalah...</p>
        </div>
      ) : error ? (
        <div className="bg-red-50 dark:bg-red-950/40 p-6 rounded-2xl border border-red-200 dark:border-red-900 text-center space-y-2">
          <AlertCircle className="text-red-500 mx-auto" size={28} />
          <p className="text-sm font-bold text-red-700 dark:text-red-300">{error}</p>
        </div>
      ) : items.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 p-12 rounded-2xl border border-slate-200 dark:border-slate-800 text-center space-y-2">
          <Search className="text-slate-400 mx-auto" size={32} />
          <p className="text-sm font-bold text-slate-800 dark:text-white">Tidak ada butir DIM yang cocok</p>
          <p className="text-xs text-slate-500">Coba ubah kata kunci pencarian atau reset filter di atas.</p>
        </div>
      ) : viewMode === 'table' ? (
        /* TABLE VIEW */
        <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-slate-50 dark:bg-slate-800/80 text-slate-700 dark:text-slate-300 font-semibold border-b border-slate-200 dark:border-slate-700">
                  <th className="py-3.5 px-4 w-12 text-center">No</th>
                  <th className="py-3.5 px-4 w-52">ID & Instansi Pengusul</th>
                  <th className="py-3.5 px-4 w-56">Pasal Sasaran & Pokok Isu</th>
                  <th className="py-3.5 px-4">Permasalahan vs Usulan Norma</th>
                  <th className="py-3.5 px-4 w-44">Pilar & Aksi</th>
                  <th className="py-3.5 px-4 w-36">Status Inventarisasi</th>
                  <th className="py-3.5 px-4 w-28 text-center">Aksi</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {items.map((it, idx) => {
                  const pilarBadge = getPillarBadge(it.pilar_dim);
                  const statusBadgeClass = getStatusBadge(it.status_inventarisasi);
                  const rowNumber = (page - 1) * pageSize + idx + 1;

                  return (
                    <tr 
                      key={it.id_dim || idx}
                      onClick={() => setSelectedItem(it)}
                      className="hover:bg-indigo-50/40 dark:hover:bg-indigo-950/20 cursor-pointer transition"
                    >
                      <td className="py-3 px-4 text-center font-medium text-slate-400">
                        {rowNumber}
                      </td>

                      <td className="py-3 px-4">
                        <div className="font-bold text-slate-900 dark:text-white line-clamp-1">{it.instansi}</div>
                        <div className="text-[11px] font-mono text-indigo-600 dark:text-indigo-400 mt-0.5">{it.id_dim}</div>
                        <div className="text-[10px] text-slate-500 mt-0.5 truncate">Surat: {it.nomor_surat || '—'}</div>
                      </td>

                      <td className="py-3 px-4">
                        <div className="font-semibold text-slate-800 dark:text-slate-200 line-clamp-2">
                          {it.pokok_substansi}
                        </div>
                        <div className="text-[10px] text-slate-500 dark:text-slate-400 mt-1 italic line-clamp-1">
                          {it.pasal_terkait}
                        </div>
                      </td>

                      <td className="py-3 px-4">
                        <div className="space-y-1.5">
                          <div className="text-slate-600 dark:text-slate-300 line-clamp-2">
                            <span className="font-semibold text-slate-700 dark:text-slate-200">Masalah: </span>
                            {it.permasalahan}
                          </div>
                          <div className="text-slate-900 dark:text-white font-medium bg-slate-50 dark:bg-slate-800 p-2 rounded-lg border border-slate-100 dark:border-slate-700 line-clamp-2">
                            <span className="font-semibold text-indigo-600 dark:text-indigo-400">Usulan: </span>
                            {it.usulan_perubahan}
                          </div>
                        </div>
                      </td>

                      <td className="py-3 px-4 space-y-1">
                        <span className={cn("inline-block px-2 py-0.5 text-[10px] font-semibold rounded-md border", pilarBadge.bg)}>
                          {pilarBadge.label}
                        </span>
                        <div className="text-[10px] text-slate-500">Aksi: {it.kategori_aksi}</div>
                      </td>

                      <td className="py-3 px-4">
                        <span className={cn("inline-block px-2.5 py-1 text-[10px] font-bold rounded-lg border leading-tight", statusBadgeClass)}>
                          {it.status_inventarisasi}
                        </span>
                      </td>

                      <td className="py-3 px-4 text-center" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center justify-center gap-1.5">
                          <button
                            onClick={() => setSelectedItem(it)}
                            className="p-1.5 text-indigo-600 hover:bg-indigo-50 dark:hover:bg-indigo-950/60 rounded-lg transition"
                            title="Lihat Detail Naskah & Sumber Kutipan"
                          >
                            <Eye size={15} />
                          </button>
                          {it.gdrive_url && (
                            <a
                              href={it.gdrive_url}
                              target="_blank"
                              rel="noreferrer"
                              className="p-1.5 text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/60 rounded-lg transition"
                              title="Buka File Asli di Google Drive"
                            >
                              <ExternalLink size={15} />
                            </a>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Pagination Controls */}
          <div className="p-4 border-t border-slate-100 dark:border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs">
            <div className="text-slate-500">
              Menampilkan <span className="font-semibold text-slate-800 dark:text-slate-200">{items.length}</span> dari <span className="font-semibold text-slate-800 dark:text-slate-200">{totalRecords}</span> butir rekomendasi
            </div>

            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage(p => Math.max(1, p - 1))}
                className="px-2.5 py-1.5 border border-slate-200 dark:border-slate-700 rounded-lg font-medium disabled:opacity-40 hover:bg-slate-50 dark:hover:bg-slate-800 transition flex items-center gap-1"
              >
                <ChevronLeft size={14} /> Sebelumnya
              </button>
              <span className="font-semibold text-slate-700 dark:text-slate-300">
                Halaman {page} dari {totalPages}
              </span>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                className="px-2.5 py-1.5 border border-slate-200 dark:border-slate-700 rounded-lg font-medium disabled:opacity-40 hover:bg-slate-50 dark:hover:bg-slate-800 transition flex items-center gap-1"
              >
                Berikutnya <ChevronRight size={14} />
              </button>
            </div>
          </div>
        </div>
      ) : (
        /* CARD GRID VIEW */
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {items.map((it, idx) => {
              const pilarBadge = getPillarBadge(it.pilar_dim);
              const statusBadgeClass = getStatusBadge(it.status_inventarisasi);

              return (
                <div
                  key={it.id_dim || idx}
                  onClick={() => setSelectedItem(it)}
                  className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm hover:shadow-md hover:border-indigo-400 dark:hover:border-indigo-600 transition cursor-pointer flex flex-col justify-between space-y-4"
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-[11px] font-mono text-indigo-600 dark:text-indigo-400 font-bold">{it.id_dim}</span>
                        <h4 className="text-sm font-bold text-slate-900 dark:text-white line-clamp-1">{it.instansi}</h4>
                      </div>
                      <span className={cn("px-2 py-0.5 text-[9px] font-bold rounded-md border", pilarBadge.bg)}>
                        {pilarBadge.label}
                      </span>
                    </div>

                    <div className="space-y-1">
                      <div className="text-xs font-semibold text-slate-800 dark:text-slate-200 line-clamp-2">
                        {it.pokok_substansi}
                      </div>
                      <div className="text-[10px] text-slate-500 italic line-clamp-1">
                        {it.pasal_terkait}
                      </div>
                    </div>

                    <div className="text-xs text-slate-600 dark:text-slate-300 bg-slate-50 dark:bg-slate-800/80 p-3 rounded-xl border border-slate-100 dark:border-slate-700/80 space-y-1">
                      <div className="font-semibold text-slate-700 dark:text-slate-300 text-[11px]">Usulan Norma:</div>
                      <p className="line-clamp-3 text-[11px] text-slate-800 dark:text-slate-200">{it.usulan_perubahan}</p>
                    </div>
                  </div>

                  <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-xs">
                    <span className={cn("px-2 py-0.5 text-[10px] font-bold rounded-md border", statusBadgeClass)}>
                      {it.status_inventarisasi}
                    </span>
                    <button 
                      onClick={(e) => { e.stopPropagation(); setSelectedItem(it); }}
                      className="text-indigo-600 dark:text-indigo-400 font-semibold hover:underline flex items-center gap-1"
                    >
                      Detail <ChevronRight size={13} />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Pagination Controls */}
          <div className="p-4 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs">
            <div className="text-slate-500">
              Menampilkan <span className="font-semibold text-slate-800 dark:text-slate-200">{items.length}</span> dari <span className="font-semibold text-slate-800 dark:text-slate-200">{totalRecords}</span> butir rekomendasi
            </div>

            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage(p => Math.max(1, p - 1))}
                className="px-2.5 py-1.5 border border-slate-200 dark:border-slate-700 rounded-lg font-medium disabled:opacity-40 hover:bg-slate-50 dark:hover:bg-slate-800 transition flex items-center gap-1"
              >
                <ChevronLeft size={14} /> Sebelumnya
              </button>
              <span className="font-semibold text-slate-700 dark:text-slate-300">
                Halaman {page} dari {totalPages}
              </span>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                className="px-2.5 py-1.5 border border-slate-200 dark:border-slate-700 rounded-lg font-medium disabled:opacity-40 hover:bg-slate-50 dark:hover:bg-slate-800 transition flex items-center gap-1"
              >
                Berikutnya <ChevronRight size={14} />
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 📄 5. SLIDE-OVER DETAIL DRAWER INSPECTOR */}
      {selectedItem && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex justify-end transition-opacity animate-in fade-in">
          <div className="w-full max-w-2xl bg-white dark:bg-slate-900 h-full shadow-2xl flex flex-col border-l border-slate-200 dark:border-slate-800 overflow-hidden animate-in slide-in-from-right duration-200">
            {/* Drawer Header */}
            <div className="p-6 bg-gradient-to-r from-slate-900 to-indigo-950 text-white flex items-start justify-between gap-4">
              <div className="space-y-1">
                <span className="px-2.5 py-0.5 bg-indigo-500/20 text-indigo-300 text-xs font-mono font-bold rounded-md border border-indigo-400/30">
                  {selectedItem.id_dim}
                </span>
                <h3 className="text-lg font-bold text-white mt-1">{selectedItem.instansi}</h3>
                <p className="text-xs text-slate-300">Surat Resmi: {selectedItem.nomor_surat || '—'} ({selectedItem.tanggal_surat || '—'})</p>
              </div>
              <button
                onClick={() => setSelectedItem(null)}
                className="p-1.5 text-slate-300 hover:text-white hover:bg-white/10 rounded-xl transition"
              >
                <X size={20} />
              </button>
            </div>

            {/* Drawer Body */}
            <div className="p-6 overflow-y-auto space-y-6 flex-1 text-xs">
              {/* Lokus & Taksonomi Tags */}
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3 bg-slate-50 dark:bg-slate-800/80 rounded-xl border border-slate-200 dark:border-slate-700">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Taksonomi 7 Pilar</div>
                  <div className="font-bold text-slate-800 dark:text-slate-100 mt-0.5">{selectedItem.pilar_dim}</div>
                </div>
                <div className="p-3 bg-slate-50 dark:bg-slate-800/80 rounded-xl border border-slate-200 dark:border-slate-700">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Status Inventarisasi</div>
                  <div className="font-bold text-emerald-600 dark:text-emerald-400 mt-0.5">{selectedItem.status_inventarisasi}</div>
                </div>
              </div>

              {/* Lokus UU 23 Target */}
              <div className="space-y-1.5">
                <div className="flex items-center gap-1.5 font-bold text-slate-700 dark:text-slate-300 text-xs">
                  <Scale size={14} className="text-indigo-600" /> Lokus Regulasi Sasaran (UU 23/2014)
                </div>
                <div className="p-3 bg-indigo-50/50 dark:bg-indigo-950/30 rounded-xl border border-indigo-100 dark:border-indigo-900 font-medium text-slate-800 dark:text-slate-200">
                  {selectedItem.pasal_terkait}
                </div>
              </div>

              {/* Pokok Substansi & Isu */}
              <div className="space-y-1.5">
                <div className="flex items-center gap-1.5 font-bold text-slate-700 dark:text-slate-300 text-xs">
                  <Tag size={14} className="text-blue-600" /> Pokok Substansi Usulan
                </div>
                <div className="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 font-semibold text-slate-900 dark:text-white">
                  {selectedItem.pokok_substansi}
                </div>
              </div>

              {/* Permasalahan Lapangan */}
              <div className="space-y-1.5">
                <div className="flex items-center gap-1.5 font-bold text-slate-700 dark:text-slate-300 text-xs">
                  <AlertCircle size={14} className="text-amber-500" /> Permasalahan Lapangan & Kendala Empiris
                </div>
                <div className="p-3 bg-amber-50/40 dark:bg-amber-950/20 rounded-xl border border-amber-200 dark:border-amber-900 text-slate-700 dark:text-slate-300 leading-relaxed">
                  {selectedItem.permasalahan}
                </div>
              </div>

              {/* Usulan Redaksional Norma Baru */}
              <div className="space-y-1.5">
                <div className="flex items-center gap-1.5 font-bold text-slate-700 dark:text-slate-300 text-xs">
                  <FileText size={14} className="text-emerald-600" /> Usulan Redaksional / Formulasi Norma Baru
                </div>
                <div className="p-4 bg-emerald-50/40 dark:bg-emerald-950/20 rounded-xl border border-emerald-200 dark:border-emerald-900 text-slate-900 dark:text-white font-medium leading-relaxed font-sans shadow-sm">
                  {selectedItem.usulan_perubahan}
                </div>
              </div>

              {/* 📎 SUMBER KUTIPAN & RUJUKAN RESMI */}
              <div className="space-y-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                <div className="flex items-center gap-1.5 font-bold text-slate-700 dark:text-slate-300 text-xs">
                  <LinkIcon size={14} className="text-indigo-600" /> Sumber Kutipan & Tautan Berkas Resmi
                </div>

                <div className="space-y-2">
                  {selectedItem.sumber_kutipan && selectedItem.sumber_kutipan.length > 0 ? (
                    selectedItem.sumber_kutipan.map((cit, c_idx) => (
                      <a
                        key={c_idx}
                        href={cit.url}
                        target={cit.target || '_blank'}
                        rel="noreferrer"
                        className="p-3 bg-slate-50 dark:bg-slate-800 hover:bg-indigo-50 dark:hover:bg-indigo-950/50 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-indigo-300 dark:hover:border-indigo-700 flex items-center justify-between group transition"
                      >
                        <div className="space-y-0.5 pr-2">
                          <div className="font-bold text-slate-800 dark:text-slate-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 flex items-center gap-1.5">
                            {cit.kategori === 'eksternal' ? (
                              <FolderOpen size={13} className="text-amber-500" />
                            ) : (
                              <BookOpen size={13} className="text-blue-500" />
                            )}
                            {cit.label}
                          </div>
                          <div className="text-[11px] text-slate-500 dark:text-slate-400">{cit.deskripsi}</div>
                        </div>
                        <ExternalLink size={14} className="text-slate-400 group-hover:text-indigo-600 shrink-0" />
                      </a>
                    ))
                  ) : selectedItem.gdrive_url ? (
                    <a
                      href={selectedItem.gdrive_url}
                      target="_blank"
                      rel="noreferrer"
                      className="p-3 bg-slate-50 dark:bg-slate-800 hover:bg-emerald-50 dark:hover:bg-emerald-950/50 rounded-xl border border-slate-200 dark:border-slate-700 hover:border-emerald-300 flex items-center justify-between group transition"
                    >
                      <div>
                        <div className="font-bold text-slate-800 dark:text-slate-100 group-hover:text-emerald-600">
                          Berkas Otentik Google Drive
                        </div>
                        <div className="text-[11px] text-slate-500">Naskah dinas resmi K/L pengusul</div>
                      </div>
                      <ExternalLink size={14} className="text-slate-400 group-hover:text-emerald-600" />
                    </a>
                  ) : (
                    <div className="text-slate-400 italic">Tidak ada tautan spesifik.</div>
                  )}
                </div>
              </div>

              {/* Metadata Pejabat Penandatangan */}
              <div className="p-3 bg-slate-100 dark:bg-slate-800/60 rounded-xl text-slate-600 dark:text-slate-400 text-[11px] flex items-center gap-2">
                <UserCheck size={15} className="text-slate-500 shrink-0" />
                <span>Penandatangan: <strong>{selectedItem.penandatangan || 'Pejabat Berwenang K/L'}</strong></span>
              </div>
            </div>

            {/* Drawer Footer */}
            <div className="p-4 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/90 flex items-center justify-between">
              <button
                onClick={() => setSelectedItem(null)}
                className="px-4 py-2 border border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-300 rounded-xl hover:bg-slate-100 dark:hover:bg-slate-800 font-medium transition"
              >
                Tutup
              </button>
              {selectedItem.gdrive_url && (
                <a
                  href={selectedItem.gdrive_url}
                  target="_blank"
                  rel="noreferrer"
                  className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold rounded-xl flex items-center gap-1.5 shadow-sm transition"
                >
                  <ExternalLink size={14} /> Buka Berkas Asli (GDrive)
                </a>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
