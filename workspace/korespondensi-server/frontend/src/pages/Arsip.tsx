import { useCallback, useEffect, useState } from 'react';
import {
  Archive,
  Building2,
  Calendar,
  Clock,
  Download,
  ExternalLink,
  Eye,
  FileText,
  Filter,
  Mail,
  RefreshCw,
  Search,
  User,
  X,
} from 'lucide-react';
import { format } from 'date-fns';
import { id as idLocale } from 'date-fns/locale/id';
import { api } from '../lib/api';
import { formatDateID } from '../lib/utils';
import { ScrollableTableCard } from '../components/ScrollableTableCard';
import { TableSkeleton } from '../components/TableSkeleton';
import type { ArsipItem } from '../types/arsip';

interface ArsipKorespondensiItem {
  id: number;
  unique_id: string;
  tahun: number;
  no_agenda_dispo: string | null;
  nomor_surat: string | null;
  tanggal_surat: string | null;
  tanggal_diterima_ula: string | null;
  asal_surat: string | null;
  hal: string | null;
  diteruskan_kepada: string | null;
  arahan_lanjut: string | null;
  catatan: string | null;
  drive_file_url: string | null;
  filter_reason: string | null;
}

const getKategoriColor = (kategori: string) => {
  if (kategori === 'Surat Keputusan') return 'bg-rose-500/20 text-rose-600 border-rose-500/30';
  if (kategori === 'Regulasi') return 'bg-amber-500/20 text-amber-700 border-amber-500/30';
  if (kategori === 'Surat Edaran') return 'bg-sky-500/20 text-sky-700 border-sky-500/30';
  return 'bg-slate-100 text-slate-700 border-slate-200';
};

const BIDANG_ORDER = [
  'Pekerjaan Umum',
  'Perumahan dan Kawasan Permukiman',
  'Kelautan dan Perikanan',
  'Perhubungan',
  'Komunikasi dan Informatika',
  'Statistik dan Persandian',
  'Tata Usaha',
  'Lainnya',
];

const BIDANG_THEME: Record<string, { dot: string }> = {
  'Pekerjaan Umum': { dot: 'bg-orange-500 shadow-orange-500/50' },
  'Perumahan dan Kawasan Permukiman': { dot: 'bg-sky-500 shadow-sky-500/50' },
  'Kelautan dan Perikanan': { dot: 'bg-cyan-500 shadow-cyan-500/50' },
  'Perhubungan': { dot: 'bg-violet-500 shadow-violet-500/50' },
  'Komunikasi dan Informatika': { dot: 'bg-pink-500 shadow-pink-500/50' },
  'Statistik dan Persandian': { dot: 'bg-teal-500 shadow-teal-500/50' },
  'Tata Usaha': { dot: 'bg-yellow-500 shadow-yellow-500/50' },
  'Lainnya': { dot: 'bg-slate-400 shadow-slate-400/50' },
};

const DEFAULT_THEME = { dot: 'bg-blue-600 shadow-blue-600/50' };

