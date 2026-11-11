import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { 
  FileText, 
  Search, 
  RefreshCw, 
  ExternalLink, 
  Eye, 
  X, 
  Copy, 
  Check, 
  Clock, 
  CheckCircle2, 
  AlertCircle, 
  Edit3, 
  ShieldCheck, 
  RotateCcw, 
  UserCheck, 
  Tag, 
  Building2,
  Calendar,
  Layers,
  MessageSquare
} from 'lucide-react';
import { api } from '../lib/api';
import { formatDateID, formatDateTimeID } from '../lib/utils';
import { TableSkeleton } from '../components/TableSkeleton';
import type { SuratInternalData } from '../types/surat';

const STATUS_OPTIONS = [
  'Proses di Substansi PUU',
  'Selesai / Siap Dikirim',
  'Proses Koreksi / Paraf',
  'Belum Diproses',
];

export default function SuratInternal() {
  const [search, setSearch] = useState('');
  const [inputVal, setInputVal] = useState('');
  const [filterTab, setFilterTab] = useState<'all' | 'verified' | 'unverified'>('all');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [selectedSurat, setSelectedSurat] = useState<SuratInternalData | null>(null);
  const [copied, setCopied] = useState(false);

  // TanStack Query for data fetching — eliminates layout shift on navigation
  const { data: suratList = [], isLoading: loading, refetch } = useQuery<SuratInternalData[]>({
    queryKey: ['surat-internal', ...(search ? [search] : [])],
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (search) params.q = search;
      const res = await api.get('/surat-internal', { params });
      return res.data.data || [];
    },
  });

  // Modal editing states
  const [inputTglPUU, setInputTglPUU] = useState('');
  const [isEditingTglPUU, setIsEditingTglPUU] = useState(false);
  const [savingTglPUU, setSavingTglPUU] = useState(false);
  
  // Status & notes edit states
  const [selectedStatus, setSelectedStatus] = useState('');
  const [inputCatatan, setInputCatatan] = useState('');
  const [savingDetail, setSavingDetail] = useState(false);
  const [saveSuccessMsg, setSaveSuccessMsg] = useState<string | null>(null);

  const queryClient = useQueryClient();

  // When opening a surat in modal, sync states
  const handleOpenModal = (surat: SuratInternalData) => {
    setSelectedSurat(surat);
    const hasTgl = !!surat.tanggal_diterima_puu;
    setInputTglPUU(surat.tanggal_diterima_puu ? surat.tanggal_diterima_puu.split('T')[0] : '');
    setIsEditingTglPUU(!hasTgl);
    setSelectedStatus(surat.status_pengiriman || 'Proses di Substansi PUU');
    setInputCatatan(surat.catatan || '');
    setSaveSuccessMsg(null);
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setSearch(inputVal);
    refetch();
  };

  const handleReset = () => {
    setInputVal('');
    setSearch('');
    refetch();
  };

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const showNotification = (msg: string) => {
    setSaveSuccessMsg(msg);
    setTimeout(() => setSaveSuccessMsg(null), 3500);
  };

  // Save Tanggal Diterima PUU
  const handleSaveTglPUU = async (tglValue?: string | null) => {
    if (!selectedSurat) return;
    setSavingTglPUU(true);
    const targetTgl = tglValue !== undefined ? tglValue : inputTglPUU;
    try {
      const payload = { tanggal_diterima_puu: targetTgl || null };
      await api.patch(`/surat-internal/${selectedSurat.id}/terima-puu`, payload);
      
      const updatedSurat: SuratInternalData = { 
        ...selectedSurat, 
        tanggal_diterima_puu: targetTgl || undefined,
        updated_at: new Date().toISOString()
      };
      
      setSelectedSurat(updatedSurat);
      queryClient.refetchQueries({ queryKey: ['surat-internal', ...(search ? [search] : [])] });
      setIsEditingTglPUU(false);
      showNotification('Tanggal fisik diterima PUU berhasil diperbarui!');
    } catch (err) {
      console.error('Gagal menyimpan verifikasi tanggal diterima PUU:', err);
      alert('Gagal menyimpan tanggal. Silakan coba lagi.');
    } finally {
      setSavingTglPUU(false);
    }
  };

  // Save Detail Updates (Status & Catatan)
  const handleSaveDetail = async () => {
    if (!selectedSurat) return;
    setSavingDetail(true);
    try {
      const payload = {
        status_pengiriman: selectedStatus || null,
        catatan: inputCatatan || null,
      };

      const res = await api.patch(`/surat-internal/${selectedSurat.id}/update`, payload);
      const updatedData = res.data.data || {
        ...selectedSurat,
        ...payload
      };

      setSelectedSurat(updatedData);
      queryClient.refetchQueries({ queryKey: ['surat-internal', ...(search ? [search] : [])] });
      showNotification('Perubahan Status dan Catatan berhasil disimpan!');
    } catch (err) {
      console.error('Gagal menyimpan pembaruan detail surat internal:', err);
      alert('Gagal menyimpan data tindak lanjut. Silakan coba lagi.');
    } finally {
      setSavingDetail(false);
    }
  };

  // Filter Counts
  const verifiedCount = suratList.filter(d => !!d.tanggal_diterima_puu).length;
  const unverifiedCount = suratList.filter(d => !d.tanggal_diterima_puu).length;

  const filteredData = suratList.filter((item) => {
    // Tab filter
    if (filterTab === 'verified' && !item.tanggal_diterima_puu) return false;
    if (filterTab === 'unverified' && !!item.tanggal_diterima_puu) return false;
    
    // Status filter
    if (statusFilter !== 'all' && item.status_pengiriman !== statusFilter) return false;

    return true;
  });

  const getStatusBadgeStyle = (status?: string) => {
    if (!status) return 'bg-slate-100 text-slate-600 border-slate-200';
    switch (status.toLowerCase()) {
      case 'selesai / siap dikirim':
      case 'selesai':
        return 'bg-emerald-50 text-emerald-700 border-emerald-200';
      case 'proses di substansi puu':
      case 'proses':
        return 'bg-blue-50 text-blue-700 border-blue-200';
      case 'proses koreksi / paraf':
        return 'bg-purple-50 text-purple-700 border-purple-200';
      default:
        return 'bg-amber-50 text-amber-700 border-amber-200';
    }
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-indigo-600 flex items-center justify-center shadow">
            <FileText size={20} className="text-white" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-800">Surat Masuk Internal (Nota Dinas)</h1>
            <p className="text-sm text-slate-500">
              Tracking alur distribusi Nota Dinas antar Unit Kerja Ditjen Bangda, Agenda PUU, Verifikasi Penerimaan, dan Penugasan Staf
            </p>
          </div>
        </div>
      </div>

      {/* Control Bar: Search & Filter Tabs */}
      <div className="flex flex-col md:flex-row gap-3 md:items-center md:justify-between flex-wrap">
        {/* Search Bar */}
        <form onSubmit={handleSearch} className="flex gap-2 items-center flex-1 max-w-md">
          <div className="relative flex-1">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={inputVal}
              onChange={(e) => setInputVal(e.target.value)}
              placeholder="Cari nomor ND, unit pengirim, hal, agenda, PIC..."
              className="w-full pl-9 pr-4 py-2.5 rounded-xl border border-slate-200 bg-white text-sm text-slate-800 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent shadow-sm"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 transition-colors shadow-sm"
          >
            Cari
          </button>
          {search && (
            <button
              type="button"
              onClick={handleReset}
              className="px-3 py-2.5 rounded-xl border border-slate-200 bg-white text-sm text-slate-600 hover:bg-slate-50 flex items-center gap-1.5 transition-colors"
              aria-label="Muat ulang data nota dinas"
            >
              <RefreshCw size={14} />
              Reset
            </button>
          )}
        </form>

        {/* Filter Quick Tabs & Status Selector */}
        <div className="flex items-center gap-2 flex-wrap">
          {/* Status Dropdown */}
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs font-medium text-slate-700 shadow-2xs focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="all">Semua Status Proses</option>
            {STATUS_OPTIONS.map((st) => (
              <option key={st} value={st}>{st}</option>
            ))}
          </select>

          {/* Quick Verification Tabs */}
          <div className="flex items-center gap-1 p-1 bg-slate-100/80 rounded-xl border border-slate-200 text-xs font-medium self-start md:self-auto">
            <button
              onClick={() => setFilterTab('all')}
              className={`px-3 py-1.5 rounded-lg transition-all ${
                filterTab === 'all'
                  ? 'bg-white text-slate-800 font-semibold shadow-xs'
                  : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              Semua ({suratList.length})
            </button>
            <button
              onClick={() => setFilterTab('verified')}
              className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${
                filterTab === 'verified'
                  ? 'bg-emerald-600 text-white font-semibold shadow-xs'
                  : 'text-emerald-700 hover:bg-emerald-50'
              }`}
            >
              <ShieldCheck size={14} />
              Diterima PUU ({verifiedCount})
            </button>
            <button
              onClick={() => setFilterTab('unverified')}
              className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${
                filterTab === 'unverified'
                  ? 'bg-amber-500 text-white font-semibold shadow-xs'
                  : 'text-amber-700 hover:bg-amber-50'
              }`}
            >
              <AlertCircle size={14} />
              Belum Diterima ({unverifiedCount})
            </button>
          </div>
        </div>
      </div>

      {/* Table Card */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          {loading ? (
            <TableSkeleton rows={6} cols={9} />
          ) : (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200">
                  <th className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500 w-10 text-center">#</th>
                  <th className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500 min-w-[170px]">Unit Pengirim</th>
                  <th className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500 min-w-[320px]">Hal / Perihal</th>
                  <th className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500 w-28 text-center">Agenda PUU</th>
                  <th className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500 min-w-[140px] text-center">Diterima PUU</th>
                  <th className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500 min-w-[160px]">PIC Tim PUU</th>
                  <th className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500 min-w-[140px] text-center">Status</th>
                  <th className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500 text-center w-16">Berkas</th>
                  <th className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500 text-center w-14">Aksi</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredData.map((row, i) => (
                  <tr
                    key={row.id}
                    className="hover:bg-indigo-50/40 transition-colors group cursor-pointer"
                    onClick={() => handleOpenModal(row)}
                  >
                    <td className="p-3.5 text-xs font-mono text-slate-600 text-center">{i + 1}</td>
                    <td className="p-3.5">
                      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-800 border border-slate-200">
                        <Building2 size={13} className="text-indigo-600 shrink-0" />
                        <span className="truncate max-w-[150px]" title={row.dari_full || row.dari}>
                          {row.dari || '-'}
                        </span>
                      </span>
                    </td>
                    <td className="p-3.5">
                      <div
                        className="text-sm font-medium text-slate-800 leading-relaxed line-clamp-3 group-hover:text-indigo-900 transition-colors"
                        title={row.hal}
                      >
                        {row.hal || '-'}
                      </div>
                    </td>
                    <td className="p-3.5 text-center whitespace-nowrap">
                      {row.agenda_puu ? (
                        <span className="px-2.5 py-1 rounded-md text-xs font-mono font-bold bg-blue-50 text-blue-700 border border-blue-200 shadow-2xs">
                          {row.agenda_puu}
                        </span>
                      ) : (
                        <span className="text-xs text-slate-300">-</span>
                      )}
                    </td>
                    <td className="p-3.5 text-center whitespace-nowrap">
                      {row.tanggal_diterima_puu ? (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-300 shadow-2xs">
                          <ShieldCheck size={13} className="text-emerald-600" />
                          <span>{formatDateID(row.tanggal_diterima_puu)}</span>
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium bg-amber-50 text-amber-700 border border-amber-300 animate-pulse">
                          <AlertCircle size={12} className="text-amber-600" />
                          <span>Belum Diterima</span>
                        </span>
                      )}
                    </td>
                    <td className="p-3.5">
                      {row.ketua_tim?.length || row.anggota_tim?.length ? (
                        <div className="flex flex-col gap-1 min-w-[170px] max-w-[220px]">
                          {/* Baris 1: Ketua Tim */}
                          {row.ketua_tim && row.ketua_tim.length > 0 && (
                            <div className="flex items-center gap-1.5 text-xs text-slate-800 truncate" title={`Ketua Tim: ${row.ketua_tim.join(', ')}`}>
                              <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-200 shrink-0">
                                Ketua
                              </span>
                              <span className="truncate font-medium">{row.ketua_tim.join(', ')}</span>
                            </div>
                          )}
                          {/* Baris 2: Anggota Tim */}
                          {row.anggota_tim && row.anggota_tim.length > 0 && (
                            <div className="flex items-center gap-1.5 text-xs text-slate-600 truncate" title={`Anggota Tim: ${row.anggota_tim.join(', ')}`}>
                              <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold bg-slate-100 text-slate-600 border border-slate-200 shrink-0">
                                Staf
                              </span>
                              <span className="truncate">{row.anggota_tim.join(', ')}</span>
                            </div>
                          )}
                        </div>
                      ) : row.pic_name ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium bg-slate-50 text-slate-800 border border-slate-200 shadow-2xs">
                          <UserCheck size={13} className="text-indigo-600 shrink-0" />
                          <span className="truncate max-w-[190px]" title={row.pic_name}>{row.pic_name}</span>
                        </span>
                      ) : (
                        <span className="text-xs text-slate-500 italic">Belum ada</span>
                      )}
                    </td>
                    <td className="p-3.5 text-center whitespace-nowrap">
                      <span className={`inline-block px-2.5 py-1 rounded-full text-[11px] font-semibold border shadow-2xs ${getStatusBadgeStyle(row.status_pengiriman)}`}>
                        {row.status_pengiriman || 'Belum Diproses'}
                      </span>
                    </td>
                    <td className="p-3.5 text-center" onClick={(e) => e.stopPropagation()}>
                      {row.drive_file_url ? (
                        <a
                          href={row.drive_file_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center justify-center p-1.5 rounded-lg text-indigo-600 hover:text-white hover:bg-indigo-600 border border-indigo-200 transition-colors shadow-2xs"
                          title="Buka Berkas Google Drive"
                        >
                          <ExternalLink size={14} />
                        </a>
                      ) : (
                        <span className="text-slate-300">-</span>
                      )}
                    </td>
                    <td className="p-3.5 text-center" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => handleOpenModal(row)}
                        className="p-1.5 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"
                        title="Lihat Detail & Tracking Nota Dinas"
                      >
                        <Eye size={16} />
                      </button>
                    </td>
                  </tr>
                ))}
                {filteredData.length === 0 && (
                  <tr>
                    <td colSpan={9} className="py-16 text-center text-slate-500">
                      <FileText size={32} className="mx-auto mb-2 opacity-30" />
                      <p className="text-sm">Tidak ada nota dinas internal yang cocok dengan filter saat ini.</p>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Modal Detail Surat Internal & Tracking */}
      {selectedSurat && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fadeIn" role="dialog" aria-modal="true">
          <div className="bg-white border border-slate-200 rounded-2xl shadow-2xl w-full max-w-2xl overflow-hidden flex flex-col max-h-[90vh]">
            {/* Modal Header */}
            <div className="p-5 border-b border-slate-100 flex items-center justify-between bg-slate-50">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white">
                  <FileText size={18} />
                </div>
                <div>
                  <h3 className="font-bold text-slate-800 text-base">Rincian & Tracking Nota Dinas Internal</h3>
                  <p className="text-xs text-slate-500 font-mono">{selectedSurat.nomor_nd}</p>
                </div>
              </div>
              <button
                onClick={() => setSelectedSurat(null)}
                className="p-1.5 rounded-lg text-slate-500 hover:text-slate-700 hover:bg-slate-200/60 transition-colors"
                aria-label="Tutup jendela detail"
              >
                <X size={18} />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 space-y-5 overflow-y-auto">
              {/* Notification Banner */}
              {saveSuccessMsg && (
                <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium flex items-center gap-2 animate-fadeIn">
                  <CheckCircle2 size={15} className="text-emerald-600 shrink-0" />
                  <span>{saveSuccessMsg}</span>
                </div>
              )}

              {/* Nomor & Unit Pengirim */}
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-3">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div>
                    <span className="text-xs text-slate-500 block mb-0.5 font-medium">Nomor Nota Dinas</span>
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-bold text-indigo-700 text-sm">
                        {selectedSurat.nomor_nd || '-'}
                      </span>
                      <button
                        onClick={() => handleCopy(selectedSurat.nomor_nd || '')}
                        className="text-slate-500 hover:text-indigo-600 transition-colors p-1"
                        title="Salin Nomor ND"
                        aria-label="Salin nomor nota dinas"
                      >
                        {copied ? <Check size={14} className="text-emerald-600" /> : <Copy size={14} />}
                      </button>
                    </div>
                  </div>
                  {selectedSurat.agenda_puu && (
                    <span className="px-3 py-1 rounded-full text-xs font-mono font-bold bg-blue-100 text-blue-800 border border-blue-200">
                      Agenda PUU: {selectedSurat.agenda_puu}
                    </span>
                  )}
                </div>

                <div className="border-t border-slate-200 pt-2.5 flex items-center justify-between gap-2 flex-wrap">
                  <div>
                    <span className="text-xs text-slate-500 block mb-0.5 font-medium">Unit Kerja Pengirim</span>
                    <p className="text-sm font-semibold text-slate-800">
                      {selectedSurat.dari || '-'} {selectedSurat.dari_full ? `(${selectedSurat.dari_full})` : ''}
                    </p>
                  </div>
                  {selectedSurat.diteruskan_kepada && (
                    <span className="px-2.5 py-1 rounded-md text-xs font-medium bg-slate-200 text-slate-700">
                      Tujuan: {selectedSurat.diteruskan_kepada}
                    </span>
                  )}
                </div>
              </div>

              {/* Hal / Perihal */}
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-1.5">
                  Hal / Perihal Lengkap
                </span>
                <div className="p-4 rounded-xl bg-indigo-50/40 border border-indigo-100 text-slate-800 text-sm leading-relaxed font-medium">
                  {selectedSurat.hal || '-'}
                </div>
              </div>

              {/* Kronologi Alur Nota Dinas (3 Steps) */}
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-2 flex items-center gap-1.5">
                  <Clock size={14} className="text-indigo-600" /> Kronologi Distribusi Dokumen
                </span>
                <div className="grid grid-cols-3 gap-2.5 p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  {/* Step 1: Tanggal Surat */}
                  <div className="p-2.5 rounded-lg bg-white border border-slate-200 shadow-2xs">
                    <span className="text-[11px] text-slate-500 block font-medium">1. Tanggal ND</span>
                    <span className="text-xs font-bold text-slate-700 block mt-0.5">
                      {formatDateID(selectedSurat.tanggal_surat)}
                    </span>
                  </div>

                  {/* Step 2: No Agenda Dispo */}
                  <div className="p-2.5 rounded-lg bg-white border border-slate-200 shadow-2xs">
                    <span className="text-[11px] text-slate-500 block font-medium">2. Agenda Dispo Unit</span>
                    <span className="text-xs font-bold text-slate-700 block mt-0.5 truncate" title={selectedSurat.no_agenda_dispo}>
                      {selectedSurat.no_agenda_dispo || '-'}
                    </span>
                  </div>

                  {/* Step 3: Agenda PUU */}
                  <div className="p-2.5 rounded-lg bg-white border border-indigo-200 bg-indigo-50/30 shadow-2xs">
                    <span className="text-[11px] text-indigo-600 block font-medium">3. Agenda PUU</span>
                    <span className="text-xs font-bold text-indigo-900 block mt-0.5">
                      {selectedSurat.agenda_puu || 'Belum Terbit'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Step 4: Interaktif Verifikasi Tanggal Diterima PUU */}
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-1.5 flex items-center justify-between">
                  <span>Penerimaan Fisik di Substansi PUU</span>
                  {selectedSurat.tanggal_diterima_puu && (
                    <span className="text-[11px] text-emerald-600 font-medium flex items-center gap-1">
                      <ShieldCheck size={13} /> Terverifikasi
                    </span>
                  )}
                </span>

                {/* Condition: SUDAH DITERIMA & tidak sedang diedit -> Mode Verified Card */}
                {selectedSurat.tanggal_diterima_puu && !isEditingTglPUU ? (
                  <div className="p-4 rounded-xl bg-emerald-50/70 border border-emerald-300 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-2xs">
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-xl bg-emerald-600 flex items-center justify-center text-white shadow shrink-0">
                        <ShieldCheck size={18} />
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-emerald-800">Fisik Diterima di PUU</span>
                          <span className="text-[10px] bg-emerald-200/80 text-emerald-900 px-1.5 py-0.5 rounded font-medium">Valid</span>
                        </div>
                        <span className="text-sm font-bold text-emerald-900 block">
                          {formatDateID(selectedSurat.tanggal_diterima_puu)}
                        </span>
                        {selectedSurat.updated_at && (
                          <span className="text-[11px] text-emerald-700/80 block mt-0.5">
                            Update terakhir: {formatDateTimeID(selectedSurat.updated_at)}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <a
                        href={`/api/disposisi/download/${selectedSurat.unique_id}`}
                        className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-colors shadow-2xs"
                        title="Unduh / Cetak Lembar Disposisi (.docx)"
                      >
                        <FileText size={13} /> Cetak Disposisi
                      </a>
                      <button
                        onClick={() => setIsEditingTglPUU(true)}
                        className="px-3 py-1.5 bg-white hover:bg-emerald-100 text-emerald-800 border border-emerald-300 rounded-lg text-xs font-medium flex items-center gap-1.5 transition-colors shadow-2xs"
                      >
                        <Edit3 size={13} /> Ubah
                      </button>
                      <button
                        onClick={() => handleSaveTglPUU(null)}
                        disabled={savingTglPUU}
                        className="p-1.5 text-slate-500 hover:text-rose-600 hover:bg-rose-50 rounded-lg text-xs transition-colors"
                        title="Reset Tanggal Penerimaan"
                      >
                        <RotateCcw size={14} />
                      </button>
                    </div>
                  </div>
                ) : (
                  /* Condition: BELUM DITERIMA atau SEDANG DIEDIT -> Form Input */
                  <div className="p-4 rounded-xl bg-amber-50/80 border border-amber-300 shadow-sm space-y-3">
                    <div className="flex items-start gap-2.5">
                      <AlertCircle size={18} className="text-amber-600 shrink-0 mt-0.5" />
                      <div>
                        <h4 className="text-xs font-bold text-amber-900">Verifikasi Tanggal Fisik Diterima di PUU</h4>
                        <p className="text-[11px] text-amber-700 mt-0.5">
                          Tentukan tanggal saat fisik dokumen tiba di meja staf PUU untuk menandai status telah diterima fisik.
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 pt-1">
                      <input
                        type="date"
                        value={inputTglPUU}
                        onChange={(e) => setInputTglPUU(e.target.value)}
                        className="flex-1 px-3 py-2 rounded-lg border border-amber-300 bg-white text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 shadow-2xs font-medium"
                      />
                      <button
                        onClick={() => handleSaveTglPUU()}
                        disabled={savingTglPUU || !inputTglPUU}
                        className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 disabled:bg-slate-300 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-colors shadow-sm"
                      >
                        {savingTglPUU ? (
                          <><RefreshCw size={13} className="animate-spin" /> Menyimpan...</>
                        ) : (
                          <><ShieldCheck size={14} /> Verifikasi & Simpan</>
                        )}
                      </button>
                      {selectedSurat.tanggal_diterima_puu && (
                        <button
                          onClick={() => setIsEditingTglPUU(false)}
                          className="px-3 py-2 bg-white hover:bg-slate-100 text-slate-600 border border-slate-300 rounded-lg text-xs font-medium transition-colors"
                        >
                          Batal
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>

              {/* Step 5: Status Proses & Catatan Tindak Lanjut */}
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-600 flex items-center gap-1.5">
                    <UserCheck size={15} className="text-indigo-600" /> Informasi Disposisi & Status Proses
                  </span>
                  {selectedSurat.unique_id && (
                    <a
                      href={`/disposisi?q=${encodeURIComponent(selectedSurat.agenda_puu || selectedSurat.nomor_nd || '')}`}
                      className="text-xs text-indigo-600 hover:text-indigo-800 font-medium flex items-center gap-1 transition-colors"
                      title="Buka Lembar Disposisi Terkait"
                    >
                      <span>Buka Lembar Disposisi</span>
                      <ExternalLink size={12} />
                    </a>
                  )}
                </div>

                {/* Info Card: Penerima Disposisi (Ketua Tim & Anggota) dari Lembar Disposisi */}
                <div className="p-3.5 rounded-xl bg-white border border-slate-200 shadow-2xs space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] text-slate-500 font-semibold uppercase tracking-wider flex items-center gap-1.5">
                      <UserCheck size={13} className="text-indigo-600" /> Penerima Disposisi PUU
                    </span>
                    {selectedSurat.status_disposisi && (
                      <span className="text-[10px] px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 font-semibold">
                        Status Disposisi: {selectedSurat.status_disposisi}
                      </span>
                    )}
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                    <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                      <span className="text-[10px] text-slate-600 block font-medium">Ketua Tim</span>
                      <span className="font-semibold text-slate-800 block mt-0.5">
                        {selectedSurat.ketua_tim && selectedSurat.ketua_tim.length > 0
                          ? selectedSurat.ketua_tim.join(', ')
                          : '-'}
                      </span>
                    </div>
                    <div className="p-2 rounded-lg bg-slate-50 border border-slate-200">
                      <span className="text-[10px] text-slate-600 block font-medium">Anggota Tim / Staf</span>
                      <span className="font-semibold text-slate-800 block mt-0.5">
                        {selectedSurat.anggota_tim && selectedSurat.anggota_tim.length > 0
                          ? selectedSurat.anggota_tim.join(', ')
                          : '-'}
                      </span>
                    </div>
                  </div>

                  {!selectedSurat.ketua_tim?.length && !selectedSurat.anggota_tim?.length && !selectedSurat.pic_name && (
                    <p className="text-[11px] text-slate-600 italic">
                      Belum ada penerima disposisi yang ditugaskan di Lembar Disposisi.
                    </p>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  {/* Status Pengiriman / Proses */}
                  <div>
                    <label className="text-xs text-slate-500 block mb-1 font-medium">
                      Status Proses / Pengiriman
                    </label>
                    <select
                      value={selectedStatus}
                      onChange={(e) => setSelectedStatus(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    >
                      {STATUS_OPTIONS.map((st) => (
                        <option key={st} value={st}>{st}</option>
                      ))}
                    </select>
                  </div>

                  {/* Catatan Tindak Lanjut */}
                  <div>
                    <label className="text-xs text-slate-500 block mb-1 font-medium flex items-center gap-1">
                      <MessageSquare size={12} /> Catatan Tindak Lanjut
                    </label>
                    <input
                      type="text"
                      value={inputCatatan}
                      onChange={(e) => setInputCatatan(e.target.value)}
                      placeholder="Tambahkan catatan atau arahan..."
                      className="w-full px-3 py-2 rounded-lg border border-slate-200 bg-white text-xs text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                </div>

                <div className="flex justify-end pt-1">
                  <button
                    onClick={handleSaveDetail}
                    disabled={savingDetail}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 disabled:bg-slate-300 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-colors shadow-2xs"
                  >
                    {savingDetail ? (
                      <><RefreshCw size={13} className="animate-spin" /> Menyimpan...</>
                    ) : (
                      <><Check size={14} /> Simpan Status & Catatan</>
                    )}
                  </button>
                </div>
              </div>

              {/* Tautan Berkas Digital */}
              {selectedSurat.drive_file_url && (
                <div>
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-1.5">
                    Berkas Digital
                  </span>
                  <a
                    href={selectedSurat.drive_file_url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center justify-between p-3.5 rounded-xl border border-indigo-200 bg-indigo-50/40 hover:bg-indigo-100/60 text-indigo-700 font-medium text-sm transition-colors"
                  >
                    <span>Buka Dokumen di Google Drive</span>
                    <ExternalLink size={16} />
                  </a>
                </div>
              )}
            </div>

            {/* Modal Footer */}
            <div className="p-4 border-t border-slate-100 bg-slate-50 flex justify-end">
              <button
                onClick={() => setSelectedSurat(null)}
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
