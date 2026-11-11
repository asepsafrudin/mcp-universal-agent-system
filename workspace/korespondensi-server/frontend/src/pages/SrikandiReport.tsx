import { useState } from 'react';
import { 
  FileText, 
  Search, 
  RefreshCw, 
  ExternalLink, 
  Calendar, 
  Eye, 
  X, 
  CheckCircle2, 
  AlertCircle, 
  Filter, 
  RotateCcw, 
  Download, 
  Users, 
  Paperclip, 
  ShieldCheck, 
  Clock, 
  Database,
  Building,
  Check,
  ChevronLeft,
  ChevronRight,
  Layers,
  Sparkles
} from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { api } from '../lib/api';
import { cn } from '../lib/utils';
import { TableSkeleton } from '../components/TableSkeleton';

interface SrikandiStats {
  total_surat: number;
  total_sah: number;
  total_draft: number;
  total_lampiran: number;
  total_size_mb: number;
  total_vectors: number;
  modules: Record<string, number>;
  latest_scraped: string;
}

interface SrikandiSuratItem {
  id: number;
  nomor_naskah: string;
  is_sah: boolean;
  status_badge: string;
  tanggal_naskah: string;
  pengirim: string;
  penerima: string;
  perihal: string;
  sifat_naskah: string;
  status_disposisi: string;
  module_source: string;
  has_attachment: boolean;
  lampiran_count: number;
  verifikator_count: number;
  scraped_at: string;
}

interface SrikandiAttachment {
  id: number | string;
  filename: string;
  file_type: string;
  file_size: number;
  file_size_kb: number;
  local_path: string;
  exists_on_disk: boolean;
  is_valid_pdf?: boolean;
  is_main_naskah?: boolean;
  downloaded_at: string;
}

interface SrikandiDetailData {
  id: number;
  nomor_naskah: string;
  is_sah: boolean;
  status_badge: string;
  tanggal_naskah: string;
  tanggal_diterima: string;
  pengirim: string;
  penerima: string;
  perihal: string;
  ringkasan?: string;
  sifat_naskah: string;
  status_disposisi: string;
  module_source: string;
  detail_url: string;
  scraped_at: string;
  verifikator_list: string[][];
  history_logs: string[];
  dom_fields: Record<string, string>;
  attachments: SrikandiAttachment[];
}

