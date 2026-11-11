import React, { useState, useEffect } from 'react';
import { Download, Plus, Search, Filter, Archive, Calendar, User, FileText, Building2 } from 'lucide-react';
import { api } from '../lib/api';
import { format } from 'date-fns';
import { id } from 'date-fns/locale/id';
import type { ArsipItem } from '../types/arsip';

const getKategoriColor = (kategori: string) => {
  if (kategori === 'Surat Keputusan') return 'bg-rose-500/20 text-rose-400 border-rose-500/30';
  if (kategori === 'Regulasi') return 'bg-amber-500/20 text-amber-400 border-amber-500/30';
  if (kategori === 'Surat Edaran') return 'bg-sky-500/20 text-sky-400 border-sky-500/30';
  return 'bg-slate-700/50 text-slate-300 border-slate-600/50';
};

const BIDANG_ORDER = [
  'Pekerjaan Umum',
  'Perumahan dan Kawasan Permukiman',
  'Kelautan dan Perikanan',
  'Perhubungan',
  'Komunikasi dan Informatika',
  'Statistik dan Persandian',
  'Tata Usaha',
  'Lainnya'
];

const BIDANG_THEME: Record<string, { dot: string; border: string; badge: string }> = {
  'Pekerjaan Umum': { dot: 'bg-orange-500 shadow-orange-500/50', border: 'border-orange-950/40', badge: 'text-orange-400 bg-orange-500/10 border-orange-500/20' },
  'Perumahan dan Kawasan Permukiman': { dot: 'bg-sky-500 shadow-sky-500/50', border: 'border-sky-950/40', badge: 'text-sky-400 bg-sky-500/10 border-sky-500/20' },
  'Kelautan dan Perikanan': { dot: 'bg-cyan-500 shadow-cyan-500/50', border: 'border-cyan-950/40', badge: 'text-cyan-400 bg-cyan-500/10 border-cyan-500/20' },
  'Perhubungan': { dot: 'bg-violet-500 shadow-violet-500/50', border: 'border-violet-950/40', badge: 'text-violet-400 bg-violet-500/10 border-violet-500/20' },
  'Komunikasi dan Informatika': { dot: 'bg-pink-500 shadow-pink-500/50', border: 'border-pink-950/40', badge: 'text-pink-400 bg-pink-500/10 border-pink-500/20' },
  'Statistik dan Persandian': { dot: 'bg-teal-500 shadow-teal-500/50', border: 'border-teal-950/40', badge: 'text-teal-400 bg-teal-500/10 border-teal-500/20' },
  'Tata Usaha': { dot: 'bg-yellow-500 shadow-yellow-500/50', border: 'border-yellow-950/40', badge: 'text-yellow-400 bg-yellow-500/10 border-yellow-500/20' },
  'Lainnya': { dot: 'bg-slate-400 shadow-slate-400/50', border: 'border-slate-800/40', badge: 'text-slate-400 bg-slate-700/30 border-slate-600/30' },
};

const DEFAULT_THEME = { dot: 'bg-blue-600 shadow-blue-600/50', border: 'border-slate-800/60', badge: 'text-blue-400 bg-blue-900/30 border-blue-800/40' };

