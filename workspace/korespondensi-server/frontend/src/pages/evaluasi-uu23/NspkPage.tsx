import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Layers, Search, Filter, Download, ExternalLink, FileText, 
  CheckCircle2, Sparkles, BookOpen, ArrowUpRight, Info
} from 'lucide-react';
import { cn } from '../../lib/utils';
import { NspkItem } from './types';

export default function NspkPage() {
  const [nspkList, setNspkList] = useState<NspkItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedJenis, setSelectedJenis] = useState('ALL');
  const [selectedBidang, setSelectedBidang] = useState('ALL');

  const fetchNspkData = async () => {
    try {
      setLoading(true);
      const res = await axios.get('/api/uu23/nspk-inventory');
      if (res.data && res.data.data) {
        setNspkList(res.data.data);
      }
    } catch (err) {
      console.error("Gagal memuat inventaris NSPK:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNspkData();
  }, []);

  const jenisList = Array.from(new Set(nspkList.map(n => n.jenis))).filter(Boolean);
  const bidangList = Array.from(new Set(nspkList.map(n => n.bidang))).filter(Boolean);

  const filteredNspk = nspkList.filter(item => {
    const matchJenis = selectedJenis === 'ALL' || item.jenis === selectedJenis;
    const matchBidang = selectedBidang === 'ALL' || item.bidang === selectedBidang;
    const q = searchQuery.toLowerCase();
    const matchSearch = !q ||
      item.judul_regulasi.toLowerCase().includes(q) ||
      item.bidang.toLowerCase().includes(q) ||
      item.jenis.toLowerCase().includes(q);

    return matchJenis && matchBidang && matchSearch;
  });

  const handleDownloadNspk = (item: NspkItem) => {
    if (item.file_url) {
      window.open(item.file_url, '_blank');
    } else {
      // Direct search in JDIH Kemendagri / Peraturan BPK
      const query = encodeURIComponent(item.judul_regulasi);
      window.open(`https://peraturan.bpk.go.id/Search?keywords=${query}`, '_blank');
    }
  };

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* HEADER BANNER */}
      <div className="bg-gradient-to-r from-slate-900 to-slate-950 text-white p-6 sm:p-7 rounded-3xl border border-slate-600/20 shadow-lg flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="px-2.5 py-0.5 bg-purple-500/30 text-purple-300 font-extrabold text-[10px] rounded-md uppercase tracking-wider">
              Database Regulasi NSPK Sektoral
            </span>
            <span className="px-2.5 py-0.5 bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-[10px] font-bold rounded-md">
              Kompilasi 849 Aturan
            </span>
          </div>
          <h2 className="text-xl sm:text-2xl font-black tracking-tight text-white flex items-center gap-2">
            <Layers className="text-purple-400 shrink-0" size={24} />
            Inventaris Norma, Standar, Prosedur & Kriteria (NSPK)
          </h2>
          <p className="text-xs text-slate-300">
            Kompilasi regulasi turunan UU 23/2014 per bidang urusan pemerintahan (UU, PP, Perpres, Permen) dengan fitur indeks siap unduh dokumen.
          </p>
        </div>
      </div>

      {/* SEARCH & FILTERS */}
      <div className="bg-white p-5 sm:p-6 rounded-3xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col lg:flex-row gap-3 items-stretch lg:items-center justify-between">
          <div className="flex flex-1 flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Cari nomor/judul regulasi, nomor PP/Permen, atau nama urusan..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-purple-500 focus:bg-white transition-all"
              />
            </div>

            <div className="w-full sm:w-60">
              <select
                value={selectedJenis}
                onChange={(e) => setSelectedJenis(e.target.value)}
                className="w-full px-3 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm font-semibold text-slate-700"
              >
                <option value="ALL">Semua Jenis Aturan ({jenisList.length})</option>
                {jenisList.map(j => <option key={j} value={j}>{j}</option>)}
              </select>
            </div>

            <div className="w-full sm:w-72">
              <select
                value={selectedBidang}
                onChange={(e) => setSelectedBidang(e.target.value)}
                className="w-full px-3 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm font-semibold text-slate-700"
              >
                <option value="ALL">Semua Bidang Urusan ({bidangList.length})</option>
                {bidangList.map(b => <option key={b} value={b}>{b}</option>)}
              </select>
            </div>
          </div>

          <div className="text-xs text-slate-500 whitespace-nowrap font-medium self-end lg:self-center">
            Menampilkan <strong className="text-slate-900 font-bold">{filteredNspk.length}</strong> Regulasi
          </div>
        </div>
      </div>

      {/* NSPK TABLE WITH READY-TO-DOWNLOAD ACTION */}
      <div className="bg-white rounded-3xl border border-slate-200 shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center space-y-3">
            <div className="w-8 h-8 border-3 border-purple-600 border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-sm font-semibold text-slate-600">Memuat Inventaris 849 NSPK...</p>
          </div>
        ) : filteredNspk.length === 0 ? (
          <div className="p-12 text-center space-y-2">
            <Info size={32} className="mx-auto text-slate-400" />
            <h3 className="text-base font-bold text-slate-800">Tidak ada regulasi NSPK yang cocok</h3>
            <p className="text-xs text-slate-500">Coba ubah kata kunci atau jenis regulasi.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-slate-900 text-white font-bold">
                  <th className="p-3.5 border-r border-slate-800 w-16">No</th>
                  <th className="p-3.5 border-r border-slate-800 w-32">Jenis</th>
                  <th className="p-3.5 border-r border-slate-800 w-56">Bidang Urusan</th>
                  <th className="p-3.5 border-r border-slate-800">Judul & Nomenklatur Regulasi</th>
                  <th className="p-3.5 text-center w-36">Aksi Berkas</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {filteredNspk.map((item, idx) => (
                  <tr key={idx} className="hover:bg-purple-50/40 transition-colors">
                    <td className="p-3.5 font-mono text-slate-400 text-center">{idx + 1}</td>
                    <td className="p-3.5">
                      <span className="px-2.5 py-1 bg-purple-100 text-purple-900 font-extrabold rounded-lg text-[10px]">
                        {item.jenis}
                      </span>
                    </td>
                    <td className="p-3.5 font-bold text-slate-900">{item.bidang}</td>
                    <td className="p-3.5 text-slate-800 font-medium leading-relaxed">
                      {item.judul_regulasi}
                    </td>
                    <td className="p-3.5 text-center">
                      <button
                        onClick={() => handleDownloadNspk(item)}
                        className="px-3 py-1.5 bg-purple-600 hover:bg-purple-700 text-white rounded-xl font-bold text-[11px] shadow-xs flex items-center justify-center gap-1.5 mx-auto transition-all"
                        title="Unduh / Buka Dokumen Regulasi"
                      >
                        <Download size={13} />
                        <span>Unduh File</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
