import { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { Search, FileText, RefreshCw, Eye, X, Copy, Check, Calendar, Tag, Milestone } from 'lucide-react';

const API_BASE_URL = '';

interface PosisiStep {
  unit: string;
  unit_label: string;
  aksi: string;
  aksi_label: string;
  tanggal: string;
  label: string;
}

interface SuratKeluarPUU {
  doc_id: string;
  nomor_surat: string;
  nomor_nd: string;
  hal_sheet: string;
  hal_ocr?: string;
  signer_name: string;
  tanggal: string;
  kode: string;
  unit_nd: string;
  status_pengiriman?: string;
  is_selesai: boolean;
  posisi_raw?: string;
  posisi_summary?: string;
  posisi_full?: string;
  posisi_steps?: PosisiStep[];
}

function isPUUSuffix(nomor: string): boolean {
  if (!nomor) return false;
  return /\/PUU\s*$|\.PUU\s*$/i.test(nomor.trim());
}

function StatusBadge({ status }: { status?: string }) {
  if (!status || status === '-') {
    return (
      <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-200">
        Dalam Proses
      </span>
    );
  }
  if (/selesai|final|dikirim|ditandatangani/i.test(status)) {
    return (
      <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-300">
        {status}
      </span>
    );
  }
  return (
    <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-blue-100 text-blue-800 border border-blue-200">
      {status}
    </span>
  );
}

export default function SuratKeluarPUU() {
  const [data, setData] = useState<SuratKeluarPUU[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [inputVal, setInputVal] = useState('');
  const [selectedSurat, setSelectedSurat] = useState<SuratKeluarPUU | null>(null);
  const [copied, setCopied] = useState(false);

  const fetchData = useCallback((q?: string) => {
    setLoading(true);
    const params: Record<string, string> = {};
    if (q) params.q = q;
    axios
      .get(`${API_BASE_URL}/api/arsip/surat-keluar-puu`, { params })
      .then((res) => {
        const raw: SuratKeluarPUU[] = res.data.data || [];
        const filtered = raw.filter((row) => isPUUSuffix(row.nomor_surat || row.nomor_nd || ''));
        setData(filtered);
      })
      .catch((err) => console.error(err))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setSearch(inputVal);
    fetchData(inputVal || undefined);
  };

  const handleReset = () => {
    setInputVal('');
    setSearch('');
    fetchData();
  };

  const handleCopy = (text: string) => {
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="p-6 space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center shadow">
          <FileText size={20} className="text-white" />
        </div>
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Surat Keluar PUU</h1>
          <p className="text-sm text-slate-500">
            Surat yang diterbitkan oleh Substansi Perundang-Undangan — kode nomor berakhiran <strong>/PUU</strong>
          </p>
        </div>
      </div>

      {/* Search Bar */}
      <form onSubmit={handleSearch} className="flex gap-2 items-center">
        <div className="relative flex-1 max-w-md">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={inputVal}
            onChange={(e) => setInputVal(e.target.value)}
            placeholder="Cari nomor surat, hal, tujuan..."
            className="w-full pl-9 pr-4 py-2.5 rounded-xl border border-slate-200 bg-white text-sm text-slate-800 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent shadow-sm"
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
          >
            <RefreshCw size={14} />
            Reset
          </button>
        )}
      </form>

      {/* Stat Badge */}
      {!loading && (
        <div className="flex items-center gap-2 text-sm text-slate-500">
          <span className="font-semibold text-slate-700">{data.length}</span> surat keluar PUU ditemukan
          {search && <span className="text-blue-600">· filter: "{search}"</span>}
        </div>
      )}

      {/* Table */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          {loading ? (
            <div className="flex items-center justify-center py-16 text-slate-400 gap-2">
              <RefreshCw size={18} className="animate-spin" />
              <span>Memuat data surat keluar PUU...</span>
            </div>
          ) : (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-50 border-b border-slate-200">
                  <th className="p-3 text-xs font-semibold uppercase tracking-wide text-slate-500 w-8">#</th>
                  <th className="p-3 text-xs font-semibold uppercase tracking-wide text-slate-500 min-w-[170px]">Nomor Surat</th>
                  <th className="p-3 text-xs font-semibold uppercase tracking-wide text-slate-500 min-w-[280px]">Hal / Perihal</th>
                  <th className="p-3 text-xs font-semibold uppercase tracking-wide text-slate-500 min-w-[200px]">Alur / Posisi</th>
                  <th className="p-3 text-xs font-semibold uppercase tracking-wide text-slate-500 w-28">Tanggal</th>
                  <th className="p-3 text-xs font-semibold uppercase tracking-wide text-slate-500 w-36">Status</th>
                  <th className="p-3 text-xs font-semibold uppercase tracking-wide text-slate-500 text-center w-12">Aksi</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.map((row, i) => {
                  const halText = row.hal_sheet || row.hal_ocr || '-';
                  return (
                    <tr
                      key={`${row.doc_id}-${i}`}
                      className="hover:bg-blue-50/40 transition-colors group"
                    >
                      <td className="p-3 text-xs text-slate-400">{i + 1}</td>
                      <td className="p-3">
                        <code className="text-sm font-mono font-semibold text-blue-700 bg-blue-50 px-2 py-0.5 rounded border border-blue-100 whitespace-nowrap">
                          {row.nomor_surat || row.nomor_nd || '-'}
                        </code>
                      </td>
                      <td className="p-3">
                        <div
                          className="text-sm text-slate-800 leading-relaxed line-clamp-3 hover:line-clamp-none cursor-pointer transition-all duration-200"
                          title={`Klik untuk melihat detail lengkap:\n${halText}`}
                          onClick={() => setSelectedSurat(row)}
                        >
                          {halText}
                        </div>
                      </td>
                      <td className="p-3" title={row.posisi_full || row.signer_name}>
                        <span className="text-sm text-slate-700 leading-snug line-clamp-2 cursor-help font-medium">
                          {row.posisi_summary || row.signer_name || '-'}
                        </span>
                      </td>
                      <td className="p-3 text-sm text-slate-500 whitespace-nowrap">
                        {row.tanggal && row.tanggal !== '-'
                          ? new Date(row.tanggal).toLocaleDateString('id-ID', {
                              day: '2-digit',
                              month: 'short',
                              year: 'numeric',
                            })
                          : '-'}
                      </td>
                      <td className="p-3">
                        <StatusBadge status={row.status_pengiriman} />
                      </td>
                      <td className="p-3 text-center">
                        <button
                          onClick={() => setSelectedSurat(row)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-blue-600 hover:bg-blue-50 transition-colors"
                          title="Lihat Rincian Lengkap"
                        >
                          <Eye size={16} />
                        </button>
                      </td>
                    </tr>
                  );
                })}
                {data.length === 0 && (
                  <tr>
                    <td colSpan={7} className="py-16 text-center text-slate-400">
                      <FileText size={32} className="mx-auto mb-2 opacity-30" />
                      <p className="text-sm">Tidak ada surat keluar PUU yang ditemukan.</p>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Modal Detail Surat */}
      {selectedSurat && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fadeIn">
          <div className="bg-white border border-slate-200 rounded-2xl shadow-2xl w-full max-w-2xl overflow-hidden flex flex-col max-h-[90vh]">
            {/* Modal Header */}
            <div className="p-5 border-b border-slate-100 flex items-center justify-between bg-slate-50">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white">
                  <FileText size={18} />
                </div>
                <div>
                  <h3 className="font-bold text-slate-800 text-base">Rincian Surat Keluar PUU</h3>
                  <p className="text-xs text-slate-500 font-mono">{selectedSurat.nomor_surat || selectedSurat.nomor_nd}</p>
                </div>
              </div>
              <button
                onClick={() => setSelectedSurat(null)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 space-y-5 overflow-y-auto">
              {/* Nomor & Status Bar */}
              <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl bg-slate-50 border border-slate-200/80">
                <div>
                  <span className="text-xs text-slate-500 block mb-0.5 font-medium">Nomor Surat</span>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-blue-700 text-sm">
                      {selectedSurat.nomor_surat || selectedSurat.nomor_nd || '-'}
                    </span>
                    <button
                      onClick={() => handleCopy(selectedSurat.nomor_surat || selectedSurat.nomor_nd || '')}
                      className="text-slate-400 hover:text-blue-600 transition-colors p-1"
                      title="Salin Nomor Surat"
                    >
                      {copied ? <Check size={14} className="text-emerald-600" /> : <Copy size={14} />}
                    </button>
                  </div>
                </div>
                <div className="text-right">
                  <span className="text-xs text-slate-500 block mb-0.5 font-medium">Status Pengiriman</span>
                  <StatusBadge status={selectedSurat.status_pengiriman} />
                </div>
              </div>

              {/* Hal / Perihal Lengkap */}
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 block mb-1.5">
                  Hal / Perihal Lengkap
                </span>
                <div className="p-4 rounded-xl bg-blue-50/50 border border-blue-100 text-slate-800 text-sm leading-relaxed font-medium">
                  {selectedSurat.hal_sheet || selectedSurat.hal_ocr || '-'}
                </div>
              </div>

              {/* Tanggal & Klasifikasi */}
              <div className="grid grid-cols-2 gap-4">
                <div className="p-3 rounded-xl border border-slate-100 bg-slate-50/60">
                  <div className="flex items-center gap-2 text-xs text-slate-500 mb-1">
                    <Calendar size={14} />
                    <span>Tanggal Surat</span>
                  </div>
                  <span className="text-sm font-semibold text-slate-700">
                    {selectedSurat.tanggal && selectedSurat.tanggal !== '-'
                      ? new Date(selectedSurat.tanggal).toLocaleDateString('id-ID', {
                          day: '2-digit',
                          month: 'long',
                          year: 'numeric',
                        })
                      : '-'}
                  </span>
                </div>
                <div className="p-3 rounded-xl border border-slate-100 bg-slate-50/60">
                  <div className="flex items-center gap-2 text-xs text-slate-500 mb-1">
                    <Tag size={14} />
                    <span>Kode Klasifikasi</span>
                  </div>
                  <span className="text-sm font-semibold text-slate-700 font-mono">
                    {selectedSurat.kode || '-'}
                  </span>
                </div>
              </div>

              {/* Riwayat Alur & Posisi Step-by-Step */}
              <div>
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500 mb-3">
                  <Milestone size={15} />
                  <span>Jejak Alur & Riwayat Posisi</span>
                </div>
                {selectedSurat.posisi_steps && selectedSurat.posisi_steps.length > 0 ? (
                  <div className="space-y-2 border-l-2 border-blue-200 ml-2 pl-4 py-1">
                    {selectedSurat.posisi_steps.map((step, idx) => (
                      <div key={idx} className="relative group">
                        <div className="absolute -left-[21px] top-1.5 w-2.5 h-2.5 rounded-full bg-blue-600 ring-4 ring-white" />
                        <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-100 text-xs text-slate-700">
                          <span className="font-semibold text-slate-900">{step.label}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="p-3 rounded-lg bg-slate-50 text-xs text-slate-500 italic border border-slate-100">
                    {selectedSurat.posisi_full || selectedSurat.posisi_summary || 'Belum ada catatan alur posisi.'}
                  </div>
                )}
              </div>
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