export default function Arsip() {
  const [arsips, setArsips] = useState<ArsipItem[]>([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterKategori, setFilterKategori] = useState('Semua');
  const [filterBidang, setFilterBidang] = useState('Semua');
  const [isModalOpen, setIsModalOpen] = useState(false);

  useEffect(() => {
    fetchArsips();
  }, []);

  const fetchArsips = async () => {
    try {
      const res = await api.get('/arsip/puu');
      setArsips(res.data.data || []);
    } catch (error) {
      console.error("Gagal mengambil data arsip", error);
    }
  };

  const filteredArsips = arsips.filter(a => {
    const matchSearch = a.judul.toLowerCase().includes(searchTerm.toLowerCase()) || 
                        a.no_dokumen.toLowerCase().includes(searchTerm.toLowerCase());
    const matchKategori = filterKategori === 'Semua' || a.kategori === filterKategori;
    const matchBidang = filterBidang === 'Semua' || (a.bidang || 'Lainnya') === filterBidang;
    return matchSearch && matchKategori && matchBidang;
  });

  const groupedArsips = filteredArsips.reduce<Record<string, ArsipItem[]>>((acc, a) => {
    const b = a.bidang || 'Lainnya';
    if (!acc[b]) acc[b] = [];
    acc[b].push(a);
    return acc;
  }, {});

  const sortedGroups = [
    ...BIDANG_ORDER.filter(b => b !== 'Lainnya'),
    ...Object.keys(groupedArsips).filter(b => !BIDANG_ORDER.includes(b)),
    'Lainnya'
  ].filter(bidang => groupedArsips[bidang] && groupedArsips[bidang].length > 0);

  const uniqueBidangs = ['Semua', ...Array.from(new Set(arsips.map(a => a.bidang || 'Lainnya')))];

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      
      {/* Header & Actions */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2">
            <Archive className="text-indigo-500" /> Arsip Digital
          </h1>
          <p className="text-slate-400 mt-1">Gudang penyimpanan dokumen resmi (SK, Regulasi, Surat Edaran). Mohon perhatikan penulisan Kode Klasifikasi agar sesuai tata naskah dinas.</p>
        </div>
        
        <div className="flex flex-col sm:flex-row items-center gap-3">
          <div className="relative w-full sm:w-64">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={18} />
            <input 
              type="text" 
              placeholder="Cari judul / no dokumen..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full bg-white border border-slate-200 rounded-xl pl-10 pr-4 py-2 text-sm text-slate-800 focus:outline-none focus:border-blue-500 shadow-sm"
            />
          </div>
          
          <div className="relative w-full sm:w-auto flex items-center">
            <Filter className="absolute left-3 text-slate-400" size={16} />
            <select
              value={filterKategori}
              onChange={(e) => setFilterKategori(e.target.value)}
              className="w-full sm:w-auto bg-white border border-slate-200 rounded-xl pl-9 pr-8 py-2 text-sm text-slate-800 focus:outline-none focus:border-blue-500 appearance-none shadow-sm"
            >
              <option value="Semua">Semua Kategori</option>
              <option value="Surat Keputusan">Surat Keputusan</option>
              <option value="Regulasi">Regulasi</option>
              <option value="Surat Edaran">Surat Edaran</option>
              <option value="Lainnya">Lainnya</option>
            </select>
          </div>

          <div className="relative w-full sm:w-auto flex items-center">
            <Building2 className="absolute left-3 text-slate-400" size={16} />
            <select
              value={filterBidang}
              onChange={(e) => setFilterBidang(e.target.value)}
              className="w-full sm:w-auto bg-white border border-slate-200 rounded-xl pl-9 pr-8 py-2 text-sm text-slate-800 focus:outline-none focus:border-blue-500 appearance-none shadow-sm"
            >
              {uniqueBidangs.map(b => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Table Groups */}
      {filteredArsips.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-2xl p-12 text-center shadow-sm">
          <div className="flex flex-col items-center justify-center">
            <Archive size={48} className="text-slate-400 mb-3" />
            <p className="text-slate-500">Belum ada arsip digital.</p>
          </div>
        </div>
      ) : (
        <div className="space-y-10">
          {sortedGroups.map(groupName => {
            const items = groupedArsips[groupName];
            const theme = BIDANG_THEME[groupName] ?? DEFAULT_THEME;
            return (
              <div key={groupName} className="space-y-4">
                {/* Group header */}
                <div className={`flex items-center gap-3 border-b border-slate-200 pb-2`}>
                  <span className={`w-2.5 h-2.5 rounded-full shadow-lg ${theme.dot}`}></span>
                  <h2 className="text-lg font-bold text-slate-800 tracking-tight">{groupName}</h2>
                  <span className={`text-xs font-semibold border px-2.5 py-0.5 rounded-full text-slate-600 bg-slate-100 border-slate-200`}>
                    {items.length} Arsip
                  </span>
                </div>

                {/* Table */}
                <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden shadow-sm">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr className="bg-slate-50 border-b border-slate-200">
                          <th className="px-5 py-4 text-xs font-semibold text-slate-600 uppercase tracking-wider">Judul & No. Dokumen</th>
                          <th className="px-5 py-4 text-xs font-semibold text-slate-600 uppercase tracking-wider">Kegiatan</th>
                          <th className="px-5 py-4 text-xs font-semibold text-slate-600 uppercase tracking-wider">Kategori</th>
                          <th className="px-5 py-4 text-xs font-semibold text-slate-600 uppercase tracking-wider">Diunggah</th>
                          <th className="px-5 py-4 text-xs font-semibold text-slate-600 uppercase tracking-wider">Status</th>
                          <th className="px-5 py-4 text-xs font-semibold text-slate-600 uppercase tracking-wider text-right">Aksi</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {items.map((arsip) => (
                          <tr key={arsip.id} className="hover:bg-slate-50 even:bg-slate-50/50 transition-colors group">
                            <td className="px-5 py-4">
                              <div className="font-medium text-slate-900 mb-1 flex items-start gap-2">
                                <FileText size={16} className="text-slate-400 mt-0.5 shrink-0" />
                                <span className="line-clamp-2 leading-tight">{arsip.judul}</span>
                              </div>
                              <div className="text-sm text-slate-500 mt-1 pl-6">
                                No: <span className="font-mono text-slate-600">{arsip.no_dokumen || '-'}</span> 
                                {arsip.kode_klasifikasi && ` • Klasifikasi: ${arsip.kode_klasifikasi}`}
                              </div>
                            </td>
                            <td className="px-5 py-4">
                              {arsip.nama_kegiatan ? (
                                <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium border bg-blue-50 text-blue-700 border-blue-200">
                                  {arsip.nama_kegiatan}
                                </span>
                              ) : (
                                <span className="inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium border bg-slate-50 text-slate-600 border-slate-200">
                                  Tanpa Kegiatan
                                </span>
                              )}
                            </td>
                            <td className="px-5 py-4">
                              <span className={`inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium border ${getKategoriColor(arsip.kategori)}`}>
                                {arsip.kategori}
                              </span>
                            </td>
                            <td className="px-5 py-4 text-sm text-slate-600">
                              <div className="flex flex-col gap-1">
                                <div className="flex items-center gap-1.5">
                                  <Calendar size={13} className="text-slate-400" />
                                  {format(new Date(arsip.diunggah_pada), 'dd MMM yyyy', { locale: id })}
                                </div>
                                <div className="flex items-center gap-1.5 text-slate-500 text-xs">
                                  <User size={12} className="text-slate-400" /> {arsip.uploader}
                                </div>
                              </div>
                            </td>
                            <td className="px-5 py-4">
                              <span className={`text-xs font-medium px-2 py-1 rounded ${
                                arsip.status === 'Aktif' ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'
                              }`}>
                                {arsip.status}
                              </span>
                            </td>
                            <td className="px-5 py-4 text-right">
                              <a 
                                href={`${arsip.file_path}`} 
                                target="_blank" 
                                rel="noreferrer"
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white hover:bg-slate-50 text-slate-700 hover:text-slate-900 rounded-lg text-sm font-medium transition-colors border border-slate-200 shadow-sm"
                                title="Unduh Dokumen"
                              >
                                <Download size={16} /> Unduh
                              </a>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

    </div>
  );
}