export default function SrikandiReport() {
  const [search, setSearch] = useState('');
  const [inputVal, setInputVal] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'sah' | 'draft'>('all');
  const [moduleFilter, setModuleFilter] = useState<string>('all');
  const [page, setPage] = useState(1);
  const [selectedSuratId, setSelectedSuratId] = useState<number | null>(null);
  const [copiedNomor, setCopiedNomor] = useState(false);

  // 1. Query Statistik Eksekutif Srikandi
  const { data: stats, isLoading: loadingStats, refetch: refetchStats } = useQuery<SrikandiStats>({
    queryKey: ['srikandi-stats'],
    queryFn: async () => {
      const res = await api.get('/srikandi/stats');
      return res.data.data;
    },
  });

  // 2. Query Daftar Naskah Surat
  const { data: suratResponse, isLoading: loadingSurat, isFetching, refetch: refetchSurat } = useQuery<{
    data: SrikandiSuratItem[];
    pagination: { total: number; page: number; limit: number; total_pages: number };
  }>({
    queryKey: ['srikandi-surat', search, statusFilter, moduleFilter, page],
    queryFn: async () => {
      const params: Record<string, string | number> = { page, limit: 20 };
      if (search) params.q = search;
      if (statusFilter !== 'all') params.status = statusFilter;
      if (moduleFilter !== 'all') params.module = moduleFilter;
      const res = await api.get('/srikandi/surat', { params });
      return res.data;
    },
  });

  // 3. Query Rincian Naskah Tertentu
  const { data: suratDetail, isLoading: loadingDetail } = useQuery<SrikandiDetailData>({
    queryKey: ['srikandi-detail', selectedSuratId],
    queryFn: async () => {
      if (!selectedSuratId) return null;
      const res = await api.get(`/srikandi/surat/${selectedSuratId}`);
      return res.data.data;
    },
    enabled: !!selectedSuratId,
  });

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setSearch(inputVal);
    setPage(1);
  };

  const handleResetFilter = () => {
    setInputVal('');
    setSearch('');
    setStatusFilter('all');
    setModuleFilter('all');
    setPage(1);
  };

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedNomor(true);
    setTimeout(() => setCopiedNomor(false), 2000);
  };

  const suratList = suratResponse?.data || [];
  const pagination = suratResponse?.pagination || { total: 0, page: 1, limit: 20, total_pages: 1 };

  return (
    <div className="space-y-6 pb-12">
      {/* HEADER SECTION */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-6 sm:p-7 shadow-xs">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-blue-50 text-blue-700 text-xs font-semibold ring-1 ring-blue-700/10">
              <ShieldCheck className="w-3.5 h-3.5" />
              <span>Portal SRIKANDI Nasional — Ditjen Bina Bangda</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
              Laporan & Eksplorasi Persuratan SRIKANDI
            </h1>
            <p className="text-sm text-slate-600 max-w-3xl">
              Antarmuka kurasi naskah dinas, verifikasi paraf, disposisi, dan berkas lampiran yang disinkronkan secara inkremental dari portal kearsipan nasional SRIKANDI.
            </p>
          </div>

          <div className="flex items-center gap-2 self-start md:self-center">
            <button
              onClick={() => { refetchStats(); refetchSurat(); }}
              className="inline-flex items-center gap-2 px-3.5 py-2 text-xs font-semibold text-slate-700 bg-slate-100 hover:bg-slate-200 active:scale-95 rounded-xl transition-all"
              title="Perbarui Data Tampilan"
            >
              <RefreshCw className={cn("w-3.5 h-3.5", isFetching && "animate-spin text-blue-600")} />
              <span>Segarkan</span>
            </button>
          </div>
        </div>

        {/* METRICS ROW */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5 mt-6 pt-6 border-t border-slate-100">
          <div className="bg-slate-50/70 border border-slate-200/60 rounded-xl p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">Total Naskah Terdata</span>
              <span className="p-1.5 rounded-lg bg-blue-100 text-blue-700"><FileText className="w-4 h-4" /></span>
            </div>
            <div className="text-2xl font-black text-slate-900 mt-2">
              {loadingStats ? "..." : stats?.total_surat.toLocaleString('id-ID')}
            </div>
            <div className="text-[11px] text-slate-500 mt-1">
              Sinkronisasi aktif: {stats?.latest_scraped ? stats.latest_scraped.split('T')[0] : 'Terkini'}
            </div>
          </div>

          <div className="bg-emerald-50/50 border border-emerald-200/60 rounded-xl p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-emerald-800">Naskah Sah / Definitif</span>
              <span className="p-1.5 rounded-lg bg-emerald-100 text-emerald-700"><CheckCircle2 className="w-4 h-4" /></span>
            </div>
            <div className="text-2xl font-black text-emerald-900 mt-2">
              {loadingStats ? "..." : stats?.total_sah.toLocaleString('id-ID')}
            </div>
            <div className="text-[11px] text-emerald-700 font-medium mt-1">
              {stats?.total_surat ? `${Math.round((stats.total_sah / stats.total_surat) * 100)}% dari total arsip` : '-'}
            </div>
          </div>

          <div className="bg-amber-50/50 border border-amber-200/60 rounded-xl p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-amber-800">Naskah Draf / Proses</span>
              <span className="p-1.5 rounded-lg bg-amber-100 text-amber-700"><Clock className="w-4 h-4" /></span>
            </div>
            <div className="text-2xl font-black text-amber-900 mt-2">
              {loadingStats ? "..." : stats?.total_draft.toLocaleString('id-ID')}
            </div>
            <div className="text-[11px] text-amber-700 mt-1">
              Nomor sementara (XXX) / QR merah
            </div>
          </div>

          <div className="bg-sky-50/60 border border-sky-200/70 rounded-xl p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-sky-800">Lampiran & Indeks RAG</span>
              <span className="p-1.5 rounded-lg bg-sky-100 text-sky-700"><Database className="w-4 h-4" /></span>
            </div>
            <div className="text-2xl font-black text-sky-950 mt-2">
              {loadingStats ? "..." : `${stats?.total_lampiran || 0} File`}
            </div>
            <div className="text-[11px] text-sky-700 mt-1">
              {stats?.total_size_mb || 0} MB • {stats?.total_vectors || 0} Vektor AI
            </div>
          </div>
        </div>
      </div>

      {/* FILTER & SEARCH BAR */}
      <div className="bg-white border border-slate-200/80 rounded-2xl p-4 shadow-xs space-y-3">
        <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
          {/* Status Tabs */}
          <div className="inline-flex items-center p-1 bg-slate-100 rounded-xl text-xs font-semibold">
            <button
              onClick={() => { setStatusFilter('all'); setPage(1); }}
              className={cn(
                "px-3 py-1.5 rounded-lg transition-all",
                statusFilter === 'all' 
                  ? "bg-white text-slate-900 shadow-xs" 
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              Semua Naskah ({stats?.total_surat || 0})
            </button>
            <button
              onClick={() => { setStatusFilter('sah'); setPage(1); }}
              className={cn(
                "px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5",
                statusFilter === 'sah' 
                  ? "bg-emerald-600 text-white shadow-xs" 
                  : "text-emerald-700 hover:text-emerald-900"
              )}
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Naskah Sah ({stats?.total_sah || 0})</span>
            </button>
            <button
              onClick={() => { setStatusFilter('draft'); setPage(1); }}
              className={cn(
                "px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5",
                statusFilter === 'draft' 
                  ? "bg-amber-600 text-white shadow-xs" 
                  : "text-amber-700 hover:text-amber-900"
              )}
            >
              <AlertCircle className="w-3.5 h-3.5" />
              <span>Draf ({stats?.total_draft || 0})</span>
            </button>
          </div>

          {/* Module Selector & Reset */}
          <div className="flex items-center gap-2">
            <select
              value={moduleFilter}
              onChange={(e) => { setModuleFilter(e.target.value); setPage(1); }}
              aria-label="Filter Berdasarkan Modul Persuratan"
              className="px-3 py-2 text-xs font-medium border border-slate-200 rounded-xl bg-white text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            >
              <option value="all">Semua Modul Persuratan</option>
              <option value="verifikasi_naskah">Verifikasi Naskah (Keluar)</option>
              <option value="surat_masuk">Surat Masuk</option>
            </select>

            {(search || statusFilter !== 'all' || moduleFilter !== 'all') && (
              <button
                onClick={handleResetFilter}
                className="px-3 py-2 text-xs font-semibold text-rose-600 bg-rose-50 hover:bg-rose-100 rounded-xl transition-all flex items-center gap-1"
                title="Reset Semua Filter"
              >
                <RotateCcw className="w-3 h-3" />
                <span>Reset</span>
              </button>
            )}
          </div>
        </div>

        {/* Search Input Bar */}
        <form onSubmit={handleSearchSubmit} className="relative">
          <input
            type="text"
            value={inputVal}
            onChange={(e) => setInputVal(e.target.value)}
            placeholder="Cari naskah: ketik nomor surat (misal: 100.4.3), perihal, nama pengirim, atau penerima lalu tekan Enter..."
            className="w-full pl-10 pr-24 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:bg-white transition-all"
          />
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <button
            type="submit"
            className="absolute right-2 top-1/2 -translate-y-1/2 px-3 py-1 bg-blue-600 hover:bg-blue-700 active:scale-95 text-white text-xs font-semibold rounded-lg shadow-xs transition-all"
          >
            Cari
          </button>
        </form>
      </div>

      {/* TABLE SECTION */}
      <div className="bg-white border border-slate-200/80 rounded-2xl shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50/80 border-b border-slate-200/80 text-[11px] font-bold text-slate-600 uppercase tracking-wider">
                <th className="py-3 px-4 w-12 text-center">No</th>
                <th className="py-3 px-4 w-64">Nomor Naskah & Status</th>
                <th className="py-3 px-4 min-w-[320px]">Perihal & Sifat</th>
                <th className="py-3 px-4 w-60">Pengirim / Pemroses</th>
                <th className="py-3 px-4 w-44">Tanggal Naskah</th>
                <th className="py-3 px-4 w-28 text-center">Lampiran</th>
                <th className="py-3 px-4 w-28 text-center">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {loadingSurat ? (
                <tr>
                  <td colSpan={7} className="p-8">
                    <TableSkeleton rows={8} cols={7} />
                  </td>
                </tr>
              ) : suratList.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-16 text-center text-slate-500">
                    <AlertCircle className="w-8 h-8 text-slate-300 mx-auto mb-2" />
                    <div className="font-semibold text-slate-700">Tidak ada naskah yang cocok dengan filter</div>
                    <div className="text-[11px] text-slate-400 mt-1">Coba sesuaikan kata kunci pencarian atau reset filter di atas.</div>
                  </td>
                </tr>
              ) : (
                suratList.map((item, idx) => {
                  const rowNumber = (pagination.page - 1) * pagination.limit + idx + 1;
                  return (
                    <tr 
                      key={item.id} 
                      className="hover:bg-blue-50/40 transition-colors group"
                    >
                      {/* No */}
                      <td className="py-3.5 px-4 text-center font-medium text-slate-400">
                        {rowNumber}
                      </td>

                      {/* Nomor Naskah & Status */}
                      <td className="py-3.5 px-4">
                        <div className="font-bold text-slate-900 group-hover:text-blue-700 transition-colors font-mono text-[12px]">
                          {item.nomor_naskah || "(Nomor Belum Terbit)"}
                        </div>
                        <div className="mt-1 flex items-center gap-1.5">
                          {item.is_sah ? (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 text-[10px] font-bold ring-1 ring-emerald-600/20">
                              <CheckCircle2 className="w-2.5 h-2.5" />
                              <span>Definitif / Sah</span>
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-50 text-amber-700 text-[10px] font-bold ring-1 ring-amber-600/20">
                              <Clock className="w-2.5 h-2.5" />
                              <span>Draf (QR Merah)</span>
                            </span>
                          )}
                          <span className="text-[10px] text-slate-400 font-mono">
                            ID: {item.id}
                          </span>
                        </div>
                      </td>

                      {/* Perihal & Sifat */}
                      <td className="py-3.5 px-4">
                        <div className="font-semibold text-slate-800 line-clamp-2 leading-relaxed">
                          {item.perihal}
                        </div>
                        <div className="mt-1.5 flex items-center gap-2 text-[11px] text-slate-500">
                          <span className="inline-block px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 font-medium text-[10px]">
                            {item.sifat_naskah}
                          </span>
                          {item.verifikator_count > 0 && (
                            <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
                              <Users className="w-3 h-3 text-slate-400" />
                              <span>{item.verifikator_count} Verifikator</span>
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Pengirim */}
                      <td className="py-3.5 px-4">
                        <div className="text-slate-700 font-medium line-clamp-2 text-[11px]">
                          {item.pengirim}
                        </div>
                        <div className="text-[10px] text-slate-400 mt-0.5">
                          Modul: {item.module_source}
                        </div>
                      </td>

                      {/* Tanggal */}
                      <td className="py-3.5 px-4">
                        <div className="text-slate-800 font-medium">
                          {item.tanggal_naskah}
                        </div>
                        <div className="text-[10px] text-slate-400 mt-0.5">
                          Status: <span className="font-semibold text-slate-600">{item.status_disposisi}</span>
                        </div>
                      </td>

                      {/* Lampiran */}
                      <td className="py-3.5 px-4 text-center">
                        {item.has_attachment ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 text-[11px] font-semibold">
                            <Paperclip className="w-3 h-3" />
                            <span>{item.lampiran_count > 0 ? item.lampiran_count : "1"} file</span>
                          </span>
                        ) : (
                          <span className="text-slate-300">-</span>
                        )}
                      </td>

                      {/* Aksi */}
                      <td className="py-3.5 px-4 text-center">
                        <button
                          onClick={() => setSelectedSuratId(item.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 bg-slate-100 hover:bg-blue-600 hover:text-white text-slate-700 text-xs font-semibold rounded-lg transition-all shadow-2xs"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span>Telaah</span>
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* PAGINATION FOOTER */}
        <div className="bg-slate-50/80 border-t border-slate-200/80 px-4 py-3 flex items-center justify-between text-xs text-slate-600">
          <div>
            Menampilkan <span className="font-bold text-slate-800">{suratList.length}</span> dari{' '}
            <span className="font-bold text-slate-800">{pagination.total}</span> naskah
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="p-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-all"
              title="Halaman Sebelumnya"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="font-semibold text-slate-800 px-2">
              Halaman {page} dari {pagination.total_pages}
            </span>
            <button
              onClick={() => setPage((p) => Math.min(pagination.total_pages, p + 1))}
              disabled={page >= pagination.total_pages}
              className="p-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-all"
              title="Halaman Berikutnya"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>

      {/* MODAL TELAAH MENDALAM NASKAH (HUMAN-READABLE DRAWER / MODAL) */}
      {selectedSuratId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-slate-900/60 backdrop-blur-xs animate-in fade-in duration-150">
          <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-4xl max-h-[92vh] flex flex-col overflow-hidden animate-in zoom-in-95 duration-150">
            {/* Modal Header */}
            <div className="px-6 py-5 border-b border-slate-100 bg-slate-50/70 flex items-start justify-between gap-4">
              <div className="space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-xs font-mono font-bold text-blue-700 bg-blue-50 px-2 py-0.5 rounded-md ring-1 ring-blue-700/10">
                    ID #{suratDetail?.id || selectedSuratId}
                  </span>
                  {suratDetail?.is_sah ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-800 text-xs font-bold ring-1 ring-emerald-600/20">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                      <span>Naskah Definitif & Sah</span>
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-amber-50 text-amber-800 text-xs font-bold ring-1 ring-amber-600/20">
                      <AlertCircle className="w-3.5 h-3.5 text-amber-600" />
                      <span>Naskah Draf (Belum Sah / QR Merah)</span>
                    </span>
                  )}
                  <span className="text-xs text-slate-500 font-medium">
                    Modul: {suratDetail?.module_source}
                  </span>
                </div>
                <h3 className="text-lg font-extrabold text-slate-900 tracking-tight font-mono">
                  {suratDetail?.nomor_naskah || "Memuat..."}
                </h3>
              </div>

              <button
                onClick={() => setSelectedSuratId(null)}
                className="p-2 rounded-xl text-slate-400 hover:text-slate-600 hover:bg-slate-200/60 transition-all"
                title="Tutup Modal"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 overflow-y-auto space-y-6 flex-1 text-slate-800">
              {loadingDetail ? (
                <div className="p-8 text-center text-slate-500">
                  <RefreshCw className="w-8 h-8 animate-spin mx-auto text-blue-600 mb-2" />
                  <div>Membuka data telaah persuratan...</div>
                </div>
              ) : suratDetail ? (
                <>
                  {/* RINGKASAN NASKAH */}
                  <div className="bg-slate-50/80 rounded-xl p-5 border border-slate-200/60 space-y-3">
                    <div className="flex items-start justify-between gap-4">
                      <div className="space-y-1 flex-1">
                        <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">Perihal Naskah</span>
                        <div className="text-base font-bold text-slate-900 leading-snug">
                          {suratDetail.perihal}
                        </div>
                      </div>
                      <button
                        onClick={() => handleCopy(suratDetail.nomor_naskah)}
                        className="px-2.5 py-1 text-xs font-semibold text-slate-600 bg-white border border-slate-200 rounded-lg hover:bg-slate-100 flex items-center gap-1 shrink-0"
                      >
                        {copiedNomor ? <Check className="w-3 h-3 text-emerald-600" /> : <Layers className="w-3 h-3" />}
                        <span>{copiedNomor ? "Tersalin" : "Salin Nomor"}</span>
                      </button>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-3 border-t border-slate-200/60 text-xs">
                      <div>
                        <span className="text-slate-400 block text-[10px] uppercase font-bold">Pengirim / Konseptor</span>
                        <span className="font-semibold text-slate-800">{suratDetail.pengirim || "-"}</span>
                      </div>
                      <div>
                        <span className="text-slate-400 block text-[10px] uppercase font-bold">Tanggal Naskah</span>
                        <span className="font-semibold text-slate-800">{suratDetail.tanggal_naskah || "-"}</span>
                      </div>
                      <div>
                        <span className="text-slate-400 block text-[10px] uppercase font-bold">Status Persetujuan</span>
                        <span className="font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-md inline-block">
                          {suratDetail.status_disposisi || "SELESAI"}
                        </span>
                      </div>
                    </div>

                    {/* ISI / RINGKASAN NASKAH DINAS JIKA ADA */}
                    {suratDetail.ringkasan && (
                      <div className="pt-3 border-t border-slate-200/60">
                        <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block mb-1.5">
                          Isi Pokok & Ringkasan Naskah Dinas
                        </span>
                        <div className="p-3.5 bg-white border border-slate-200/70 rounded-xl text-xs text-slate-700 leading-relaxed whitespace-pre-line font-sans shadow-2xs">
                          {suratDetail.ringkasan}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* TABEL VERIFIKATOR & PARAF */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 flex items-center gap-1.5">
                        <Users className="w-4 h-4 text-blue-600" />
                        <span>Daftar Verifikator & Catatan Paraf</span>
                      </h4>
                      <span className="text-xs text-slate-400 font-medium">
                        {suratDetail.verifikator_list.length > 2 ? `${suratDetail.verifikator_list.length - 2} Pemeriksa` : "Tidak ada catatan"}
                      </span>
                    </div>

                    {suratDetail.verifikator_list && suratDetail.verifikator_list.length > 2 ? (
                      <div className="border border-slate-200 rounded-xl overflow-hidden shadow-2xs">
                        <table className="w-full text-left border-collapse text-xs">
                          <thead>
                            <tr className="bg-slate-100/80 border-b border-slate-200 text-[10px] font-bold text-slate-600 uppercase">
                              <th className="py-2.5 px-3 w-12 text-center">Urutan</th>
                              <th className="py-2.5 px-3">Pejabat Verifikator / Jabatan</th>
                              <th className="py-2.5 px-3">Unit Kerja</th>
                              <th className="py-2.5 px-3">Catatan / Arahan</th>
                              <th className="py-2.5 px-3 w-24 text-center">Status</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100 bg-white">
                            {suratDetail.verifikator_list
                              .filter((row) => row[0] && row[0] !== "URUTAN")
                              .map((v, i) => (
                                <tr key={i} className="hover:bg-slate-50/60">
                                  <td className="py-2.5 px-3 text-center font-bold text-slate-400">{v[0]}</td>
                                  <td className="py-2.5 px-3 font-semibold text-slate-900">{v[1]}</td>
                                  <td className="py-2.5 px-3 text-slate-600 text-[11px]">{v[2]}</td>
                                  <td className="py-2.5 px-3 text-slate-700 italic text-[11px]">
                                    {v[3] && v[3] !== "-" ? `"${v[3]}"` : "-"}
                                  </td>
                                  <td className="py-2.5 px-3 text-center">
                                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">
                                      {v[4] || "SETUJU"}
                                    </span>
                                  </td>
                                </tr>
                              ))}
                          </tbody>
                        </table>
                      </div>
                    ) : (
                      <div className="p-4 bg-slate-50 border border-slate-200/60 rounded-xl text-center text-xs text-slate-500">
                        Tidak ada data rincian tabel verifikator untuk naskah ini.
                      </div>
                    )}
                  </div>

                  {/* BERKAS LAMPIRAN TERKAIT */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 flex items-center gap-1.5">
                        <Paperclip className="w-4 h-4 text-sky-700" />
                        <span>Berkas Naskah & Lampiran Resmi</span>
                      </h4>
                      <span className="text-xs text-slate-400 font-medium">
                        {suratDetail.attachments ? `${suratDetail.attachments.length} Berkas Tercatat` : "0 Berkas"}
                      </span>
                    </div>

                    {suratDetail.attachments && suratDetail.attachments.length > 0 ? (
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        {suratDetail.attachments.map((att) => (
                          <div
                            key={att.id}
                            className="p-3.5 bg-slate-50 border border-slate-200 rounded-xl flex items-center justify-between gap-3 hover:bg-slate-100/70 transition-all"
                          >
                            <div className="flex items-center gap-2.5 min-w-0">
                              <span className={cn(
                                "p-2 rounded-lg shrink-0",
                                att.is_main_naskah ? "bg-indigo-100 text-indigo-700" : "bg-blue-100 text-blue-700"
                              )}>
                                <FileText className="w-4 h-4" />
                              </span>
                              <div className="truncate">
                                <div className="font-bold text-slate-900 text-xs truncate flex items-center gap-1.5" title={att.filename}>
                                  <span className="truncate">{att.filename}</span>
                                  {att.is_main_naskah && (
                                    <span className="shrink-0 px-1.5 py-0.2 rounded bg-indigo-50 text-indigo-700 text-[9px] font-bold border border-indigo-200">
                                      Naskah Utama
                                    </span>
                                  )}
                                </div>
                                <div className="text-[11px] text-slate-500 mt-0.5">
                                  {att.exists_on_disk ? `${att.file_size_kb} KB • ${att.file_type.toUpperCase()}` : "Tercatat di SRIKANDI"}
                                </div>
                              </div>
                            </div>

                            {att.exists_on_disk ? (
                              att.is_valid_pdf ? (
                                <a
                                  href={`/api/srikandi/lampiran/${att.id}/download`}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-semibold shrink-0 flex items-center gap-1 shadow-2xs transition-all"
                                  title="Buka Dokumen PDF Resmi di Tab Baru"
                                >
                                  <Eye className="w-3.5 h-3.5" />
                                  <span>Buka PDF</span>
                                </a>
                              ) : (
                                <div className="flex items-center gap-1.5 shrink-0">
                                  <span 
                                    className="text-[10px] font-semibold text-amber-800 bg-amber-50 border border-amber-200/80 px-2 py-0.5 rounded-md" 
                                    title="Berkas berukuran kecil/bukan format PDF valid (kemungkinan tangkapan sesi kedaluwarsa Srikandi). Perlu sinkronisasi ulang."
                                  >
                                    Format Non-PDF
                                  </span>
                                  <a
                                    href={`/api/srikandi/lampiran/${att.id}/download`}
                                    className="p-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold flex items-center justify-center transition-all"
                                    title="Unduh berkas mentah"
                                  >
                                    <Download className="w-3.5 h-3.5" />
                                  </a>
                                </div>
                              )
                            ) : (
                              <div className="shrink-0 text-right">
                                <span className="inline-block px-2 py-0.5 rounded-md text-[10px] font-medium bg-slate-200/70 text-slate-600 border border-slate-300/50" title="Berkas terdaftar di Srikandi namun berkas biner fisiknya belum disinkronkan ke storage lokal">
                                  Belum Diunduh Lokal
                                </span>
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="p-4 bg-slate-50 border border-slate-200/60 rounded-xl text-center text-xs text-slate-500">
                        Naskah ini diterbitkan tanpa berkas lampiran terdata di portal SRIKANDI.
                      </div>
                    )}
                  </div>

                  {/* TAUTAN PORTAL RESMI */}
                  {suratDetail.detail_url && (
                    <div className="pt-2 flex items-center justify-between text-xs text-slate-500 border-t border-slate-100">
                      <span>Tautan Langsung Srikandi:</span>
                      <a
                        href={suratDetail.detail_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-blue-600 hover:underline font-medium"
                      >
                        <span>Buka Halaman di srikandi.arsip.go.id</span>
                        <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    </div>
                  )}
                </>
              ) : null}
            </div>

            {/* Modal Footer */}
            <div className="px-6 py-4 bg-slate-50 border-t border-slate-100 flex items-center justify-between">
              <span className="text-[11px] text-slate-500">
                Disinkronkan otomatis oleh Engine SRIKANDI MCP Hub
              </span>
              <button
                onClick={() => setSelectedSuratId(null)}
                className="px-4 py-2 bg-slate-200 hover:bg-slate-300 text-slate-800 text-xs font-semibold rounded-xl transition-all"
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
