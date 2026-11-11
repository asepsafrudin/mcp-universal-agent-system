import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Building2, Network, FolderTree, Table, Search, Filter, ChevronDown, 
  ChevronRight, ArrowRight, ExternalLink, CheckCircle2, AlertCircle, 
  BookOpen, Layers, Sparkles, Tag, GitFork, ArrowUpRight, Users, Briefcase
} from 'lucide-react';
import { cn } from '../../lib/utils';
import { 
  SOTK_BANGDA_MASTER, 
  DirektoratMasterItem, 
  SubditMasterItem, 
  InventarisBangdaItem,
  LaporanSesditjenData 
} from './types';

export default function BangdaSotkPage() {
  const [bangdaList, setBangdaList] = useState<InventarisBangdaItem[]>([]);
  const [laporanSes, setLaporanSes] = useState<LaporanSesditjenData | null>(null);
  const [loading, setLoading] = useState(false);

  // View Mode: 'erd-hierarchy' | 'matrix-table' | 'cards' | 'laporan-ses'
  const [viewMode, setViewMode] = useState<'erd-hierarchy' | 'matrix-table' | 'cards' | 'laporan-ses'>('erd-hierarchy');
  const [filterDir, setFilterDir] = useState<string>('ALL');
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [selectedSubditErd, setSelectedSubditErd] = useState<SubditMasterItem | null>(null);
  const [selectedBangdaDetailModal, setSelectedBangdaDetailModal] = useState<InventarisBangdaItem | null>(null);

  const fetchBangdaData = async () => {
    try {
      setLoading(true);
      const [resInv, resSes] = await Promise.all([
        axios.get('/api/uu23/inventaris-bangda'),
        axios.get('/api/uu23/laporan-sesditjen').catch(() => ({ data: { data: null } }))
      ]);

      if (resInv.data && resInv.data.data) {
        setBangdaList(resInv.data.data);
      }
      if (resSes.data && resSes.data.data) {
        setLaporanSes(resSes.data.data);
      }
    } catch (err) {
      console.error("Gagal memuat inventaris masalah SOTK Bangda:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBangdaData();
  }, []);

  const filteredDirektorat = SOTK_BANGDA_MASTER.filter(dir => {
    if (filterDir !== 'ALL' && dir.id !== filterDir) return false;
    return true;
  });

  const filteredBangdaCards = bangdaList.filter(item => {
    if (searchTerm) {
      const q = searchTerm.toLowerCase();
      return (
        item.bidang_urusan.toLowerCase().includes(q) ||
        item.sub_urusan.toLowerCase().includes(q) ||
        item.permasalahan_pusat.toLowerCase().includes(q) ||
        item.permasalahan_daerah.toLowerCase().includes(q)
      );
    }
    return true;
  });

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* CONTROLS HEADER */}
      <div className="bg-white p-5 sm:p-6 rounded-3xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col md:flex-row gap-4 justify-between items-start md:items-center">
          <div>
            <h2 className="text-lg font-black text-slate-900 flex items-center gap-2">
              <Building2 className="text-blue-600" size={22} />
              SOTK Ditjen Bangda & Pemetaan Relasi 32 Urusan UU 23/2014
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Struktur pembinaan urusan konkuren oleh Dit. SUPD I–IV, PEIPD, dan Sekretariat terhadap Lampiran UU 23.
            </p>
          </div>

          {/* VIEW MODE SELECTOR */}
          <div className="inline-flex p-1 bg-slate-100 rounded-2xl border border-slate-200">
            <button
              onClick={() => setViewMode('erd-hierarchy')}
              className={cn(
                "px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5",
                viewMode === 'erd-hierarchy'
                  ? "bg-blue-600 text-white shadow-xs"
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              <Network size={14} />
              <span>Pohon Relasi & ERD</span>
            </button>
            <button
              onClick={() => setViewMode('matrix-table')}
              className={cn(
                "px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5",
                viewMode === 'matrix-table'
                  ? "bg-blue-600 text-white shadow-xs"
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              <Table size={14} />
              <span>Tabel Matriks SOTK</span>
            </button>
            <button
              onClick={() => setViewMode('cards')}
              className={cn(
                "px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5",
                viewMode === 'cards'
                  ? "bg-blue-600 text-white shadow-xs"
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              <Layers size={14} />
              <span>Inventaris Isu ({bangdaList.length})</span>
            </button>
            {laporanSes && (
              <button
                onClick={() => setViewMode('laporan-ses')}
                className={cn(
                  "px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5",
                  viewMode === 'laporan-ses'
                    ? "bg-blue-600 text-white shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                )}
              >
                <BookOpen size={14} />
                <span>Laporan Sesditjen</span>
              </button>
            )}
          </div>
        </div>

        {/* SUB FILTER DIRECTORY */}
        <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-slate-100">
          <span className="text-xs font-bold text-slate-600">Pilih Direktorat:</span>
          <button
            onClick={() => setFilterDir('ALL')}
            className={cn(
              "px-3 py-1 rounded-xl text-xs font-bold transition-all",
              filterDir === 'ALL' ? "bg-slate-900 text-white shadow-xs" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
            )}
          >
            Semua Unit ({SOTK_BANGDA_MASTER.length})
          </button>
          {SOTK_BANGDA_MASTER.map(dir => (
            <button
              key={dir.id}
              onClick={() => setFilterDir(dir.id)}
              className={cn(
                "px-3 py-1 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5",
                filterDir === dir.id ? "bg-blue-600 text-white shadow-xs" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              )}
            >
              <span>{dir.singkatan}</span>
              <span className="px-1.5 py-0.2 bg-white/20 rounded-full text-[10px]">{dir.subdit_list.length}</span>
            </button>
          ))}
        </div>
      </div>

      {/* VIEW 1: ERD & HIERARCHY TREE */}
      {viewMode === 'erd-hierarchy' && (
        <div className="space-y-6">
          {/* ERD CONCEPT BANNER */}
          <div className="p-5 bg-gradient-to-r from-blue-950 via-slate-900 to-indigo-950 text-white rounded-3xl border border-blue-500/20 shadow-md">
            <div className="flex items-start justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <span className="px-2 py-0.5 bg-blue-500/30 text-blue-300 font-extrabold text-[10px] rounded-md uppercase tracking-wider">
                    ERD Relasional SOTK ↔ 32 Urusan Lampiran
                  </span>
                </div>
                <h3 className="text-base font-bold text-white">Hubungan Entitas Pembinaan Urusan Konkuren</h3>
                <p className="text-xs text-slate-300 leading-relaxed max-w-4xl">
                  Setiap <strong>Direktorat Teknis (SUPD I–IV)</strong> membawahi Subdirektorat spesifik yang bertindak sebagai pengampu/PIC atas <strong>Bidang Urusan Konkuren Lampiran UU 23/2014</strong>, merumuskan regulasi NSPK, dan menyelesaikan inventaris masalah pembagian wewenang antara Pusat, Provinsi, dan Kab/Kota.
                </p>
              </div>
            </div>
          </div>

          {/* HIERARCHY CARDS */}
          <div className="grid grid-cols-1 gap-6">
            {filteredDirektorat.map((dir) => (
              <div key={dir.id} className="bg-white rounded-3xl border border-slate-200 shadow-sm overflow-hidden">
                {/* DIREKTORAT HEADER */}
                <div className={cn("p-5 text-white bg-gradient-to-r", dir.badge.gradient, "flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3")}>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="px-2.5 py-0.5 bg-white/20 text-white font-black text-xs rounded-md">
                        {dir.eselon}
                      </span>
                      <h3 className="font-extrabold text-base text-white">{dir.nama}</h3>
                    </div>
                    <p className="text-xs text-white/80 mt-1 max-w-3xl">{dir.deskripsi}</p>
                  </div>
                  <span className="px-3 py-1 bg-white/20 rounded-full text-xs font-bold shrink-0">
                    {dir.subdit_list.length} Subdirektorat / Bagian
                  </span>
                </div>

                {/* SUBDIT LIST & MAPPED 32 URUSAN */}
                <div className="p-6 space-y-4 bg-slate-50/50">
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {dir.subdit_list.map((subdit) => (
                      <div 
                        key={subdit.id}
                        className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs hover:border-blue-300 transition-all space-y-3"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <h4 className="font-black text-slate-900 text-sm flex items-center gap-1.5">
                              <Building2 size={15} className="text-blue-600 shrink-0" />
                              {subdit.nama}
                            </h4>
                            <p className="text-[11px] text-slate-500 mt-1 leading-relaxed">
                              {subdit.tupoksi_singkat}
                            </p>
                          </div>
                        </div>

                        {/* MAPPED BIDANG URUSAN LAMPIRAN */}
                        <div className="pt-2 border-t border-slate-100 space-y-2">
                          <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider flex items-center gap-1">
                            <GitFork size={12} className="text-blue-500" />
                            Objek Urusan Lampiran UU 23/2014:
                          </span>

                          <div className="space-y-1.5">
                            {subdit.bidang_urusan.map((bu, i) => (
                              <div 
                                key={i}
                                className="p-2.5 bg-slate-50 rounded-xl border border-slate-200/80 flex items-start justify-between gap-2"
                              >
                                <div>
                                  <div className="flex items-center gap-1.5 flex-wrap">
                                    <span className="px-1.5 py-0.5 bg-blue-600 text-white font-extrabold text-[10px] rounded">
                                      {bu.kode_lampiran.startsWith('PENUNJANG') || bu.kode_lampiran.startsWith('PUU') ? 'Fungsi' : `Bidang ${bu.kode_lampiran}`}
                                    </span>
                                    <span className="font-bold text-xs text-slate-900">{bu.nama_bidang}</span>
                                  </div>
                                  {bu.isu_fokus?.length > 0 && (
                                    <div className="flex flex-wrap gap-1 mt-1.5">
                                      {bu.isu_fokus.map((isu, j) => (
                                        <span key={j} className="text-[10px] px-2 py-0.5 bg-white border border-slate-200 text-slate-600 rounded-md">
                                          • {isu}
                                        </span>
                                      ))}
                                    </div>
                                  )}
                                </div>
                                <span className={cn(
                                  "px-2 py-0.5 rounded text-[9px] font-extrabold whitespace-nowrap shrink-0",
                                  bu.kategori === 'WAJIB_PELAYANAN_DASAR' ? "bg-rose-100 text-rose-800" :
                                  bu.kategori === 'PILIHAN' ? "bg-emerald-100 text-emerald-800" :
                                  bu.kategori === 'PENUNJANG' ? "bg-slate-200 text-slate-800" :
                                  "bg-blue-100 text-blue-800"
                                )}>
                                  {bu.kategori_label}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* VIEW 2: FULL MATRIX TABLE */}
      {viewMode === 'matrix-table' && (
        <div className="bg-white rounded-3xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="p-5 border-b border-slate-200 flex items-center justify-between">
            <h3 className="font-bold text-slate-900 text-sm">Matriks Relasi SOTK Ditjen Bangda vs 32 Urusan Lampiran UU 23/2014</h3>
            <span className="text-xs text-slate-500 font-medium">Lengkap 5 Direktorat + Sekretariat</span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-slate-900 text-white font-bold">
                  <th className="p-3.5 border-r border-slate-800">Direktorat</th>
                  <th className="p-3.5 border-r border-slate-800">Subdirektorat / Bagian</th>
                  <th className="p-3.5 border-r border-slate-800">Kode Lampiran</th>
                  <th className="p-3.5 border-r border-slate-800">Bidang Urusan UU 23</th>
                  <th className="p-3.5 border-r border-slate-800">Klasifikasi Urusan</th>
                  <th className="p-3.5">Fokus Isu / Ruang Lingkup</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {filteredDirektorat.flatMap(dir => 
                  dir.subdit_list.flatMap(subdit => 
                    subdit.bidang_urusan.map((bu, idx) => (
                      <tr key={`${dir.id}-${subdit.id}-${idx}`} className="hover:bg-blue-50/40 transition-colors">
                        <td className="p-3 font-bold text-slate-900 bg-slate-50/50">{dir.singkatan}</td>
                        <td className="p-3 font-semibold text-slate-800">{subdit.nama}</td>
                        <td className="p-3 font-mono font-bold text-blue-700">{bu.kode_lampiran}</td>
                        <td className="p-3 font-bold text-slate-900">{bu.nama_bidang}</td>
                        <td className="p-3">
                          <span className={cn(
                            "px-2 py-0.5 rounded text-[10px] font-extrabold",
                            bu.kategori === 'WAJIB_PELAYANAN_DASAR' ? "bg-rose-100 text-rose-800" :
                            bu.kategori === 'PILIHAN' ? "bg-emerald-100 text-emerald-800" :
                            bu.kategori === 'PENUNJANG' ? "bg-slate-100 text-slate-700" :
                            "bg-blue-100 text-blue-800"
                          )}>
                            {bu.kategori_label}
                          </span>
                        </td>
                        <td className="p-3 text-slate-600">
                          {bu.isu_fokus?.join(', ') || subdit.tupoksi_singkat}
                        </td>
                      </tr>
                    ))
                  )
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* VIEW 3: INVENTARIS ISU CARDS */}
      {viewMode === 'cards' && (
        <div className="space-y-4">
          <div className="relative">
            <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Cari inventaris masalah subdit, isu pusat, atau kendala daerah..."
              value={searchTerm}
              onChange={e => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 bg-white border border-slate-200 rounded-2xl text-xs focus:ring-2 focus:ring-blue-500 shadow-sm"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {filteredBangdaCards.map(item => (
              <div key={item.id} className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="px-2.5 py-0.5 bg-blue-100 text-blue-900 font-bold text-xs rounded-md">
                    {item.bidang_urusan}
                  </span>
                  <span className="text-[11px] text-slate-400 font-mono">#{item.id}</span>
                </div>
                <h4 className="font-extrabold text-slate-900 text-sm">{item.sub_urusan}</h4>
                
                <div className="space-y-2 text-xs">
                  <div className="bg-amber-50/60 p-3 rounded-xl border border-amber-200/70">
                    <span className="font-bold text-amber-900 block mb-0.5">⚠️ Masalah Pusat:</span>
                    <p className="text-slate-700 leading-relaxed">{item.permasalahan_pusat}</p>
                  </div>
                  <div className="bg-emerald-50/60 p-3 rounded-xl border border-emerald-200/70">
                    <span className="font-bold text-emerald-900 block mb-0.5">💡 Rekomendasi Solusi:</span>
                    <p className="text-slate-700 leading-relaxed">{item.solusi_pusat || item.solusi_daerah}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* VIEW 4: LAPORAN SESDITJEN */}
      {viewMode === 'laporan-ses' && laporanSes && (
        <div className="bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm space-y-6">
          <div className="border-b border-slate-200 pb-5 space-y-2">
            <h3 className="text-xl font-black text-slate-900">{laporanSes.judul}</h3>
            <div className="flex flex-wrap gap-4 text-xs text-slate-600 font-medium">
              <span><strong>Kepada:</strong> {laporanSes.kepada}</span>
              <span><strong>Penyusun:</strong> {laporanSes.penyusun}</span>
              <span><strong>Tanggal:</strong> {laporanSes.tanggal}</span>
            </div>
          </div>

          <div className="space-y-6 text-xs text-slate-700 leading-relaxed">
            {laporanSes.bab_list.map((bab, idx) => (
              <div key={idx} className="space-y-2">
                <h4 className="font-black text-slate-900 text-sm">{bab.judul}</h4>
                {bab.paragraf.map((p, i) => (
                  <p key={i} className="text-slate-700 leading-relaxed">{p.text}</p>
                ))}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
