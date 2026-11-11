import React, { useState, useEffect, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import axios from 'axios';
import {
  Building2, Search, X, ChevronLeft, ChevronRight, ExternalLink, Download,
  Table as TableIcon, Info, AlertCircle, FolderOpen,
  Tag, CheckCircle2, Clock, Eye, Layers
} from 'lucide-react';
import { cn } from '../../lib/utils';

/**
 * Halaman Matriks DIM Daerah (Sarmak 16 Pemerintah Daerah).
 *
 * Sumber data (backend FastAPI `src/routers/evaluasi_uu23.py`):
 * - GET /api/uu23/dim-daerah/summary  -> ringkasan agregat & daftar 16 Pemda
 * - GET /api/uu23/dim-daerah/items    -> 201 butir DIM (page_size=0 = seluruh data)
 *
 * Deep link dari modul Korespondensi:
 *   /evaluasi-uu23/dim-daerah?daerah=Kabupaten Bandung
 */

interface SumberKutipan {
  tipe: string;
  nama_dokumen: string;
  instansi: string;
  nomor_surat: string;
  penandatangan: string;
  gdrive_url: string;
  gdrive_download_url: string;
}

interface DimDaerahSummary {
  judul?: string;
  total_daerah: number;
  total_seluruh_dim: number;
  daftar_daerah: string[];
  ringkasan_disposisi: Record<string, number>;
  gdrive_folder_url?: string;
}

interface DimDaerahItem {
  id_dim: string;
  daerah: string;
  tingkat_wilayah: string;
  provinsi: string;
  instansi_pengusul: string;
  nomor_surat: string;
  tanggal_surat: string;
  penandatangan: string;
  pasal_terkait: string;
  bidang_urusan: string;
  sub_urusan: string;
  pokok_substansi: string;
  permasalahan: string;
  usulan_perubahan: string;
  pilar_dim: string;
  kategori_aksi: string;
  disposisi_kode: string;
  status_rekomendasi: string;
  status_inventarisasi: string;
  gdrive_url: string;
  filename: string;
  sumber_kutipan?: SumberKutipan[];
}

const PILAR_OPTIONS = ['SEMUA', 'Pilar 1', 'Pilar 2', 'Pilar 3', 'Pilar 4', 'Pilar 5', 'Pilar 6', 'Pilar 7'];
const DISPOSISI_OPTIONS = ['SEMUA', 'APPROVED', 'PARKING_LOT', 'ENCLAVE', 'ALTERNATIVE_VEHICLE', 'OUT_OF_SCOPE', 'FUTURE_AGENDA'];
const PAGE_SIZE = 15;

const getPilarBadge = (pilar: string): { bg: string; label: string } => {
  if (pilar.includes('Pilar 1')) return { bg: 'bg-blue-50 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 border-blue-200 dark:border-blue-800', label: 'Pilar 1: Norma' };
  if (pilar.includes('Pilar 2')) return { bg: 'bg-slate-50 dark:bg-slate-900 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700', label: 'Pilar 2: Editorial' };
  if (pilar.includes('Pilar 3')) return { bg: 'bg-indigo-50 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 border-indigo-200 dark:border-indigo-800', label: 'Pilar 3: Hierarki' };
  if (pilar.includes('Pilar 4')) return { bg: 'bg-purple-50 dark:bg-purple-950/40 text-purple-700 dark:text-purple-300 border-purple-200 dark:border-purple-800', label: 'Pilar 4: Yurisdiksi' };
  if (pilar.includes('Pilar 5')) return { bg: 'bg-teal-50 dark:bg-teal-950/40 text-teal-700 dark:text-teal-300 border-teal-200 dark:border-teal-800', label: 'Pilar 5: Mandat' };
  if (pilar.includes('Pilar 6')) return { bg: 'bg-cyan-50 dark:bg-cyan-950/40 text-cyan-700 dark:text-cyan-300 border-cyan-200 dark:border-cyan-800', label: 'Pilar 6: Disposisi' };
  if (pilar.includes('Pilar 7')) return { bg: 'bg-amber-50 dark:bg-amber-950/40 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800', label: 'Pilar 7: Governance' };
  return { bg: 'bg-gray-50 text-gray-700 border-gray-200', label: pilar || '—' };
};

const getDisposisiBadge = (kode: string): string => {
  switch ((kode || '').toUpperCase()) {
    case 'APPROVED':
      return 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800';
    case 'PARKING_LOT':
      return 'bg-amber-50 dark:bg-amber-950/50 text-amber-700 dark:text-amber-300 border-amber-200 dark:border-amber-800';
    case 'ENCLAVE':
      return 'bg-purple-50 dark:bg-purple-950/50 text-purple-700 dark:text-purple-300 border-purple-200 dark:border-purple-800';
    case 'ALTERNATIVE_VEHICLE':
      return 'bg-sky-50 dark:bg-sky-950/50 text-sky-700 dark:text-sky-300 border-sky-200 dark:border-sky-800';
    case 'OUT_OF_SCOPE':
      return 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300 border-rose-200 dark:border-rose-800';
    default:
      return 'bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700';
  }
};

export default function DimDaerahPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [summary, setSummary] = useState<DimDaerahSummary | null>(null);
  const [items, setItems] = useState<DimDaerahItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters (client-side agar paginasi & hitungan selalu akurat)
  const [search, setSearch] = useState('');
  const [selectedDaerah, setSelectedDaerah] = useState<string>(searchParams.get('daerah') || 'SEMUA');
  const [selectedPilar, setSelectedPilar] = useState('SEMUA');
  const [selectedDisposisi, setSelectedDisposisi] = useState('SEMUA');
  const [page, setPage] = useState(1);

  // Modal drawer detail butir
  const [selectedItem, setSelectedItem] = useState<DimDaerahItem | null>(null);

  const fetchAll = async () => {
    try {
      setLoading(true);
      setError(null);
      const [sumRes, itemRes] = await Promise.all([
        axios.get('/api/uu23/dim-daerah/summary'),
        axios.get('/api/uu23/dim-daerah/items', { params: { page_size: 0 } })
      ]);
      if (sumRes.data?.status === 'success') setSummary(sumRes.data);
      if (itemRes.data?.status === 'success') setItems(itemRes.data.data || []);
    } catch (err) {
      console.error('Gagal memuat DIM Daerah:', err);
      setError('Gagal memuat data DIM Daerah dari server. Pastikan master `master_dim_pemda_uu23.json` tersedia.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAll();
  }, []);

  // Sinkronkan state filter dengan query param `?daerah=` (deep link dari Korespondensi)
  useEffect(() => {
    const daerahParam = searchParams.get('daerah');
    if (daerahParam) {
      setSelectedDaerah(daerahParam);
      setPage(1);
    }
  }, [searchParams]);

  const filteredItems = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items.filter(it => {
      if (selectedDaerah !== 'SEMUA' && it.daerah !== selectedDaerah) return false;
      if (selectedPilar !== 'SEMUA' && !(it.pilar_dim || '').startsWith(selectedPilar)) return false;
      if (selectedDisposisi !== 'SEMUA' && (it.disposisi_kode || '').toUpperCase() !== selectedDisposisi) return false;
      if (q) {
        return (
          (it.daerah || '').toLowerCase().includes(q) ||
          (it.instansi_pengusul || '').toLowerCase().includes(q) ||
          (it.bidang_urusan || '').toLowerCase().includes(q) ||
          (it.sub_urusan || '').toLowerCase().includes(q) ||
          (it.pokok_substansi || '').toLowerCase().includes(q) ||
          (it.permasalahan || '').toLowerCase().includes(q) ||
          (it.usulan_perubahan || '').toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [items, selectedDaerah, selectedPilar, selectedDisposisi, search]);

  const totalPages = Math.max(1, Math.ceil(filteredItems.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const pageItems = filteredItems.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  const resetPageAnd = (fn: () => void) => {
    fn();
    setPage(1);
  };

  const handleSelectDaerah = (d: string) => {
    setSelectedDaerah(d);
    setPage(1);
    // Bersihkan query param agar deep link tidak menahan filter saat user ganti manual
    if (searchParams.get('daerah')) {
      const next = new URLSearchParams(searchParams);
      next.delete('daerah');
      setSearchParams(next, { replace: true });
    }
  };

  const renderPagination = () => (
    <div className="flex items-center justify-between pt-4 border-t border-slate-100 dark:border-slate-800">
      <div className="text-[11px] text-slate-500 dark:text-slate-400 font-medium">
        Halaman <strong className="text-slate-800 dark:text-white">{safePage}</strong> dari{' '}
        <strong className="text-slate-800 dark:text-white">{totalPages}</strong> •{' '}
        <strong className="text-slate-800 dark:text-white">{filteredItems.length}</strong> butir DIM
      </div>
      <div className="flex items-center gap-1.5">
        <button
          onClick={() => setPage(p => Math.max(1, p - 1))}
          disabled={safePage <= 1}
          className="px-2.5 py-1.5 border border-slate-200 dark:border-slate-700 rounded-lg text-xs font-semibold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition"
        >
          <ChevronLeft size={14} />
        </button>
        <button
          onClick={() => setPage(p => Math.min(totalPages, p + 1))}
          disabled={safePage >= totalPages}
          className="px-2.5 py-1.5 border border-slate-200 dark:border-slate-700 rounded-lg text-xs font-semibold text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition"
        >
          <ChevronRight size={14} />
        </button>
      </div>
    </div>
  );

  return (
    <div className="space-y-6 animate-fadeIn pb-12">
      {/* 🌟 1. HEADER BANNER */}
      <div className="bg-gradient-to-r from-emerald-950 via-slate-900 to-indigo-950 text-white p-6 sm:p-7 rounded-3xl border border-emerald-500/20 shadow-lg flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="px-2.5 py-0.5 bg-emerald-500/30 text-emerald-300 font-extrabold text-[10px] rounded-md uppercase tracking-wider">
              Grand Master DIM • 16 Pemerintah Daerah
            </span>
            <span className="px-2.5 py-0.5 bg-amber-500/20 text-amber-300 border border-amber-400/30 text-[10px] font-bold rounded-md">
              Taksonomi 7 Pilar DIM v2.0
            </span>
          </div>
          <h2 className="text-xl sm:text-2xl font-black tracking-tight text-white flex items-center gap-2">
            <Building2 className="text-emerald-400 shrink-0" size={24} />
            Matriks DIM Daerah (Sarmak Pemda)
          </h2>
          <p className="text-xs text-slate-300 max-w-2xl">
            {summary?.judul || 'Butir Daftar Inventarisasi Masalah (DIM) dari Saran & Masukan 16 Pemerintah Daerah terkait revisi UU No. 23 Tahun 2014, terklasifikasi 7 Pilar dan Matriks Disposisi DIM.'}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={fetchAll}
            className="px-3.5 py-2 bg-white/10 hover:bg-white/20 border border-white/20 text-white text-xs font-bold rounded-xl flex items-center gap-1.5 transition"
            title="Muat ulang data DIM Daerah"
          >
            <Layers size={14} /> Muat Ulang
          </button>
          {summary?.gdrive_folder_url && (
            <a
              href={summary.gdrive_folder_url}
              target="_blank"
              rel="noreferrer"
              className="px-3.5 py-2 bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 text-white text-xs font-bold rounded-xl shadow-sm flex items-center gap-1.5 transition"
            >
              <FolderOpen size={14} /> Folder GDrive
            </a>
          )}
        </div>
      </div>

      {/* 📊 2. STAT CARDS */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          { label: 'Entitas Pemda', value: summary?.total_daerah ?? '—', icon: Building2, tone: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/40' },
          { label: 'Total Butir DIM', value: summary?.total_seluruh_dim ?? '—', icon: TableIcon, tone: 'text-indigo-600 bg-indigo-50 dark:bg-indigo-950/40' },
          { label: '✅ APPROVED', value: summary?.ringkasan_disposisi?.APPROVED ?? '—', icon: CheckCircle2, tone: 'text-teal-600 bg-teal-50 dark:bg-teal-950/40' },
          { label: '⏱ PARKING LOT', value: summary?.ringkasan_disposisi?.PARKING_LOT ?? '—', icon: Clock, tone: 'text-amber-600 bg-amber-50 dark:bg-amber-950/40' }
        ].map((s, i) => (
          <div key={i} className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-4 flex items-center gap-3 shadow-sm">
            <div className={cn('p-2.5 rounded-xl', s.tone)}>
              <s.icon size={18} />
            </div>
            <div>
              <div className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">{s.label}</div>
              <div className="text-xl font-black text-slate-900 dark:text-white leading-tight">{s.value}</div>
            </div>
          </div>
        ))}
      </div>

      {/* 🔍 3. FILTERS */}
      <div className="bg-white dark:bg-slate-900 p-5 sm:p-6 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row gap-3 items-center justify-between">
          <div className="relative flex-1 w-full">
            <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Cari daerah, bidang urusan, pokok substansi, permasalahan, atau usulan perubahan..."
              value={search}
              onChange={(e) => resetPageAnd(() => setSearch(e.target.value))}
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:bg-white dark:text-white transition-all"
            />
            {search && (
              <button
                onClick={() => resetPageAnd(() => setSearch(''))}
                className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
              >
                <X size={14} />
              </button>
            )}
          </div>
          <div className="text-xs text-slate-500 dark:text-slate-400 whitespace-nowrap font-medium">
            Menampilkan <strong className="text-slate-900 dark:text-white font-bold">{filteredItems.length}</strong> Butir DIM
          </div>
        </div>

        {/* Filter Daerah */}
        <div className="space-y-2 pt-3 border-t border-slate-100 dark:border-slate-800">
          <div className="text-[11px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
            <Building2 size={12} /> Pemerintah Daerah Pengusul
          </div>
          <div className="flex flex-wrap gap-1.5">
            <button
              onClick={() => handleSelectDaerah('SEMUA')}
              className={cn(
                'px-2.5 py-1 text-[11px] font-semibold rounded-lg border transition',
                selectedDaerah === 'SEMUA'
                  ? 'bg-emerald-600 text-white border-emerald-600 shadow-sm'
                  : 'bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100'
              )}
            >
              Semua Daerah
            </button>
            {(summary?.daftar_daerah || []).map(d => (
              <button
                key={d}
                onClick={() => handleSelectDaerah(d)}
                className={cn(
                  'px-2.5 py-1 text-[11px] font-semibold rounded-lg border transition',
                  selectedDaerah === d
                    ? 'bg-emerald-600 text-white border-emerald-600 shadow-sm'
                    : 'bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100'
                )}
              >
                {d}
              </button>
            ))}
          </div>
        </div>

        {/* Filter Pilar & Disposisi */}
        <div className="grid md:grid-cols-2 gap-4 pt-3 border-t border-slate-100 dark:border-slate-800">
          <div className="space-y-2">
            <div className="text-[11px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <Tag size={12} /> Taksonomi 7 Pilar
            </div>
            <div className="flex flex-wrap gap-1.5">
              {PILAR_OPTIONS.map(p => (
                <button
                  key={p}
                  onClick={() => resetPageAnd(() => setSelectedPilar(p))}
                  className={cn(
                    'px-2.5 py-1 text-[11px] font-semibold rounded-lg border transition',
                    selectedPilar === p
                      ? 'bg-indigo-600 text-white border-indigo-600 shadow-sm'
                      : 'bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100'
                  )}
                >
                  {p === 'SEMUA' ? 'Semua Pilar' : p}
                </button>
              ))}
            </div>
          </div>
          <div className="space-y-2">
            <div className="text-[11px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <CheckCircle2 size={12} /> Matriks Disposisi DIM
            </div>
            <div className="flex flex-wrap gap-1.5">
              {DISPOSISI_OPTIONS.map(dp => (
                <button
                  key={dp}
                  onClick={() => resetPageAnd(() => setSelectedDisposisi(dp))}
                  className={cn(
                    'px-2.5 py-1 text-[11px] font-semibold rounded-lg border transition',
                    selectedDisposisi === dp
                      ? 'bg-teal-600 text-white border-teal-600 shadow-sm'
                      : 'bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100'
                  )}
                >
                  {dp === 'SEMUA' ? 'Semua' : dp.replace('_', ' ')}
                  {summary?.ringkasan_disposisi?.[dp] != null && dp !== 'SEMUA' && (
                    <span className="ml-1 opacity-70">({summary.ringkasan_disposisi[dp]})</span>
                  )}
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* 📋 4. TABLE */}
      <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center space-y-3">
            <div className="w-8 h-8 border-3 border-emerald-600 border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-sm font-semibold text-slate-600 dark:text-slate-400">Memuat Matriks DIM Daerah...</p>
          </div>
        ) : error ? (
          <div className="p-12 text-center space-y-2">
            <AlertCircle size={32} className="mx-auto text-rose-500" />
            <h3 className="text-base font-bold text-slate-800 dark:text-white">Gagal memuat data</h3>
            <p className="text-xs text-slate-500 max-w-md mx-auto">{error}</p>
            <button
              onClick={fetchAll}
              className="mt-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-bold rounded-xl transition"
            >
              Coba Lagi
            </button>
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="p-12 text-center space-y-2">
            <Info size={32} className="mx-auto text-slate-400" />
            <h3 className="text-base font-bold text-slate-800 dark:text-white">Tidak ada butir DIM yang cocok</h3>
            <p className="text-xs text-slate-500">Coba ubah kata kunci, pilih daerah lain, atau reset filter pilar/disposisi.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-slate-900 text-white font-bold">
                  <th className="py-3.5 px-4 w-12 text-center border-r border-slate-800">No</th>
                  <th className="py-3.5 px-4 w-56 border-r border-slate-800">Daerah & Instansi Pengusul</th>
                  <th className="py-3.5 px-4 w-56 border-r border-slate-800">Bidang / Sub-Urusan</th>
                  <th className="py-3.5 px-4 border-r border-slate-800">Pokok Substansi & Permasalahan</th>
                  <th className="py-3.5 px-4 w-52 border-r border-slate-800">Pilar & Disposisi</th>
                  <th className="py-3.5 px-4 w-28 text-center">Aksi</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {pageItems.map((item, idx) => {
                  const pilarBadge = getPilarBadge(item.pilar_dim || '');
                  return (
                    <tr
                      key={item.id_dim || idx}
                      onClick={() => setSelectedItem(item)}
                      className="hover:bg-emerald-50/40 dark:hover:bg-emerald-950/20 cursor-pointer transition-colors"
                    >
                      <td className="py-3.5 px-4 font-mono text-slate-400 text-center font-medium">
                        {(safePage - 1) * PAGE_SIZE + idx + 1}
                      </td>
                      <td className="py-3.5 px-4">
                        <div className="font-bold text-slate-900 dark:text-white line-clamp-1 text-[13px]">{item.daerah}</div>
                        <span className="inline-block px-1.5 py-0.2 text-[9px] font-bold rounded mt-1 border bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800">
                          {item.tingkat_wilayah} • {item.provinsi}
                        </span>
                        <div className="text-[10px] text-slate-500 mt-0.5 truncate">{item.instansi_pengusul}</div>
                      </td>
                      <td className="py-3.5 px-4">
                        <div className="font-semibold text-slate-800 dark:text-slate-200 text-[12px]">{item.bidang_urusan || '—'}</div>
                        <div className="text-[10px] text-slate-400 mt-0.5">{item.sub_urusan || '—'}</div>
                      </td>
                      <td className="py-3.5 px-4 text-slate-800 dark:text-slate-200 leading-relaxed">
                        <div className="font-semibold text-slate-900 dark:text-white line-clamp-2 text-[12px]">{item.pokok_substansi || '—'}</div>
                        <div className="text-[10px] text-slate-400 line-clamp-1 mt-0.5">{item.permasalahan}</div>
                      </td>
                      <td className="py-3.5 px-4">
                        <span className={cn('inline-block px-2 py-0.5 text-[9px] font-bold rounded-md border', pilarBadge.bg)}>
                          {pilarBadge.label}
                        </span>
                        <div className="mt-1">
                          <span className={cn('inline-block px-2 py-0.5 text-[9px] font-bold rounded-md border', getDisposisiBadge(item.disposisi_kode))}>
                            {item.disposisi_kode || '—'}
                          </span>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-center" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center justify-center gap-1.5">
                          <button
                            onClick={() => setSelectedItem(item)}
                            className="px-2 py-1 bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 rounded-lg text-[10px] font-bold inline-flex items-center gap-1 transition"
                            title="Lihat Detail Butir"
                          >
                            <Eye size={12} /> Detail
                          </button>
                          {item.gdrive_url && (
                            <a
                              href={item.gdrive_url}
                              target="_blank"
                              rel="noreferrer"
                              className="px-2 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800 rounded-lg text-[10px] font-bold inline-flex items-center gap-1 transition"
                              title="Buka Berkas Google Drive Asli"
                            >
                              <ExternalLink size={12} /> Berkas
                            </a>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <div className="px-4 pb-4">{renderPagination()}</div>
          </div>
        )}
      </div>

      {/* 📄 5. DETAIL MODAL DRAWER */}
      {selectedItem && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex justify-end transition-opacity animate-in fade-in">
          <div className="w-full max-w-xl bg-white dark:bg-slate-900 h-full shadow-2xl flex flex-col border-l border-slate-200 dark:border-slate-800 overflow-hidden animate-in slide-in-from-right duration-200">
            {/* Header */}
            <div className="p-6 bg-gradient-to-r from-emerald-950 to-slate-900 text-white flex items-start justify-between gap-4">
              <div className="space-y-1">
                <span className="px-2.5 py-0.5 bg-emerald-500/30 text-emerald-300 text-xs font-mono font-bold rounded-md">
                  {selectedItem.id_dim}
                </span>
                <h3 className="text-lg font-bold text-white mt-1">{selectedItem.daerah}</h3>
                <p className="text-xs text-emerald-200/80">
                  {selectedItem.tingkat_wilayah} • {selectedItem.provinsi} • {selectedItem.bidang_urusan}
                </p>
              </div>
              <button
                onClick={() => setSelectedItem(null)}
                className="p-1.5 text-slate-300 hover:text-white hover:bg-white/10 rounded-xl transition"
              >
                <X size={20} />
              </button>
            </div>

            {/* Body */}
            <div className="p-6 overflow-y-auto space-y-5 flex-1 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div className="p-3.5 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 space-y-1">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Nomor Surat</div>
                  <div className="font-mono font-bold text-sm text-slate-900 dark:text-white">{selectedItem.nomor_surat || '—'}</div>
                </div>
                <div className="p-3.5 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 space-y-1">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Tanggal</div>
                  <div className="font-mono font-bold text-sm text-slate-900 dark:text-white">{selectedItem.tanggal_surat || '—'}</div>
                </div>
              </div>

              <div className="space-y-1">
                <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">Pejabat Penandatangan</div>
                <div className="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 font-medium text-slate-800 dark:text-slate-200">
                  {selectedItem.penandatangan || '—'}
                </div>
              </div>

              <div className="space-y-1">
                <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">Pokok Substansi</div>
                <div className="p-3.5 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 font-semibold text-slate-900 dark:text-white leading-relaxed">
                  {selectedItem.pokok_substansi || '—'}
                </div>
              </div>

              <div className="space-y-1">
                <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">Permasalahan Lapangan</div>
                <div className="p-3.5 bg-amber-50 dark:bg-amber-950/30 text-amber-900 dark:text-amber-200 border border-amber-200 dark:border-amber-900 rounded-xl leading-relaxed">
                  {selectedItem.permasalahan || '—'}
                </div>
              </div>

              <div className="space-y-1">
                <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">Usulan Perubahan</div>
                <div className="p-3.5 bg-emerald-50 dark:bg-emerald-950/30 text-emerald-900 dark:text-emerald-200 border border-emerald-200 dark:border-emerald-900 rounded-xl leading-relaxed whitespace-pre-line">
                  {(selectedItem.usulan_perubahan || '—').trim()}
                </div>
              </div>

              <div className="space-y-1">
                <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">Pasal Terkait & Rujukan</div>
                <div className="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 leading-relaxed text-slate-700 dark:text-slate-300">
                  {selectedItem.pasal_terkait || '—'}
                </div>
              </div>

              {/* Klasifikasi 7 Pilar & Disposisi */}
              <div className="space-y-2">
                <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">Klasifikasi 7 Pilar DIM</div>
                <div className="p-3.5 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 space-y-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className={cn('px-2 py-0.5 text-[10px] font-bold rounded-md border', getPilarBadge(selectedItem.pilar_dim || '').bg)}>
                      {getPilarBadge(selectedItem.pilar_dim || '').label}
                    </span>
                    <span className={cn('px-2 py-0.5 text-[10px] font-bold rounded-md border', getDisposisiBadge(selectedItem.disposisi_kode))}>
                      {selectedItem.status_rekomendasi || selectedItem.disposisi_kode}
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-600 dark:text-slate-400">
                    <span className="font-semibold text-slate-700 dark:text-slate-300">Aksi:</span> {selectedItem.kategori_aksi || '—'}
                  </div>
                  <div className="text-[11px] text-slate-600 dark:text-slate-400">
                    <span className="font-semibold text-slate-700 dark:text-slate-300">Status:</span> {selectedItem.status_inventarisasi || '—'}
                  </div>
                  <div className="text-[11px] text-slate-600 dark:text-slate-400 line-clamp-2">
                    <span className="font-semibold text-slate-700 dark:text-slate-300">Pilar lengkap:</span> {selectedItem.pilar_dim || '—'}
                  </div>
                </div>
              </div>

              {/* Berkas Otentik */}
              {selectedItem.filename && (
                <div className="space-y-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                  <div className="font-bold text-slate-700 dark:text-slate-300 text-[11px] flex items-center gap-1.5">
                    <FolderOpen size={14} className="text-emerald-500" /> Berkas Otentik Pemda
                  </div>
                  <div className="p-2.5 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 font-semibold text-slate-800 dark:text-slate-200 break-words">
                    📄 {selectedItem.filename}
                  </div>
                  {(selectedItem.sumber_kutipan || []).length > 0 && (
                    <div className="flex flex-wrap gap-1.5">
                      {(selectedItem.sumber_kutipan || []).map((sk, i) => (
                        <React.Fragment key={i}>
                          {sk.gdrive_url && (
                            <a
                              href={sk.gdrive_url}
                              target="_blank"
                              rel="noreferrer"
                              className="px-2.5 py-1 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 rounded-lg text-[10px] font-bold inline-flex items-center gap-1 transition text-slate-700 dark:text-slate-300"
                            >
                              <ExternalLink size={11} /> Lihat di GDrive
                            </a>
                          )}
                          {sk.gdrive_download_url && (
                            <a
                              href={sk.gdrive_download_url}
                              target="_blank"
                              rel="noreferrer"
                              className="px-2.5 py-1 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 hover:bg-emerald-100 rounded-lg text-[10px] font-bold inline-flex items-center gap-1 transition text-emerald-700 dark:text-emerald-300"
                            >
                              <Download size={11} /> Unduh
                            </a>
                          )}
                        </React.Fragment>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Footer */}
            <div className="p-4 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/90 flex items-center justify-between">
              <button
                onClick={() => setSelectedItem(null)}
                className="px-4 py-2 border border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-300 rounded-xl hover:bg-slate-100 font-medium transition"
              >
                Tutup
              </button>
              {selectedItem.gdrive_url && (
                <a
                  href={selectedItem.gdrive_url}
                  target="_blank"
                  rel="noreferrer"
                  className="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl flex items-center gap-1.5 transition text-xs"
                >
                  <ExternalLink size={14} /> Buka GDrive
                </a>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
