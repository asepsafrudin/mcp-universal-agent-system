import React, { useState, useEffect, useMemo } from 'react';
import axios from 'axios';
import { 
  Mail, Search, Filter, Calendar, ExternalLink, FileText, 
  CheckCircle2, Clock, Building2, Tag, ArrowUpRight, Info,
  Sparkles, FolderOpen, Table as TableIcon, Layers, ChevronRight, X, Download
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { cn } from '../../lib/utils';

export interface ExtendedKorespondensiItem {
  id: string;
  unique_id: string;
  kategori?: string; // "SARMAK_KL" | "SARMAK_DAERAH" | "SURAT_EKSTERNAL"
  kategori_label?: string;
  dari: string;
  nomor_surat: string;
  tanggal_surat: string;
  tahun_arsip?: string;
  penandatangan?: string;
  hal: string;
  disposisi: string;
  total_files?: number;
  file_url?: string;
  all_files?: Array<{ filename?: string; tipe?: string; gdrive_url?: string; gdrive_download_url?: string; size?: string }>;
  dim_link?: string;
  // Khusus record SARMAK_DAERAH (sumber: storage/reports/index_sarmak_daerah.json)
  file_download_url?: string;
  file_sha256?: string;
  size?: string;
  butir_usulan?: string[];
  pasal_terdampak?: string[];
  catatan?: string;
  daerah?: string;
}

export interface SarmakDaerahMeta {
  status: 'ok' | 'warning' | 'error';
  total_records: number;
  invalid_records: number;
  terakhir_sinkronisasi: string | null;
  is_stale: boolean | null;
  staleness_days: number;
  age_days?: number;
  message?: string;
}

export default function KorespondensiPage() {
  const [korespondensiList, setKorespondensiList] = useState<ExtendedKorespondensiItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedKategori, setSelectedKategori] = useState<string>('ALL');
  const [selectedTahun, setSelectedTahun] = useState<string>('ALL');
  const [selectedLetter, setSelectedLetter] = useState<ExtendedKorespondensiItem | null>(null);
  const [sarmakDaerahMeta, setSarmakDaerahMeta] = useState<SarmakDaerahMeta | null>(null);

  const fetchKorespondensi = async () => {
    try {
      setLoading(true);
      const res = await axios.get('/api/uu23/korespondensi');
      if (res.data && res.data.data) {
        setKorespondensiList(res.data.data);
      }
      if (res.data && res.data.sarmak_daerah_meta) {
        setSarmakDaerahMeta(res.data.sarmak_daerah_meta);
      }
    } catch (err) {
      console.error("Gagal memuat korespondensi masukan:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchKorespondensi();
  }, []);

  // Filtered List
  const filteredList = useMemo(() => {
    return korespondensiList.filter(item => {
      // Filter Kategori
      if (selectedKategori !== 'ALL') {
        if (item.kategori !== selectedKategori) return false;
      }

      // Filter Tahun
      if (selectedTahun !== 'ALL') {
        const itemTahun = item.tahun_arsip ? String(item.tahun_arsip) : (item.tanggal_surat?.slice(0, 4) || '2025');
        if (itemTahun !== selectedTahun) return false;
      }

      // Filter Search
      if (searchQuery) {
        const q = searchQuery.toLowerCase();
        return (
          item.dari.toLowerCase().includes(q) ||
          item.hal.toLowerCase().includes(q) ||
          item.disposisi.toLowerCase().includes(q) ||
          (item.nomor_surat && item.nomor_surat.toLowerCase().includes(q)) ||
          (item.penandatangan && item.penandatangan.toLowerCase().includes(q))
        );
      }

      return true;
    });
  }, [korespondensiList, selectedKategori, selectedTahun, searchQuery]);

  const countKL = korespondensiList.filter(k => k.kategori === 'SARMAK_KL').length;
  // Sarmak Daerah dikonsolidasi per Pemda (16 baris); berkas otentik total = 19.
  const countDaerah = korespondensiList.filter(k => k.kategori === 'SARMAK_DAERAH').length;
  const countEksternal = korespondensiList.filter(k => k.kategori === 'SURAT_EKSTERNAL').length;
  const uniquePemda = useMemo(
    () => new Set(korespondensiList.filter(k => k.kategori === 'SARMAK_DAERAH').map(k => k.dari)).size,
    [korespondensiList]
  );
  const totalBerkasDaerah = useMemo(
    () => korespondensiList
      .filter(k => k.kategori === 'SARMAK_DAERAH')
      .reduce((sum, k) => sum + (k.total_files || 1), 0),
    [korespondensiList]
  );

  return (
    <div className="space-y-6 animate-fadeIn pb-12">
      {/* 🌟 1. HEADER BANNER */}
      <div className="bg-gradient-to-r from-amber-950 via-slate-900 to-indigo-950 text-white p-6 sm:p-7 rounded-3xl border border-amber-500/20 shadow-lg flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="px-2.5 py-0.5 bg-amber-500/30 text-amber-300 font-extrabold text-[10px] rounded-md uppercase tracking-wider">
              Intelijen Korespondensi Masukan Daerah & K/L
            </span>
            <span className="px-2.5 py-0.5 bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-[10px] font-bold rounded-md">
              Terintegrasi Master GDrive & DIM
            </span>
            {sarmakDaerahMeta && (
              <span
                className={cn(
                  "px-2.5 py-0.5 border text-[10px] font-bold rounded-md inline-flex items-center gap-1",
                  sarmakDaerahMeta.status === 'error'
                    ? "bg-rose-500/20 text-rose-300 border-rose-400/30"
                    : (sarmakDaerahMeta.is_stale || sarmakDaerahMeta.status === 'warning')
                      ? "bg-amber-500/20 text-amber-300 border-amber-400/30"
                      : "bg-emerald-500/20 text-emerald-300 border-emerald-400/30"
                )}
                title={sarmakDaerahMeta.message || `Sumber: index_sarmak_daerah.json — ${sarmakDaerahMeta.total_records} berkas • ${sarmakDaerahMeta.invalid_records} tidak valid`}
              >
                <Clock size={11} />
                {sarmakDaerahMeta.status === 'error'
                  ? 'Index Daerah gagal dimuat'
                  : `${sarmakDaerahMeta.is_stale ? '⚠️ Data mungkin basi' : 'Sinkron'}: ${sarmakDaerahMeta.terakhir_sinkronisasi ? sarmakDaerahMeta.terakhir_sinkronisasi.slice(0, 16) : '—'}`}
              </span>
            )}
          </div>
          <h2 className="text-xl sm:text-2xl font-black tracking-tight text-white flex items-center gap-2">
            <Mail className="text-amber-400 shrink-0" size={24} />
            Arsip & Registrasi Surat Masuk Evaluasi UU 23
          </h2>
          <p className="text-xs text-slate-300">
            Penelusuran berkas surat dinas resmi dari 24 Kementerian/Lembaga Negara dan Pemerintah Daerah terkait usulan perubahan UU 23/2014, lengkap dengan akses naskah asli Google Drive.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            to="/evaluasi-uu23/dim-kl"
            className="px-4 py-2 bg-gradient-to-r from-teal-600 to-emerald-600 hover:from-teal-700 hover:to-emerald-700 text-white text-xs font-bold rounded-xl shadow-sm flex items-center gap-1.5 transition"
          >
            <TableIcon size={14} /> DIM K/L (109 Butir)
          </Link>
          <Link
            to="/evaluasi-uu23/dim-daerah"
            className="px-4 py-2 bg-white/10 hover:bg-white/20 border border-white/20 text-white text-xs font-bold rounded-xl shadow-sm flex items-center gap-1.5 transition"
            title="Matriks DIM Daerah — 201 butir dari 16 Pemerintah Daerah"
          >
            <Building2 size={14} /> DIM Daerah (201 Butir)
          </Link>
        </div>
      </div>

      {/* 🔍 2. SEARCH & DUAL FILTERS (KATEGORI & TAHUN) */}
      <div className="bg-white dark:bg-slate-900 p-5 sm:p-6 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row gap-3 items-center justify-between">
          <div className="relative flex-1 w-full">
            <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Cari instansi pengirim (K/L atau Pemda), perihal surat, nomor dinas, atau pejabat..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-amber-500 focus:bg-white dark:text-white transition-all"
            />
            {searchQuery && (
              <button 
                onClick={() => setSearchQuery('')}
                className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
              >
                <X size={14} />
              </button>
            )}
          </div>

          <div className="text-xs text-slate-500 dark:text-slate-400 whitespace-nowrap font-medium self-end sm:self-center">
            Menampilkan <strong className="text-slate-900 dark:text-white font-bold">{filteredList.length}</strong> Surat Masuk
          </div>
        </div>

        {/* CATEGORY & MULTI-YEAR FILTER TABS */}
        <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-3 pt-3 border-t border-slate-100 dark:border-slate-800">
          {/* Category Tabs */}
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
            <button
              onClick={() => setSelectedKategori('ALL')}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-lg border whitespace-nowrap transition",
                selectedKategori === 'ALL'
                  ? "bg-slate-900 text-white border-slate-900 dark:bg-amber-600 dark:border-amber-600"
                  : "bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100"
              )}
            >
              Semua Sumber ({korespondensiList.length})
            </button>

            <button
              onClick={() => setSelectedKategori('SARMAK_KL')}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-lg border whitespace-nowrap transition flex items-center gap-1.5",
                selectedKategori === 'SARMAK_KL'
                  ? "bg-indigo-600 text-white border-indigo-600 shadow-sm"
                  : "bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100"
              )}
            >
              <span>🏛️ Sarmak K/L (24 Instansi)</span>
              <span className={cn("px-1.5 py-0.2 rounded-full text-[10px]", selectedKategori === 'SARMAK_KL' ? "bg-white/20 text-white" : "bg-slate-200 dark:bg-slate-700 text-slate-700")}>
                {countKL}
              </span>
            </button>

            <button
              onClick={() => setSelectedKategori('SARMAK_DAERAH')}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-lg border whitespace-nowrap transition flex items-center gap-1.5",
                selectedKategori === 'SARMAK_DAERAH'
                  ? "bg-emerald-600 text-white border-emerald-600 shadow-sm"
                  : "bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100"
              )}
            >
              <span>🏢 Sarmak Pemda (Daerah)</span>
              <span className={cn("px-1.5 py-0.2 rounded-full text-[10px]", selectedKategori === 'SARMAK_DAERAH' ? "bg-white/20 text-white" : "bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300")} title={`${countDaerah} Pemerintah Daerah • ${totalBerkasDaerah} berkas otentik`}>
                {countDaerah} Pemda • {totalBerkasDaerah} Berkas
              </span>
            </button>

            <button
              onClick={() => setSelectedKategori('SURAT_EKSTERNAL')}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-lg border whitespace-nowrap transition flex items-center gap-1.5",
                selectedKategori === 'SURAT_EKSTERNAL'
                  ? "bg-purple-600 text-white border-purple-600 shadow-sm"
                  : "bg-slate-50 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-slate-100"
              )}
            >
              <span>📬 Register PUU</span>
              <span className={cn("px-1.5 py-0.2 rounded-full text-[10px]", selectedKategori === 'SURAT_EKSTERNAL' ? "bg-white/20 text-white" : "bg-slate-200 dark:bg-slate-700 text-slate-700")}>
                {countEksternal}
              </span>
            </button>
          </div>

          {/* Year Filter */}
          <div className="inline-flex p-1 bg-slate-100 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 text-xs">
            {['ALL', '2026', '2025', '2024'].map(th => (
              <button
                key={th}
                onClick={() => setSelectedTahun(th)}
                className={cn(
                  "px-2.5 py-1 rounded-lg font-semibold transition",
                  selectedTahun === th
                    ? "bg-white dark:bg-slate-900 text-amber-600 dark:text-amber-400 shadow-xs font-bold"
                    : "text-slate-600 dark:text-slate-400 hover:text-slate-900"
                )}
              >
                {th === 'ALL' ? 'Semua Tahun' : th}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* 📋 3. KORESPONDENSI TABLE */}
      <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center space-y-3">
            <div className="w-8 h-8 border-3 border-amber-600 border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-sm font-semibold text-slate-600 dark:text-slate-400">Memuat Arsip Korespondensi Masukan...</p>
          </div>
        ) : filteredList.length === 0 ? (
          <div className="p-12 text-center space-y-2">
            <Info size={32} className="mx-auto text-slate-400" />
            <h3 className="text-base font-bold text-slate-800 dark:text-white">Tidak ada surat masuk yang cocok</h3>
            <p className="text-xs text-slate-500">Coba ubah kata kunci atau periode tahun arsip.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-slate-900 text-white font-bold">
                  <th className="py-3.5 px-4 w-12 text-center border-r border-slate-800">No</th>
                  <th className="py-3.5 px-4 w-32 border-r border-slate-800">Tanggal</th>
                  <th className="py-3.5 px-4 w-80 border-r border-slate-800">Instansi Pengirim & Asal</th>
                  <th className="py-3.5 px-4 border-r border-slate-800">Perihal / Pokok Surat Usulan</th>
                  <th className="py-3.5 px-4 w-36 text-center">Tautan Dokumen</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {filteredList.map((item, idx) => {
                  const isKL = item.kategori === 'SARMAK_KL';
                  const isDaerah = item.kategori === 'SARMAK_DAERAH';

                  return (
                    <tr 
                      key={item.id || idx}
                      onClick={() => setSelectedLetter(item)}
                      className="hover:bg-amber-50/40 dark:hover:bg-amber-950/20 cursor-pointer transition-colors"
                    >
                      <td className="py-3.5 px-4 font-mono text-slate-400 text-center font-medium">
                        {idx + 1}
                      </td>

                      <td className="py-3.5 px-4 font-mono text-slate-600 dark:text-slate-400 whitespace-nowrap">
                        <div className="font-semibold text-slate-800 dark:text-slate-200">{item.tanggal_surat}</div>
                        <span className="text-[10px] text-slate-400 font-sans">Tahun {item.tahun_arsip || '2025'}</span>
                      </td>

                      <td className="py-3.5 px-4">
                        <div className="flex items-start gap-2">
                          <Building2 size={15} className={cn("shrink-0 mt-0.5", isKL ? "text-indigo-600" : isDaerah ? "text-emerald-600" : "text-purple-600")} />
                          <div>
                            <div className="font-bold text-slate-900 dark:text-white line-clamp-1 text-[13px]">{item.dari}</div>
                            <span className={cn(
                              "inline-block px-1.5 py-0.2 text-[9px] font-bold rounded mt-1 border",
                              isKL ? "bg-indigo-50 text-indigo-700 border-indigo-200" : isDaerah ? "bg-emerald-50 text-emerald-700 border-emerald-200" : "bg-purple-50 text-purple-700 border-purple-200"
                            )}>
                              {item.kategori_label || (isKL ? 'Kementerian / Lembaga' : 'Pemerintah Daerah')}
                            </span>
                            {isDaerah && item.total_files && item.total_files > 1 && (
                              <span className="inline-block px-1.5 py-0.2 text-[9px] font-bold rounded mt-1 ml-1 border bg-slate-50 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700">
                                {item.total_files} berkas
                              </span>
                            )}
                            {item.penandatangan && (
                              <div className="text-[10px] text-slate-500 mt-0.5 truncate">TTD: {item.penandatangan}</div>
                            )}
                          </div>
                        </div>
                      </td>

                      <td className="py-3.5 px-4 text-slate-800 dark:text-slate-200 leading-relaxed">
                        <div className="font-semibold text-slate-900 dark:text-white line-clamp-2 text-[12px]">{item.hal}</div>
                        {item.nomor_surat && (
                          <div className="text-[10px] text-slate-400 font-mono mt-0.5">
                            Nomor Surat: <strong className="text-slate-600 dark:text-slate-300">{item.nomor_surat}</strong>
                          </div>
                        )}
                      </td>

                      <td className="py-3.5 px-4 text-center" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center justify-center gap-1.5 flex-wrap">
                          {item.file_url && (
                            <a
                              href={item.file_url}
                              target="_blank"
                              rel="noreferrer"
                              className="px-2.5 py-1 bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 rounded-lg text-[10px] font-bold inline-flex items-center gap-1 transition"
                              title="Buka Berkas Google Drive Asli"
                            >
                              <ExternalLink size={12} /> Berkas Asli
                            </a>
                          )}

                          {item.dim_link && (
                            <Link
                              to={item.dim_link}
                              className="px-2.5 py-1 bg-indigo-50 text-indigo-700 border border-indigo-200 hover:bg-indigo-100 rounded-lg text-[10px] font-bold inline-flex items-center gap-1 transition"
                              title="Buka Matriks DIM Terkait"
                            >
                              <TableIcon size={12} /> DIM
                            </Link>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* 📄 4. DETAIL MODAL DRAWER UNTUK SURAT KORESPONDENSI */}
      {selectedLetter && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex justify-end transition-opacity animate-in fade-in">
          <div className="w-full max-w-xl bg-white dark:bg-slate-900 h-full shadow-2xl flex flex-col border-l border-slate-200 dark:border-slate-800 overflow-hidden animate-in slide-in-from-right duration-200">
            {/* Header */}
            <div className="p-6 bg-gradient-to-r from-amber-950 to-slate-900 text-white flex items-start justify-between gap-4">
              <div className="space-y-1">
                <span className="px-2.5 py-0.5 bg-amber-500/30 text-amber-300 text-xs font-mono font-bold rounded-md">
                  {selectedLetter.unique_id}
                </span>
                <h3 className="text-lg font-bold text-white mt-1">{selectedLetter.dari}</h3>
                <p className="text-xs text-amber-200/80">
                  {selectedLetter.kategori_label || 'Surat Masuk Resmi'} • Tanggal {selectedLetter.tanggal_surat}
                </p>
              </div>
              <button
                onClick={() => setSelectedLetter(null)}
                className="p-1.5 text-slate-300 hover:text-white hover:bg-white/10 rounded-xl transition"
              >
                <X size={20} />
              </button>
            </div>

            {/* Body */}
            <div className="p-6 overflow-y-auto space-y-5 flex-1 text-xs">
              <div className="p-3.5 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 space-y-1">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Nomor Surat Resmi</div>
                <div className="font-mono font-bold text-sm text-slate-900 dark:text-white">{selectedLetter.nomor_surat || '—'}</div>
                {selectedLetter.catatan && (
                  <div className="text-[10px] text-amber-600 dark:text-amber-400 font-semibold">Catatan: {selectedLetter.catatan}</div>
                )}
              </div>

              <div className="space-y-1">
                <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">Perihal / Pokok Surat</div>
                <div className="p-3.5 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 font-semibold text-slate-900 dark:text-white leading-relaxed">
                  {selectedLetter.hal}
                </div>
              </div>

              {selectedLetter.penandatangan && (
                <div className="space-y-1">
                  <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">Pejabat Penandatangan</div>
                  <div className="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 font-medium text-slate-800 dark:text-slate-200">
                    {selectedLetter.penandatangan}
                  </div>
                </div>
              )}

              <div className="space-y-1">
                <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">Status Disposisi & Pengolahan</div>
                <div className="p-3.5 bg-amber-50 dark:bg-amber-950/30 text-amber-900 dark:text-amber-200 border border-amber-200 dark:border-amber-900 rounded-xl leading-relaxed">
                  {selectedLetter.disposisi}
                </div>
              </div>

              {/* 🏢 Khusus Sarmak Pemda: Butir Usulan & Pasal Terdampak */}
              {selectedLetter.butir_usulan && selectedLetter.butir_usulan.length > 0 && (
                <div className="space-y-1">
                  <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">
                    Butir Usulan Saran Masukan ({selectedLetter.butir_usulan.length} Butir)
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {selectedLetter.butir_usulan.map((b, bi) => (
                      <span
                        key={bi}
                        className="px-2.5 py-1 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-200 border border-emerald-200 dark:border-emerald-800 rounded-lg text-[11px] font-semibold"
                      >
                        {b}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {selectedLetter.pasal_terdampak && selectedLetter.pasal_terdampak.length > 0 && (
                <div className="space-y-1">
                  <div className="text-[11px] font-bold text-slate-700 dark:text-slate-300">
                    Pasal Terdampak ({selectedLetter.pasal_terdampak.length} Pasal)
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {selectedLetter.pasal_terdampak.map((p, pi) => (
                      <span
                        key={pi}
                        className="px-2.5 py-1 bg-indigo-50 dark:bg-indigo-950/40 text-indigo-800 dark:text-indigo-200 border border-indigo-200 dark:border-indigo-800 rounded-lg text-[11px] font-mono font-semibold"
                      >
                        {p}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* 📄 Berkas otentik record Sarmak Pemda (termasuk record terkonsolidasi 16 Pemda) */}
              {selectedLetter.file_url && (selectedLetter.kategori === 'SARMAK_DAERAH' || !selectedLetter.all_files) && (
                <div className="space-y-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                  <div className="font-bold text-slate-700 dark:text-slate-300 text-[11px] flex items-center gap-1.5">
                    <FolderOpen size={14} className="text-emerald-500" /> Berkas Otentik Google Drive
                    {selectedLetter.total_files ? ` (${selectedLetter.total_files} berkas)` : ''}
                  </div>
                  <div className="p-2.5 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 flex items-center justify-between gap-3">
                    <div className="text-[11px] text-slate-500 dark:text-slate-400 min-w-0 space-y-0.5">
                      {selectedLetter.total_files ? (
                        <div className="font-bold text-slate-700 dark:text-slate-300">Jumlah Berkas: {selectedLetter.total_files}</div>
                      ) : null}
                      {selectedLetter.size && (
                        <div className="font-bold text-slate-700 dark:text-slate-300">Ukuran (Berkas Utama): {selectedLetter.size}</div>
                      )}
                      {selectedLetter.file_sha256 && (
                        <div className="font-mono truncate" title={selectedLetter.file_sha256}>
                          SHA-256: {selectedLetter.file_sha256.slice(0, 16)}…
                        </div>
                      )}
                    </div>
                    {selectedLetter.file_download_url && (
                      <a
                        href={selectedLetter.file_download_url}
                        target="_blank"
                        rel="noreferrer"
                        className="px-2.5 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-[10px] font-bold inline-flex items-center gap-1 transition shrink-0"
                      >
                        <Download size={11} /> Unduh
                      </a>
                    )}
                  </div>
                </div>
              )}

              {/* Daftar Berkas Otentik */}
              {selectedLetter.all_files && selectedLetter.all_files.length > 0 && (
                <div className="space-y-2 pt-2 border-t border-slate-200 dark:border-slate-800">
                  <div className="font-bold text-slate-700 dark:text-slate-300 text-[11px] flex items-center gap-1.5">
                    <FolderOpen size={14} className="text-amber-500" /> Berkas Dokumen Terarsip di Google Drive ({selectedLetter.all_files.length} File)
                  </div>
                  <div className="space-y-1.5">
                    {selectedLetter.all_files.map((f, fi) => (
                      <div
                        key={fi}
                        className="p-2.5 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 flex items-center justify-between gap-2 group transition"
                      >
                        <div className="min-w-0">
                          <div className="font-semibold text-slate-800 dark:text-slate-200 truncate pr-2">
                            📄 {f.filename} ({f.tipe || 'PDF'})
                          </div>
                          {f.size && (
                            <div className="text-[10px] text-slate-400">{f.size}</div>
                          )}
                        </div>
                        <div className="flex items-center gap-1.5 shrink-0">
                          {f.gdrive_url && (
                            <a
                              href={f.gdrive_url}
                              target="_blank"
                              rel="noreferrer"
                              className="p-1.5 text-slate-400 hover:text-indigo-600 transition"
                              title="Buka di Google Drive"
                            >
                              <ExternalLink size={13} />
                            </a>
                          )}
                          {f.gdrive_download_url && (
                            <a
                              href={f.gdrive_download_url}
                              target="_blank"
                              rel="noreferrer"
                              className="p-1.5 text-emerald-600 hover:text-emerald-700 transition"
                              title="Unduh berkas"
                            >
                              <Download size={13} />
                            </a>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* Footer */}
            <div className="p-4 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/90 flex items-center justify-between">
              <button
                onClick={() => setSelectedLetter(null)}
                className="px-4 py-2 border border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-300 rounded-xl hover:bg-slate-100 font-medium transition"
              >
                Tutup
              </button>
              <div className="flex items-center gap-2">
                {selectedLetter.dim_link && (
                  <Link
                    to={selectedLetter.dim_link}
                    className="px-3.5 py-2 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold rounded-xl flex items-center gap-1.5 transition"
                  >
                    <TableIcon size={14} /> Lihat di Matriks DIM
                  </Link>
                )}
                {selectedLetter.file_download_url && (
                  <a
                    href={selectedLetter.file_download_url}
                    target="_blank"
                    rel="noreferrer"
                    className="px-3.5 py-2 bg-slate-700 hover:bg-slate-800 text-white font-semibold rounded-xl flex items-center gap-1.5 transition text-xs"
                  >
                    <Download size={14} /> Unduh Berkas
                  </a>
                )}
                {selectedLetter.file_url && (
                  <a
                    href={selectedLetter.file_url}
                    target="_blank"
                    rel="noreferrer"
                    className="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl flex items-center gap-1.5 transition"
                  >
                    <ExternalLink size={14} /> Buka GDrive
                  </a>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