export default function Arsip() {
  const [activeTab, setActiveTab] = useState<'korespondensi' | 'dokumen'>('korespondensi');

  // Tab 1: Arsip Korespondensi (2024–2025)
  const [korespondensiList, setKorespondensiList] = useState<ArsipKorespondensiItem[]>([]);
  const [loadingKor, setLoadingKor] = useState(true);
  const [tahunFilter, setTahunFilter] = useState<'all' | '2025' | '2024'>('all');
  const [korInput, setKorInput] = useState('');
  const [korSearch, setKorSearch] = useState('');
  const [korStats, setKorStats] = useState({ total: 0, y2024: 0, y2025: 0 });
  const [selectedKor, setSelectedKor] = useState<ArsipKorespondensiItem | null>(null);

  // Tab 2: Arsip Dokumen PUU
  const [arsips, setArsips] = useState<ArsipItem[]>([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterKategori, setFilterKategori] = useState('Semua');
  const [filterBidang, setFilterBidang] = useState('Semua');

  const fetchKorespondensi = useCallback(async (yr: 'all' | '2025' | '2024', q: string) => {
    setLoadingKor(true);
    try {
      const params: Record<string, string | number> = { limit: 200 };
      if (yr !== 'all') params.tahun = Number(yr);
      if (q) params.q = q;
      const res = await api.get('/arsip/korespondensi', { params });
      setKorespondensiList(res.data.data || []);
      if (res.data.stats) setKorStats(res.data.stats);
    } catch (error) {
      console.error('Gagal mengambil arsip korespondensi:', error);
    } finally {
      setLoadingKor(false);
    }
  }, []);

  const fetchArsips = useCallback(async () => {
    try {
      const res = await api.get('/arsip/puu');
      setArsips(res.data.data || []);
    } catch (error) {
      console.error('Gagal mengambil data arsip dokumen:', error);
    }
  }, []);

  useEffect(() => {
    fetchKorespondensi(tahunFilter, korSearch);
  }, [fetchKorespondensi, tahunFilter, korSearch]);

  useEffect(() => {
    fetchArsips();
  }, [fetchArsips]);

  const filteredArsips = arsips.filter((a) => {
    const matchSearch =
      a.judul.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (a.no_dokumen && a.no_dokumen.toLowerCase().includes(searchTerm.toLowerCase()));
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
    ...BIDANG_ORDER.filter((b) => groupedArsips[b]),
    ...Object.keys(groupedArsips).filter((b) => !BIDANG_ORDER.includes(b)),
  ];

  const uniqueBidangs = ['Semua', ...Array.from(new Set(arsips.map((a) => a.bidang || 'Lainnya')))];

  return (
    <div className="space-y-6 animate-in fade-in duration-500">
      {/* Header & Tabs */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4 bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
        <div>
          <h1 className="text-2xl font-bold text-slate-800 tracking-tight flex items-center gap-2.5">
            <Archive className="text-indigo-600" /> Arsip Digital & Korespondensi Lama
          </h1>
          <p className="text-sm text-slate-500 mt-1">
            Pemetaan arsip surat masuk tahun sebelumnya (2024–2025) serta gudang dokumen resmi Substansi PUU.
          </p>
        </div>

        <div className="flex items-center gap-1.5 bg-slate-100 p-1 rounded-xl border border-slate-200 self-start lg:self-auto">
          <button
            type="button"
            onClick={() => setActiveTab('korespondensi')}
            className={`px-3.5 py-2 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5 ${
              activeTab === 'korespondensi'
                ? 'bg-indigo-600 text-white shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Mail size={14} /> Arsip Korespondensi ({korStats.total})
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('dokumen')}
            className={`px-3.5 py-2 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5 ${
              activeTab === 'dokumen'
                ? 'bg-indigo-600 text-white shadow-xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <FileText size={14} /> Dokumen PUU ({arsips.length})
          </button>
        </div>
      </div>

      {activeTab === 'korespondensi' ? (
        <div className="space-y-4">
          {/* Filter Bar Arsip Korespondensi */}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setKorSearch(korInput.trim());
              }}
              className="flex items-center gap-2 flex-1 max-w-xl"
            >
              <div className="relative flex-1">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
                <input
                  type="text"
                  placeholder="Cari no. surat, no. agenda, asal surat, atau perihal (2024–2025)..."
                  value={korInput}
                  onChange={(e) => setKorInput(e.target.value)}
                  className="w-full bg-white border border-slate-200 rounded-xl pl-9 pr-4 py-2 text-sm text-slate-800 focus:outline-none focus:border-indigo-500 shadow-2xs"
                />
              </div>
              <button
                type="submit"
                className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-semibold transition-colors shadow-2xs"
              >
                Cari
              </button>
              {korSearch && (
                <button
                  type="button"
                  onClick={() => {
                    setKorInput('');
                    setKorSearch('');
                  }}
                  className="px-3 py-2 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-xl text-xs font-medium transition-colors"
                >
                  Reset
                </button>
              )}
            </form>

            <div className="flex items-center gap-2 flex-wrap">
              <div className="flex items-center bg-white border border-slate-200 rounded-xl p-1 text-xs shadow-2xs">
                {(
                  [
                    { key: 'all', label: `Semua (${korStats.total})` },
                    { key: '2025', label: `2025 (${korStats.y2025})` },
                    { key: '2024', label: `2024 (${korStats.y2024})` },
                  ] as const
                ).map((t) => (
                  <button
                    key={t.key}
                    type="button"
                    onClick={() => setTahunFilter(t.key)}
                    className={`px-3 py-1.5 rounded-lg font-medium transition-all ${
                      tahunFilter === t.key
                        ? 'bg-indigo-600 text-white font-semibold shadow-2xs'
                        : 'text-slate-600 hover:bg-slate-100'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => fetchKorespondensi(tahunFilter, korSearch)}
                className="p-2 bg-white hover:bg-slate-50 border border-slate-200 rounded-xl text-slate-600 transition-colors shadow-2xs"
                title="Muat ulang arsip"
              >
                <RefreshCw size={15} className={loadingKor ? 'animate-spin' : ''} />
              </button>
            </div>
          </div>

          {/* Tabel Arsip Korespondensi */}
          <ScrollableTableCard itemCount={korespondensiList.length}>
            {loadingKor ? (
              <TableSkeleton rows={6} cols={8} />
            ) : (
              <table className="w-full text-left border-collapse">
                <thead className="sticky top-0 z-10 bg-slate-50 shadow-2xs">
                  <tr className="bg-slate-50 border-b border-slate-200">
                    <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 w-8 text-center">#</th>
                    <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 min-w-[85px]">No. Agenda</th>
                    <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 min-w-[155px]">Tanggal & Nomor Surat</th>
                    <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 min-w-[240px]">Hal</th>
                    <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 min-w-[140px]">Asal Surat</th>
                    <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 w-20 text-center">Tahun</th>
                    <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 text-center w-16">Berkas</th>
                    <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 text-center w-10">Aksi</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {korespondensiList.map((row, i) => (
                    <tr
                      key={row.id}
                      onClick={() => setSelectedKor(row)}
                      className="hover:bg-indigo-50/40 transition-colors group cursor-pointer"
                    >
                      <td className="px-2 py-2.5 text-xs font-mono text-slate-600 text-center">{i + 1}</td>
                      <td className="px-2 py-2.5 align-top whitespace-nowrap">
                        {row.no_agenda_dispo ? (
                          <span className="inline-block px-1.5 py-0.5 rounded-md text-xs font-mono font-bold bg-slate-100 text-slate-800 border border-slate-200">
                            {row.no_agenda_dispo}
                          </span>
                        ) : (
                          <span className="text-xs text-slate-300">-</span>
                        )}
                      </td>
                      <td className="px-2 py-2.5 align-top">
                        <code className="text-xs font-mono font-semibold text-indigo-700 bg-indigo-50 px-1.5 py-0.5 rounded border border-indigo-100 whitespace-nowrap">
                          {row.nomor_surat || '-'}
                        </code>
                        <div className="text-[11px] text-slate-500 mt-1 whitespace-nowrap">
                          {formatDateID(row.tanggal_surat)}
                        </div>
                      </td>
                      <td className="px-2 py-2.5 align-top">
                        <div className="text-[13px] text-slate-800 leading-snug line-clamp-3" title={row.hal || ''}>
                          {row.hal || '-'}
                        </div>
                      </td>
                      <td className="px-2 py-2.5 align-top">
                        <span className="text-[13px] font-medium text-slate-800 line-clamp-2 leading-snug" title={row.asal_surat || ''}>
                          {row.asal_surat || '-'}
                        </span>
                      </td>
                      <td className="px-2 py-2.5 align-top text-center whitespace-nowrap">
                        <span className="inline-block px-2 py-0.5 rounded-full text-[11px] font-bold bg-slate-100 text-slate-700 border border-slate-200">
                          {row.tahun || '-'}
                        </span>
                      </td>
                      <td className="px-2 py-2.5 text-center" onClick={(e) => e.stopPropagation()}>
                        {row.drive_file_url ? (
                          <a
                            href={row.drive_file_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center justify-center p-1.5 rounded-lg text-indigo-600 hover:text-white hover:bg-indigo-600 border border-indigo-200 transition-colors"
                            title="Buka Berkas Google Drive"
                          >
                            <ExternalLink size={14} />
                          </a>
                        ) : (
                          <span className="text-slate-300">-</span>
                        )}
                      </td>
                      <td className="px-2 py-2.5 text-center" onClick={(e) => e.stopPropagation()}>
                        <button
                          type="button"
                          onClick={() => setSelectedKor(row)}
                          className="p-1.5 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                          title="Lihat Detail Arsip Surat"
                        >
                          <Eye size={16} />
                        </button>
                      </td>
                    </tr>
                  ))}
                  {korespondensiList.length === 0 && (
                    <tr>
                      <td colSpan={8} className="py-16 text-center text-slate-500">
                        <Archive size={32} className="mx-auto mb-2 opacity-30" />
                        <p className="text-sm">Tidak ada arsip korespondensi yang cocok dengan filter saat ini.</p>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            )}
          </ScrollableTableCard>
        </div>
      ) : (
        /* Tab 2: Arsip Dokumen PUU */
        <div className="space-y-6">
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
                {uniqueBidangs.map((b) => (
                  <option key={b} value={b}>
                    {b}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {filteredArsips.length === 0 ? (
            <div className="bg-white border border-slate-200 rounded-2xl p-12 text-center shadow-sm">
              <div className="flex flex-col items-center justify-center">
                <Archive size={48} className="text-slate-400 mb-3" />
                <p className="text-slate-500">Belum ada arsip dokumen PUU.</p>
              </div>
            </div>
          ) : (
            <div className="space-y-10">
              {sortedGroups.map((groupName) => {
                const items = groupedArsips[groupName];
                const theme = BIDANG_THEME[groupName] ?? DEFAULT_THEME;
                return (
                  <div key={groupName} className="space-y-4">
                    <div className="flex items-center gap-3 border-b border-slate-200 pb-2">
                      <span className={`w-2.5 h-2.5 rounded-full shadow-lg ${theme.dot}`}></span>
                      <h2 className="text-lg font-bold text-slate-800 tracking-tight">{groupName}</h2>
                      <span className="text-xs font-semibold border px-2.5 py-0.5 rounded-full text-slate-600 bg-slate-100 border-slate-200">
                        {items.length} Arsip
                      </span>
                    </div>

                    <div className="bg-white border border-slate-200 rounded-2xl overflow-hidden shadow-sm">
                      <div className="overflow-x-auto">
                        <table className="w-full text-left border-collapse">
                          <thead>
                            <tr className="bg-slate-50 border-b border-slate-200">
                              <th className="px-4 py-3 text-xs font-semibold text-slate-600 uppercase tracking-wider">Judul & No. Dokumen</th>
                              <th className="px-4 py-3 text-xs font-semibold text-slate-600 uppercase tracking-wider">Kegiatan</th>
                              <th className="px-4 py-3 text-xs font-semibold text-slate-600 uppercase tracking-wider">Kategori</th>
                              <th className="px-4 py-3 text-xs font-semibold text-slate-600 uppercase tracking-wider">Diunggah</th>
                              <th className="px-4 py-3 text-xs font-semibold text-slate-600 uppercase tracking-wider">Status</th>
                              <th className="px-4 py-3 text-xs font-semibold text-slate-600 uppercase tracking-wider text-right">Aksi</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {items.map((arsip) => (
                              <tr key={arsip.id} className="hover:bg-slate-50 even:bg-slate-50/50 transition-colors group">
                                <td className="px-4 py-3">
                                  <div className="font-medium text-slate-900 mb-1 flex items-start gap-2">
                                    <FileText size={16} className="text-slate-400 mt-0.5 shrink-0" />
                                    <span className="line-clamp-2 leading-tight">{arsip.judul}</span>
                                  </div>
                                  <div className="text-xs text-slate-500 mt-1 pl-6">
                                    No: <span className="font-mono text-slate-600">{arsip.no_dokumen || '-'}</span>
                                    {arsip.kode_klasifikasi && ` • Klasifikasi: ${arsip.kode_klasifikasi}`}
                                  </div>
                                </td>
                                <td className="px-4 py-3">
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
                                <td className="px-4 py-3">
                                  <span className={`inline-flex items-center px-2.5 py-1 rounded-md text-xs font-medium border ${getKategoriColor(arsip.kategori)}`}>
                                    {arsip.kategori}
                                  </span>
                                </td>
                                <td className="px-4 py-3 text-sm text-slate-600">
                                  <div className="flex flex-col gap-1">
                                    <div className="flex items-center gap-1.5">
                                      <Calendar size={13} className="text-slate-400" />
                                      {format(new Date(arsip.diunggah_pada), 'dd MMM yyyy', { locale: idLocale })}
                                    </div>
                                    <div className="flex items-center gap-1.5 text-slate-500 text-xs">
                                      <User size={12} className="text-slate-400" /> {arsip.uploader}
                                    </div>
                                  </div>
                                </td>
                                <td className="px-4 py-3">
                                  <span
                                    className={`text-xs font-medium px-2 py-1 rounded ${
                                      arsip.status === 'Aktif' ? 'bg-emerald-100 text-emerald-700' : 'bg-rose-100 text-rose-700'
                                    }`}
                                  >
                                    {arsip.status}
                                  </span>
                                </td>
                                <td className="px-4 py-3 text-right">
                                  <a
                                    href={`${arsip.file_path}`}
                                    target="_blank"
                                    rel="noreferrer"
                                    className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-white hover:bg-slate-50 text-slate-700 hover:text-slate-900 rounded-lg text-xs font-medium transition-colors border border-slate-200 shadow-sm"
                                    title="Unduh Dokumen"
                                  >
                                    <Download size={14} /> Unduh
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
      )}

      {/* Modal Detail Arsip Korespondensi */}
      {selectedKor && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fadeIn"
          role="dialog"
          aria-modal="true"
        >
          <div className="bg-white border border-slate-200 rounded-2xl shadow-2xl w-full max-w-2xl overflow-hidden flex flex-col max-h-[90vh]">
            <div className="p-5 border-b border-slate-100 flex items-center justify-between bg-slate-50">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white">
                  <Archive size={17} />
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-800">Detail Arsip Korespondensi {selectedKor.tahun}</h3>
                  <p className="text-xs text-slate-500 font-mono">{selectedKor.unique_id}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setSelectedKor(null)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200 transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            <div className="p-5 overflow-y-auto space-y-4">
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2.5">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div>
                    <span className="text-xs text-slate-500 block font-medium">Nomor Surat</span>
                    <code className="text-sm font-mono font-bold text-indigo-700">
                      {selectedKor.nomor_surat || '-'}
                    </code>
                  </div>
                  <div className="text-right">
                    <span className="text-xs text-slate-500 block font-medium">No. Agenda</span>
                    <span className="text-xs font-mono font-bold px-2 py-0.5 rounded bg-white border border-slate-200 text-slate-800">
                      {selectedKor.no_agenda_dispo || '-'}
                    </span>
                  </div>
                </div>
                <div className="border-t border-slate-200 pt-2.5">
                  <span className="text-xs text-slate-500 block mb-0.5 font-medium">Asal Surat</span>
                  <p className="text-sm font-semibold text-slate-800">{selectedKor.asal_surat || '-'}</p>
                </div>
              </div>

              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-1.5">
                  Hal / Perihal
                </span>
                <div className="p-4 rounded-xl bg-indigo-50/40 border border-indigo-100 text-slate-800 text-sm leading-relaxed font-medium">
                  {selectedKor.hal || '-'}
                </div>
              </div>

              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-2 flex items-center gap-1.5">
                  <Clock size={14} className="text-indigo-600" /> Kronologi Tanggal
                </span>
                <div className="grid grid-cols-2 gap-2.5 p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="p-2.5 rounded-lg bg-white border border-slate-200">
                    <span className="text-[11px] text-slate-500 block font-medium">Tanggal Surat</span>
                    <span className="text-xs font-bold text-slate-800 block mt-0.5">
                      {formatDateID(selectedKor.tanggal_surat)}
                    </span>
                  </div>
                  <div className="p-2.5 rounded-lg bg-white border border-slate-200">
                    <span className="text-[11px] text-slate-500 block font-medium">Tanggal Diterima ULA</span>
                    <span className="text-xs font-bold text-slate-800 block mt-0.5">
                      {formatDateID(selectedKor.tanggal_diterima_ula)}
                    </span>
                  </div>
                </div>
              </div>

              {(selectedKor.diteruskan_kepada || selectedKor.arahan_lanjut || selectedKor.catatan) && (
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2 text-xs">
                  {selectedKor.diteruskan_kepada && (
                    <div>
                      <span className="font-semibold text-slate-500 block">Diteruskan Kepada:</span>
                      <p className="text-slate-800 mt-0.5">{selectedKor.diteruskan_kepada}</p>
                    </div>
                  )}
                  {selectedKor.arahan_lanjut && (
                    <div>
                      <span className="font-semibold text-slate-500 block">Arahan Lanjut:</span>
                      <p className="text-slate-800 mt-0.5">{selectedKor.arahan_lanjut}</p>
                    </div>
                  )}
                  {selectedKor.catatan && (
                    <div>
                      <span className="font-semibold text-slate-500 block">Catatan:</span>
                      <p className="text-slate-800 mt-0.5">{selectedKor.catatan}</p>
                    </div>
                  )}
                </div>
              )}

              {selectedKor.drive_file_url && (
                <a
                  href={selectedKor.drive_file_url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center justify-between p-3.5 rounded-xl border border-indigo-200 bg-indigo-50/40 hover:bg-indigo-100/60 text-indigo-700 font-medium text-sm transition-colors"
                >
                  <span>Buka Berkas Scan di Google Drive</span>
                  <ExternalLink size={16} />
                </a>
              )}
            </div>

            <div className="p-4 border-t border-slate-100 bg-slate-50 flex justify-end">
              <button
                type="button"
                onClick={() => setSelectedKor(null)}
                className="px-4 py-2 bg-slate-200 hover:bg-slate-300 text-slate-700 text-sm font-medium rounded-xl transition-colors"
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
