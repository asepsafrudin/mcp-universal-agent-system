import { useState } from 'react';
import { Mail, Search, RefreshCw, ExternalLink, Calendar, Eye, X, Copy, Check, Clock, CheckCircle2, AlertCircle, Edit3, ShieldCheck, Filter, RotateCcw, FileText, Sparkles, Printer } from 'lucide-react';
import { api } from '../lib/api';
import { formatDateID, formatDateTimeID } from '../lib/utils';
import { TableSkeleton } from '../components/TableSkeleton';
import { DisposisiPrintModal } from '../components/DisposisiPrintModal';
import { ScrollableTableCard } from '../components/ScrollableTableCard';
import type { SuratEksternalData } from '../types/surat';
import { useQuery, useQueryClient } from '@tanstack/react-query';

export default function SuratEksternal() {
  const [search, setSearch] = useState('');
  const [inputVal, setInputVal] = useState('');
  const [filterTab, setFilterTab] = useState<'all' | 'verified' | 'unverified'>('all');
  const [selectedSurat, setSelectedSurat] = useState<SuratEksternalData | null>(null);
  const [printPreviewSurat, setPrintPreviewSurat] = useState<SuratEksternalData | null>(null);
  const [copied, setCopied] = useState(false);

  // Manual PUU date picker state
  const [inputTglPUU, setInputTglPUU] = useState('');
  const [isEditingTglPUU, setIsEditingTglPUU] = useState(false);
  const [savingTglPUU, setSavingTglPUU] = useState(false);
  const [saveSuccessMsg, setSaveSuccessMsg] = useState(false);

  const { data: suratList = [], isLoading: loading, refetch } = useQuery<SuratEksternalData[]>({
    queryKey: ['surat-eksternal', ...(search ? [search] : [])],
    queryFn: async () => {
      const params: Record<string, string> = {};
      if (search) params.q = search;
      const res = await api.get('/surat-eksternal', { params });
      return res.data.data || [];
    },
  });

  const queryClient = useQueryClient();

  // When opening a surat in modal, sync the date input
  const handleOpenModal = (surat: SuratEksternalData) => {
    setSelectedSurat(surat);
    setInputTglPUU(surat.tgl_diterima_puu ? surat.tgl_diterima_puu.split('T')[0] : '');
    setIsEditingTglPUU(!surat.is_verified_puu);
    setSaveSuccessMsg(false);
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

  const handleSaveTglPUU = async (tglValue?: string | null) => {
    if (!selectedSurat) return;
    setSavingTglPUU(true);
    const targetTgl = tglValue !== undefined ? tglValue : inputTglPUU;
    try {
      const payload = { tanggal_diterima_puu: targetTgl || null };
      const res = await api.patch(`/surat-eksternal/${selectedSurat.id}/terima-puu`, payload);

      const isVerified = !!targetTgl;
      const updatedSurat: SuratEksternalData = {
        ...selectedSurat,
        tgl_diterima_puu: targetTgl || '',
        is_verified_puu: isVerified,
        verified_at: isVerified ? new Date().toISOString() : ''
      };

      setSelectedSurat(updatedSurat);
      queryClient.refetchQueries({ queryKey: ['surat-eksternal', ...(search ? [search] : [])] });
      setIsEditingTglPUU(false);
      setSaveSuccessMsg(true);
      setTimeout(() => setSaveSuccessMsg(false), 3000);
    } catch (err) {
      console.error('Gagal menyimpan verifikasi tanggal diterima PUU:', err);
      alert('Gagal menyimpan tanggal. Silakan coba lagi.');
    } finally {
      setSavingTglPUU(false);
    }
  };

  // Filter Data
  const verifiedCount = suratList.filter(d => d.is_verified_puu).length;
  const unverifiedCount = suratList.filter(d => !d.is_verified_puu).length;

  const filteredData = suratList.filter((item) => {
    if (filterTab === 'verified') return item.is_verified_puu;
    if (filterTab === 'unverified') return !item.is_verified_puu;
    return true;
  });

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center shadow">
            <Mail size={20} className="text-white" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-800">Surat Masuk Eksternal (ULA)</h1>
            <p className="text-sm text-slate-500">
              Tracking alur distribusi dokumen dari Loket ULA, Disposisi Sekretaris Ditjen, hingga Verifikasi Fisik PUU
            </p>
          </div>
        </div>
      </div>

      {/* Control Bar: Search & Filter Tabs */}
      <div className="flex flex-col md:flex-row gap-3 md:items-center md:justify-between">
        {/* Search Bar */}
        <form onSubmit={handleSearch} className="flex gap-2 items-center flex-1 max-w-md">
          <div className="relative flex-1">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
            <input
              type="text"
              value={inputVal}
              onChange={(e) => setInputVal(e.target.value)}
              placeholder="Cari nomor surat, pengirim, perihal..."
              className="w-full pl-9 pr-4 py-2.5 rounded-xl border border-slate-200 bg-white text-sm text-slate-800 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent shadow-sm"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2.5 rounded-xl bg-blue-600 text-white text-sm font-medium hover:bg-blue-700 transition-colors shadow-sm"
          >
            Cari
          </button>
          {search && (
            <button
              type="button"
              onClick={handleReset}
              className="px-3 py-2.5 rounded-xl border border-slate-200 bg-white text-sm text-slate-600 hover:bg-slate-50 flex items-center gap-1.5 transition-colors"
              aria-label="Muat ulang data surat eksternal"
            >
              <RefreshCw size={14} />
              Reset
            </button>
          )}
        </form>

        {/* Filter Quick Tabs */}
        <div className="flex items-center gap-1 p-1 bg-slate-100/80 rounded-xl border border-slate-200 text-xs font-medium self-start md:self-auto">
          <button
            onClick={() => setFilterTab('all')}
            className={`px-3 py-1.5 rounded-lg transition-all ${filterTab === 'all'
              ? 'bg-white text-slate-800 font-semibold shadow-xs'
              : 'text-slate-500 hover:text-slate-800'
              }`}
          >
            Semua ({suratList.length})
          </button>
          <button
            onClick={() => setFilterTab('verified')}
            className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${filterTab === 'verified'
              ? 'bg-emerald-600 text-white font-semibold shadow-xs'
              : 'text-emerald-700 hover:bg-emerald-50'
              }`}
          >
            <ShieldCheck size={14} />
            Terverifikasi ({verifiedCount})
          </button>
          <button
            onClick={() => setFilterTab('unverified')}
            className={`px-3 py-1.5 rounded-lg transition-all flex items-center gap-1.5 ${filterTab === 'unverified'
              ? 'bg-amber-500 text-white font-semibold shadow-xs'
              : 'text-amber-700 hover:bg-amber-50'
              }`}
          >
            <AlertCircle size={14} />
            Belum Diverifikasi ({unverifiedCount})
          </button>
        </div>
      </div>

      {/* Table */}
      <ScrollableTableCard itemCount={filteredData.length}>
        {loading ? (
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
                <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 min-w-[145px]">Disposisi</th>
                <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 text-center w-16">Attachment</th>
                <th className="px-2 py-2.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500 text-center w-10">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredData.map((row, i) => (
                <tr
                  key={row.id}
                  className="hover:bg-blue-50/40 transition-colors group cursor-pointer"
                  onClick={() => handleOpenModal(row)}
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
                    <code className="text-xs font-mono font-semibold text-blue-700 bg-blue-50 px-1.5 py-0.5 rounded border border-blue-100 whitespace-nowrap">
                      {row.nomor_surat || '-'}
                    </code>
                    <div className="text-[11px] text-slate-500 mt-1 whitespace-nowrap">
                      {formatDateID(row.tanggal_surat)}
                    </div>
                  </td>
                  <td className="px-2 py-2.5 align-top">
                    <div
                      className="text-[13px] text-slate-800 leading-snug line-clamp-3"
                      title={row.perihal}
                    >
                      {row.perihal || '-'}
                    </div>
                  </td>
                  <td className="px-2 py-2.5 align-top">
                    <span className="text-[13px] font-medium text-slate-800 line-clamp-2 leading-snug" title={row.surat_dari}>
                      {row.surat_dari || '-'}
                    </span>
                  </td>
                  <td className="px-2 py-2.5 align-top whitespace-nowrap">
                    {row.is_verified_puu ? (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-300 shadow-2xs">
                        <ShieldCheck size={12} className="text-emerald-600" />
                        <span>Terverifikasi PUU</span>
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-50 text-amber-700 border border-amber-300 animate-pulse">
                        <AlertCircle size={12} className="text-amber-600" />
                        <span>Belum Diverifikasi</span>
                      </span>
                    )}
                  </td>
                  <td className="px-2 py-2.5 text-center" onClick={(e) => e.stopPropagation()}>
                    {row.drive_file_url ? (
                      <a
                        href={row.drive_file_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center justify-center p-1.5 rounded-lg text-blue-600 hover:text-white hover:bg-blue-600 border border-blue-200 transition-colors"
                        title="Buka Berkas Google Drive"
                      >
                        <ExternalLink size={15} />
                      </a>
                    ) : (
                      <span className="text-slate-300">-</span>
                    )}
                  </td>
                  <td className="px-2 py-2.5 text-center" onClick={(e) => e.stopPropagation()}>
                    <button
                      onClick={() => handleOpenModal(row)}
                      className="p-1.5 rounded-lg text-slate-500 hover:text-blue-600 hover:bg-blue-50 transition-colors"
                      title="Lihat Kronologi & Verifikasi Surat"
                    >
                      <Eye size={16} />
                    </button>
                  </td>
                </tr>
              ))}
              {filteredData.length === 0 && (
                <tr>
                  <td colSpan={8} className="py-16 text-center text-slate-500">
                    <Mail size={32} className="mx-auto mb-2 opacity-30" />
                    <p className="text-sm">Tidak ada surat eksternal yang cocok dengan filter saat ini.</p>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        )}
      </ScrollableTableCard>

      {/* Modal Detail Surat Eksternal & Kronologi Alur */}
      {selectedSurat && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fadeIn" role="dialog" aria-modal="true">
          <div className="bg-white border border-slate-200 rounded-2xl shadow-2xl w-full max-w-2xl overflow-hidden flex flex-col max-h-[90vh]">
            {/* Modal Header */}
            <div className="p-5 border-b border-slate-100 flex items-center justify-between bg-slate-50">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white">
                  <Mail size={18} />
                </div>
                <div>
                  <h3 className="font-bold text-slate-800 text-base">Rincian & Kronologi Surat Eksternal</h3>
                  <p className="text-xs text-slate-500 font-mono">{selectedSurat.nomor_surat}</p>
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
              {/* Nomor & Pengirim */}
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <span className="text-xs text-slate-500 block mb-0.5 font-medium">Nomor Surat</span>
                    <div className="flex items-center gap-2">
                      <span className="font-mono font-bold text-blue-700 text-sm">
                        {selectedSurat.nomor_surat || '-'}
                      </span>
                      <button
                        onClick={() => handleCopy(selectedSurat.nomor_surat || '')}
                        className="text-slate-500 hover:text-blue-600 transition-colors p-1"
                        title="Salin Nomor Surat"
                        aria-label="Salin nomor surat eksternal"
                      >
                        {copied ? <Check size={14} className="text-emerald-600" /> : <Copy size={14} />}
                      </button>
                    </div>
                  </div>
                  {selectedSurat.diteruskan_kepada && (
                    <span className="px-3 py-1 rounded-full text-xs font-semibold bg-blue-100 text-blue-800 border border-blue-200">
                      Tujuan: {selectedSurat.diteruskan_kepada}
                    </span>
                  )}
                </div>

                <div className="border-t border-slate-200 pt-2.5">
                  <span className="text-xs text-slate-500 block mb-0.5 font-medium">Dari / Pengirim</span>
                  <p className="text-sm font-semibold text-slate-800">{selectedSurat.surat_dari || '-'}</p>
                </div>
              </div>

              {/* Hal / Perihal Lengkap */}
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-1.5">
                  Hal / Perihal Lengkap
                </span>
                <div className="p-4 rounded-xl bg-blue-50/50 border border-blue-100 text-slate-800 text-sm leading-relaxed font-medium">
                  {selectedSurat.perihal || '-'}
                </div>
              </div>

              {/* Kronologi Distribusi Dokumen (4 Tanggal Terpisah) */}
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-2 flex items-center gap-1.5">
                  <Clock size={14} className="text-blue-600" /> Kronologi Tanggal Surat & Disposisi
                </span>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 p-3.5 rounded-xl bg-slate-50 border border-slate-200">
                  <div className="p-2.5 rounded-lg bg-white border border-slate-200 shadow-2xs">
                    <span className="text-[11px] text-slate-500 block font-medium">1. Tanggal Surat</span>
                    <span className="text-xs font-bold text-slate-800 block mt-0.5">
                      {formatDateID(selectedSurat.tanggal_surat)}
                    </span>
                  </div>

                  <div className="p-2.5 rounded-lg bg-white border border-blue-200 bg-blue-50/30 shadow-2xs">
                    <span className="text-[11px] text-blue-700 block font-medium">2. Tgl Disposisi (Ses)</span>
                    <span className="text-xs font-bold text-blue-900 block mt-0.5">
                      {formatDateID(selectedSurat.tgl_disposisi_ses)}
                    </span>
                  </div>

                  <div className="p-2.5 rounded-lg bg-white border border-emerald-200 bg-emerald-50/30 shadow-2xs">
                    <span className="text-[11px] text-emerald-700 block font-medium">3. Tgl Diterima PUU</span>
                    <span className="text-xs font-bold text-emerald-900 block mt-0.5">
                      {selectedSurat.tgl_diterima_puu ? formatDateID(selectedSurat.tgl_diterima_puu) : '-'}
                    </span>
                  </div>

                  <div className="p-2.5 rounded-lg bg-white border border-indigo-200 bg-indigo-50/30 shadow-2xs">
                    <span className="text-[11px] text-indigo-700 block font-medium">4. Tgl Disposisi PIC PUU</span>
                    <span className="text-xs font-bold text-indigo-900 block mt-0.5">
                      {selectedSurat.tgl_disposisi_puu ? formatDateID(selectedSurat.tgl_disposisi_puu) : '-'}
                    </span>
                  </div>
                </div>
              </div>

              {/* Step 4: Interaktif Verifikasi Tanggal Diterima PUU */}
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-1.5 flex items-center justify-between">
                  <span>4. Verifikasi Penerimaan Fisik di Substansi PUU</span>
                  {selectedSurat.is_verified_puu && (
                    <span className="text-[11px] text-emerald-600 font-medium flex items-center gap-1">
                      <ShieldCheck size={13} /> Terverifikasi
                    </span>
                  )}
                </span>

                {/* Success Message Banner */}
                {saveSuccessMsg && (
                  <div className="mb-2 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium flex items-center gap-2 animate-fadeIn">
                    <CheckCircle2 size={15} className="text-emerald-600 shrink-0" />
                    <span>Status verifikasi tanggal diterima PUU berhasil disimpan!</span>
                  </div>
                )}

                {/* Kondisi: TERVERIFIKASI & tidak sedang diedit -> Mode Verified Card */}
                {selectedSurat.is_verified_puu && !isEditingTglPUU ? (
                  <div className="p-4 rounded-xl bg-emerald-50/70 border border-emerald-300 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-2xs">
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-xl bg-emerald-600 flex items-center justify-center text-white shadow shrink-0">
                        <ShieldCheck size={18} />
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-emerald-800">Telah Diverifikasi Diterima PUU</span>
                          <span className="text-[10px] bg-emerald-200/80 text-emerald-900 px-1.5 py-0.5 rounded font-medium">Valid</span>
                        </div>
                        <span className="text-sm font-bold text-emerald-900 block">
                          {formatDateID(selectedSurat.tgl_diterima_puu)}
                        </span>
                        {selectedSurat.verified_at && (
                          <span className="text-[11px] text-emerald-700/80 block mt-0.5">
                            Diverifikasi pada: {formatDateTimeID(selectedSurat.verified_at)}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <button
                        type="button"
                        onClick={() => setPrintPreviewSurat(selectedSurat)}
                        className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-colors shadow-2xs"
                        title="Pratinjau & Cetak Lembar Disposisi (A5)"
                      >
                        <Printer size={13} /> Cetak Disposisi
                      </button>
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
                        title="Batalkan Verifikasi (Reset ke Belum Terverifikasi)"
                      >
                        <RotateCcw size={14} />
                      </button>
                    </div>
                  </div>
                ) : (
                  /* Kondisi: BELUM DIVERIFIKASI atau SEDANG DIEDIT -> Form Verifikasi */
                  <div className="p-4 rounded-xl bg-amber-50/80 border border-amber-300 shadow-sm space-y-3">
                    <div className="flex items-start gap-2.5">
                      <AlertCircle size={18} className="text-amber-600 shrink-0 mt-0.5" />
                      <div>
                        <h4 className="text-xs font-bold text-amber-900">Perhatian: Input & Verifikasi Tanggal Diterima PUU</h4>
                        <p className="text-[11px] text-amber-700 mt-0.5">
                          Tentukan tanggal saat fisik dokumen tiba di meja staf PUU untuk mengubah status menjadi <strong>Terverifikasi</strong>.
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 pt-1">
                      <input
                        type="date"
                        value={inputTglPUU}
                        onChange={(e) => setInputTglPUU(e.target.value)}
                        className="flex-1 px-3 py-2 rounded-lg border border-amber-300 bg-white text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-blue-500 shadow-2xs font-medium"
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
                      {selectedSurat.is_verified_puu && (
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

              {/* Category 2: Substansi & Analisis Yuridis AI */}
              <div className="space-y-1.5">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                  <Sparkles size={14} className="text-emerald-600" />
                  Substansi & Analisis Yuridis AI
                </span>
                <div className="p-4 rounded-xl bg-emerald-50/50 border border-emerald-200">
                  {selectedSurat.ai_summary_points ? (
                    <div className="text-sm leading-relaxed whitespace-pre-wrap">
                      {selectedSurat.ai_summary_points}
                    </div>
                  ) : (
                    <span className="text-slate-500 italic text-xs">
                      Dokumen sedang dalam antrean pemrosesan AI / OCR...
                    </span>
                  )}
                </div>
              </div>

              {/* Tautan Berkas */}
              {selectedSurat.drive_file_url && (
                <div>
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-1.5">
                    Berkas Digital
                  </span>
                  <a
                    href={selectedSurat.drive_file_url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center justify-between p-3.5 rounded-xl border border-blue-200 bg-blue-50/40 hover:bg-blue-100/60 text-blue-700 font-medium text-sm transition-colors"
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

      <DisposisiPrintModal
        previewUrl={
          printPreviewSurat
            ? `/api/surat-eksternal/${printPreviewSurat.id}/disposisi/preview-pdf`
            : null
        }
        downloadUrl={
          printPreviewSurat
            ? `/api/surat-eksternal/${printPreviewSurat.id}/disposisi/download`
            : undefined
        }
        subtitle={
          printPreviewSurat
            ? `${printPreviewSurat.nomor_surat || '-'} • ${printPreviewSurat.surat_dari || '-'}`
            : undefined
        }
        onClose={() => setPrintPreviewSurat(null)}
      />
    </div>
  );
}
