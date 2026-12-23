import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlignLeft,
  ArrowLeft,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Columns2,
  ExternalLink,
  FileText,
  RefreshCw,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { toast } from 'sonner';
import api from '../lib/api';

interface PageItem {
  page: number;
  source: string;
  raw_text: string;
  verified_text: string | null;
  effective_text: string;
  is_verified: boolean;
  verified_by: string | null;
  verified_at: string | null;
}

interface ProdukHukumDetail {
  file_id: string;
  nomor: string;
  judul: string;
  filename: string;
  tanggal: string;
  tanggal_iso: string;
  tanggal_sumber: string;
  unit_bangda: string[];
  drive_url: string;
  sha256: string;
  status_verifikasi: string;
  page_count: number;
  ocr_page_count: number;
  pages: PageItem[];
}

interface DiffLine {
  type: 'same' | 'removed' | 'added';
  text: string;
}

function computeLineDiff(beforeText: string, afterText: string): DiffLine[] {
  const a = beforeText.split('\n');
  const b = afterText.split('\n');
  const m = a.length;
  const n = b.length;

  // LCS matrix untuk diff baris yang akurat saat ada baris sisipan/hilang
  const dp: number[][] = Array.from({ length: m + 1 }, () => Array(n + 1).fill(0));
  for (let i = m - 1; i >= 0; i -= 1) {
    for (let j = n - 1; j >= 0; j -= 1) {
      dp[i][j] = a[i] === b[j] ? 1 + dp[i + 1][j + 1] : Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }

  const result: DiffLine[] = [];
  let i = 0;
  let j = 0;
  while (i < m && j < n) {
    if (a[i] === b[j]) {
      result.push({ type: 'same', text: a[i] });
      i += 1;
      j += 1;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      result.push({ type: 'removed', text: a[i] });
      i += 1;
    } else {
      result.push({ type: 'added', text: b[j] });
      j += 1;
    }
  }
  while (i < m) {
    result.push({ type: 'removed', text: a[i] });
    i += 1;
  }
  while (j < n) {
    result.push({ type: 'added', text: b[j] });
    j += 1;
  }
  return result;
}

const STRUCTURAL_ANCHOR_RE = /^(?:TENTANG|Menimbang\b|Mengingat\b|MEMUTUSKAN\b|Menetapkan\s*:|KESATU|KEDUA|KETIGA|KEEMPAT|KELIMA|KEENAM|KETUJUH|KEDELAPAN|KESEMBILAN|KESEPULUH|Pasal\s+\d+|Ditetapkan\s+di\b|LAMPIRAN\b|Yth\.|TEMBUSAN\b)/;
const STANDALONE_HEADER_RE = /^(?:TENTANG|MEMUTUSKAN|LAMPIRAN)\s*$/i;
const LIST_MARKER_RE = /^(?:\d+[.)]|[a-z][.)]|\(\d+\)|[-•])\s+/;

function normalizeOcrTextStructure(text: string): string {
  if (!text) return '';
  const cleaned = text.normalize('NFKC').replace(/\r\n?/g, '\n');
  const lines = cleaned.split('\n').map((ln) => ln.trim().replace(/[ \t]{2,}/g, ' '));
  const merged: string[] = [];

  for (const line of lines) {
    if (!line) {
      if (merged.length > 0 && merged[merged.length - 1] !== '') {
        merged.push('');
      }
      continue;
    }
    if (STRUCTURAL_ANCHOR_RE.test(line) || LIST_MARKER_RE.test(line)) {
      if (merged.length > 0 && merged[merged.length - 1] !== '') {
        merged.push('');
      }
      merged.push(line);
      continue;
    }
    if (merged.length === 0 || merged[merged.length - 1] === '') {
      merged.push(line);
      continue;
    }
    const prev = merged[merged.length - 1];
    const prevEnds = /[.:;?!]$/.test(prev);
    const isHeading = line === line.toUpperCase() && /[A-Z]/.test(line) && line.length <= 60;
    if (!prevEnds && !isHeading && !STANDALONE_HEADER_RE.test(prev)) {
      merged[merged.length - 1] = `${prev} ${line}`;
    } else {
      merged.push(line);
    }
  }
  return merged.join('\n').trim().replace(/\n{3,}/g, '\n\n');
}

export interface ProdukHukumDiffWorkbenchProps {
  fileId: string;
  onClose: () => void;
}

export default function ProdukHukumDiffWorkbench({
  fileId,
  onClose,
}: ProdukHukumDiffWorkbenchProps) {
  const queryClient = useQueryClient();
  const [activePageNum, setActivePageNum] = useState<number>(1);
  const [zoom, setZoom] = useState<number>(100);
  const [mode, setMode] = useState<'edit' | 'diff'>('edit');
  const [draftByPage, setDraftByPage] = useState<Record<number, string>>({});
  const [reocrByPage, setReocrByPage] = useState<Record<number, string>>({});
  const [tanggalOverride, setTanggalOverride] = useState<string>('');
  const [reocrEngine, setReocrEngine] = useState<'tesseract' | 'oar' | 'doctr'>('tesseract');
  const initializedFileRef = useRef<string | null>(null);
  const [adminKey, setAdminKey] = useState<string>(
    () => sessionStorage.getItem('produk_hukum_admin_key') || '',
  );
  const [showKeyInput, setShowKeyInput] = useState<boolean>(false);

  const { data: detail, isLoading, isError } = useQuery<ProdukHukumDetail>({
    queryKey: ['produk-hukum-detail', fileId],
    queryFn: async () => {
      const res = await api.get(`/produk-hukum/${fileId}`);
      return res.data;
    },
  });

  useEffect(() => {
    if (!detail) return;
    if (initializedFileRef.current !== fileId) {
      initializedFileRef.current = fileId;
      setTanggalOverride(detail.tanggal || '');
      setDraftByPage({});
      setReocrByPage({});
      const firstOcr = detail.pages.find((p) => p.source === 'ocr');
      setActivePageNum(firstOcr ? firstOcr.page : detail.pages[0]?.page || 1);
    }
  }, [detail, fileId]);

  const activePage = useMemo(
    () => detail?.pages.find((p) => p.page === activePageNum) || null,
    [detail, activePageNum],
  );

  const editText = useMemo(() => {
    if (Object.prototype.hasOwnProperty.call(draftByPage, activePageNum)) {
      return draftByPage[activePageNum];
    }
    return activePage?.effective_text || '';
  }, [draftByPage, activePageNum, activePage]);

  const reocrCandidate = useMemo(() => {
    if (Object.prototype.hasOwnProperty.call(reocrByPage, activePageNum)) {
      return reocrByPage[activePageNum];
    }
    return null;
  }, [reocrByPage, activePageNum]);

  const setEditText = (next: string | ((prev: string) => string)) => {
    setDraftByPage((prev) => {
      const current = Object.prototype.hasOwnProperty.call(prev, activePageNum)
        ? prev[activePageNum]
        : activePage?.effective_text || '';
      const resolved = typeof next === 'function' ? next(current) : next;
      return { ...prev, [activePageNum]: resolved };
    });
  };

  const setReocrCandidate = (next: string | null) => {
    setReocrByPage((prev) => {
      const copy = { ...prev };
      if (next === null) {
        delete copy[activePageNum];
      } else {
        copy[activePageNum] = next;
      }
      return copy;
    });
  };

  const hasUnsavedDraft =
    activePage !== null &&
    Object.prototype.hasOwnProperty.call(draftByPage, activePageNum) &&
    draftByPage[activePageNum] !== activePage.effective_text;

  const ocrPageNums = useMemo(
    () => (detail?.pages || []).filter((p) => p.source === 'ocr').map((p) => p.page),
    [detail],
  );

  const verifyMutation = useMutation({
    mutationFn: async (markVerified: boolean) => {
      const res = await api.post(
        `/produk-hukum/${fileId}/page/${activePageNum}/verify`,
        {
          verified_text: editText,
          mark_verified: markVerified,
          tanggal_override: tanggalOverride.trim() || null,
        },
        {
          headers: adminKey.trim() ? { 'X-Admin-Key': adminKey.trim() } : undefined,
        },
      );
      return res.data;
    },
    onSuccess: (resData) => {
      const savedPage = resData.page ?? activePageNum;
      setDraftByPage((prev) => {
        const copy = { ...prev };
        delete copy[savedPage];
        return copy;
      });
      setReocrByPage((prev) => {
        const copy = { ...prev };
        delete copy[savedPage];
        return copy;
      });
      toast.success(`Halaman ${savedPage} tersimpan (${resData.doc_status})`);
      queryClient.invalidateQueries({ queryKey: ['produk-hukum-detail', fileId] });
      queryClient.invalidateQueries({ queryKey: ['produk-hukum-list'] });
    },
    onError: (err: any) => {
      if (err?.response?.status === 403) {
        setShowKeyInput(true);
      }
      const msg = err?.response?.data?.detail || 'Gagal menyimpan verifikasi halaman';
      toast.error(msg);
    },
  });

  const reocrMutation = useMutation({
    mutationFn: async () => {
      const res = await api.post(
        `/produk-hukum/${fileId}/page/${activePageNum}/reocr`,
        {
          engine: reocrEngine,
          dpi: 150,
        },
        {
          headers: adminKey.trim() ? { 'X-Admin-Key': adminKey.trim() } : undefined,
        },
      );
      return res.data;
    },
    onSuccess: (resData) => {
      setReocrCandidate(resData.text || '');
      setMode('diff');
      toast.success(`Re-OCR (${resData.engine}) selesai — menampilkan Diff View`);
    },
    onError: (err: any) => {
      if (err?.response?.status === 403) {
        setShowKeyInput(true);
      }
      const msg = err?.response?.data?.detail || 'Gagal menjalankan re-OCR';
      toast.error(msg);
    },
  });

  const runDocOcrMutation = useMutation({
    mutationFn: async (engine: 'oar' | 'tesseract' | 'doctr') => {
      const res = await api.post(
        `/produk-hukum/${fileId}/ocr`,
        { engine },
        {
          headers: adminKey.trim() ? { 'X-Admin-Key': adminKey.trim() } : undefined,
        },
      );
      return res.data;
    },
    onSuccess: (resData) => {
      toast.success(`OCR dokumen selesai (${resData.ocr_pages_total} halaman OCR)`);
      initializedFileRef.current = null;
      queryClient.invalidateQueries({ queryKey: ['produk-hukum-detail', fileId] });
      queryClient.invalidateQueries({ queryKey: ['produk-hukum-list'] });
    },
    onError: (err: any) => {
      if (err?.response?.status === 403) {
        setShowKeyInput(true);
      }
      const msg = err?.response?.data?.detail || 'Gagal menjalankan OCR dokumen';
      toast.error(msg);
    },
  });

  const diffLines = useMemo(() => {
    if (!activePage) return [];
    const targetText = reocrCandidate !== null ? reocrCandidate : editText;
    return computeLineDiff(activePage.raw_text, targetText);
  }, [activePage, editText, reocrCandidate]);

  const jumpOcr = (dir: -1 | 1) => {
    if (!ocrPageNums.length) return;
    if (dir === 1) {
      const next = ocrPageNums.find((n) => n > activePageNum);
      setActivePageNum(next ?? ocrPageNums[0]);
    } else {
      const prev = [...ocrPageNums].reverse().find((n) => n < activePageNum);
      setActivePageNum(prev ?? ocrPageNums[ocrPageNums.length - 1]);
    }
  };

  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center p-3 bg-slate-950/75 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
    >
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-7xl h-[92vh] flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={onClose}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold text-slate-700 bg-white border border-slate-200 hover:bg-slate-100 cursor-pointer shrink-0"
            >
              <ArrowLeft size={14} />
              Kembali
            </button>
            <div className="min-w-0">
              <div className="text-sm font-bold text-slate-900 truncate">
                {detail?.judul || fileId}
              </div>
              <div className="text-[11px] text-slate-500 flex items-center gap-2 truncate">
                <span>Nomor: {detail?.nomor || '-'}</span>
                <span>•</span>
                <span>File ID: {fileId}</span>
                {detail?.drive_url && (
                  <a
                    href={detail.drive_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-blue-600 hover:underline"
                  >
                    Drive <ExternalLink size={11} />
                  </a>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setShowKeyInput((v) => !v)}
              className={`text-[11px] font-semibold px-2.5 py-1 rounded-full border cursor-pointer ${
                adminKey.trim()
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-amber-50 text-amber-800 border-amber-200'
              }`}
              title="Set X-Admin-Key untuk aksi Re-OCR & Simpan Verifikasi"
            >
              {adminKey.trim() ? 'Admin Key Aktif' : 'Set Admin Key'}
            </button>
            <span className="text-[11px] font-semibold px-2.5 py-1 rounded-full bg-slate-200 text-slate-700">
              Status: {detail?.status_verifikasi || '...'}
            </span>
          </div>
        </div>

        {showKeyInput && (
          <div className="px-5 py-2.5 bg-amber-50 border-b border-amber-200 flex items-center gap-2 text-xs">
            <label className="font-semibold text-amber-900 shrink-0">
              X-Admin-Key (`ADMIN_API_KEY`):
            </label>
            <input
              type="password"
              value={adminKey}
              onChange={(e) => {
                const val = e.target.value;
                setAdminKey(val);
                if (val.trim()) {
                  sessionStorage.setItem('produk_hukum_admin_key', val.trim());
                } else {
                  sessionStorage.removeItem('produk_hukum_admin_key');
                }
              }}
              placeholder="Masukkan ADMIN_API_KEY untuk sesi browser ini..."
              className="flex-1 px-2.5 py-1 rounded-lg border border-amber-300 bg-white text-xs"
            />
            <button
              type="button"
              onClick={() => setShowKeyInput(false)}
              className="px-2.5 py-1 rounded-lg bg-amber-700 text-white font-semibold hover:bg-amber-800 cursor-pointer"
            >
              Selesai
            </button>
          </div>
        )}

        {/* Body */}
        {isLoading ? (
          <div className="flex-1 flex items-center justify-center text-sm text-slate-500">
            Memuat detail dokumen...
          </div>
        ) : isError || !detail ? (
          <div className="flex-1 flex items-center justify-center text-sm text-rose-600">
            Gagal memuat detail dokumen.
          </div>
        ) : detail.pages.length === 0 ? (
          <div className="flex-1 flex flex-col items-center justify-center gap-3 text-sm text-slate-600 p-6">
            <FileText size={32} className="text-slate-400" />
            <p className="font-medium text-slate-800">
              Dokumen ini belum memiliki hasil ekstraksi OCR (<code>not_ocr</code>).
            </p>
            <div className="flex items-center gap-2">
              <select
                value={reocrEngine}
                onChange={(e) => setReocrEngine(e.target.value as 'tesseract' | 'oar' | 'doctr')}
                className="text-xs border border-slate-200 rounded-xl px-3 py-2 bg-white"
              >
                <option value="oar">OAR-OCR (Default + Fallback Tesseract)</option>
                <option value="tesseract">Tesseract (ind+eng)</option>
                <option value="doctr">DocTR</option>
              </select>
              <button
                type="button"
                disabled={runDocOcrMutation.isPending}
                onClick={() => runDocOcrMutation.mutate(reocrEngine)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 cursor-pointer"
              >
                <RefreshCw size={14} className={runDocOcrMutation.isPending ? 'animate-spin' : ''} />
                {runDocOcrMutation.isPending ? 'Memproses OCR...' : 'Jalankan OCR Sekarang'}
              </button>
            </div>
          </div>
        ) : (
          <div className="flex-1 grid grid-cols-1 lg:grid-cols-2 min-h-0">
            {/* Panel Kiri: Visual PDF Asli */}
            <div className="flex flex-col border-b lg:border-b-0 lg:border-r border-slate-200 bg-slate-100 min-h-0">
              <div className="px-4 py-2 bg-white border-b border-slate-200 flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={activePageNum <= 1}
                    onClick={() => setActivePageNum((p) => Math.max(1, p - 1))}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 disabled:opacity-40 cursor-pointer"
                    title="Halaman Sebelumnya"
                  >
                    <ChevronLeft size={14} />
                  </button>
                  <select
                    value={activePageNum}
                    onChange={(e) => setActivePageNum(Number(e.target.value))}
                    className="text-xs border border-slate-200 rounded-lg px-2 py-1 bg-white"
                  >
                    {detail.pages.map((p) => (
                      <option key={p.page} value={p.page}>
                        Hal {p.page} ({p.source}){p.is_verified ? ' ✓' : ''}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={activePageNum >= detail.page_count}
                    onClick={() => setActivePageNum((p) => Math.min(detail.page_count, p + 1))}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 disabled:opacity-40 cursor-pointer"
                    title="Halaman Berikutnya"
                  >
                    <ChevronRight size={14} />
                  </button>
                  {ocrPageNums.length > 0 && (
                    <div className="flex items-center gap-1 ml-1">
                      <button
                        type="button"
                        onClick={() => jumpOcr(-1)}
                        className="px-2 py-1 rounded-lg text-[11px] font-medium bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100 cursor-pointer"
                      >
                        Prev OCR
                      </button>
                      <button
                        type="button"
                        onClick={() => jumpOcr(1)}
                        className="px-2 py-1 rounded-lg text-[11px] font-medium bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100 cursor-pointer"
                      >
                        Next OCR
                      </button>
                    </div>
                  )}
                </div>

                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.max(60, z - 20))}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer"
                    title="Perkecil"
                  >
                    <ZoomOut size={14} />
                  </button>
                  <span className="text-[11px] font-semibold w-10 text-center">{zoom}%</span>
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.min(200, z + 20))}
                    className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer"
                    title="Perbesar"
                  >
                    <ZoomIn size={14} />
                  </button>
                </div>
              </div>

              <div className="flex-1 overflow-auto p-4 flex justify-center items-start">
                <img
                  src={`/api/produk-hukum/${fileId}/page/${activePageNum}/image?dpi=150`}
                  alt={`Halaman ${activePageNum}`}
                  style={{ width: `${zoom}%` }}
                  className="max-w-none shadow-md rounded border border-slate-300 bg-white"
                />
              </div>
            </div>

            {/* Panel Kanan: Editor Teks & Diff View */}
            <div className="flex flex-col bg-white min-h-0">
              <div className="px-4 py-2 border-b border-slate-200 flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setMode('edit')}
                    className={`px-2.5 py-1 rounded-lg text-xs font-semibold cursor-pointer ${
                      mode === 'edit'
                        ? 'bg-blue-600 text-white'
                        : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    Edit Teks
                  </button>
                  <button
                    type="button"
                    onClick={() => setMode('diff')}
                    className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold cursor-pointer ${
                      mode === 'diff'
                        ? 'bg-blue-600 text-white'
                        : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                    }`}
                  >
                    <Columns2 size={13} />
                    Diff View
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setEditText((prev) => normalizeOcrTextStructure(prev));
                      toast.success('Struktur teks & paragraf dirapikan');
                    }}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200 hover:bg-emerald-100 cursor-pointer"
                    title="Rapikan karakter full-width, baris terputus, dan anchor paragraf"
                  >
                    <AlignLeft size={13} />
                    Rapikan Struktur Teks
                  </button>
                </div>

                <div className="flex items-center gap-1.5">
                  <select
                    value={reocrEngine}
                    onChange={(e) => setReocrEngine(e.target.value as 'tesseract' | 'oar' | 'doctr')}
                    className="text-xs border border-slate-200 rounded-lg px-2 py-1 bg-white"
                  >
                    <option value="tesseract">Tesseract</option>
                    <option value="oar">OAR-OCR</option>
                    <option value="doctr">DocTR</option>
                  </select>
                  <button
                    type="button"
                    disabled={reocrMutation.isPending}
                    onClick={() => reocrMutation.mutate()}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-700 hover:bg-slate-200 disabled:opacity-50 cursor-pointer"
                  >
                    <RefreshCw size={12} className={reocrMutation.isPending ? 'animate-spin' : ''} />
                    Re-OCR
                  </button>
                </div>
              </div>

              {/* Koreksi Tanggal Penetapan */}
              <div className="px-4 py-2 bg-slate-50 border-b border-slate-200 flex items-center gap-2">
                <label className="text-[11px] font-semibold text-slate-600 shrink-0">
                  Tanggal Penetapan:
                </label>
                <input
                  type="text"
                  value={tanggalOverride}
                  onChange={(e) => setTanggalOverride(e.target.value)}
                  placeholder="cth: 15 Maret 2026"
                  className="text-xs border border-slate-200 rounded-lg px-2.5 py-1 flex-1 bg-white"
                />
              </div>

              {reocrCandidate !== null && (
                <div className="px-4 py-2 bg-indigo-50 border-b border-indigo-200 flex items-center justify-between gap-2 text-xs">
                  <span className="text-indigo-900 font-medium">
                    Kandidat Re-OCR ({reocrEngine}) siap dibandingkan di Diff View.
                  </span>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => {
                        setEditText(reocrCandidate);
                        setReocrCandidate(null);
                        setMode('edit');
                      }}
                      className="px-2 py-1 rounded bg-indigo-600 text-white font-semibold hover:bg-indigo-700 cursor-pointer"
                    >
                      Pakai Kandidat
                    </button>
                    <button
                      type="button"
                      onClick={() => setReocrCandidate(null)}
                      className="px-2 py-1 rounded bg-white text-slate-600 border border-slate-200 cursor-pointer"
                    >
                      Tutup
                    </button>
                  </div>
                </div>
              )}

              <div className="flex-1 min-h-0 p-4 overflow-auto">
                {mode === 'edit' ? (
                  <textarea
                    value={editText}
                    onChange={(e) => setEditText(e.target.value)}
                    className="w-full h-full min-h-[300px] text-xs font-mono leading-relaxed p-3 rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
                    spellCheck={false}
                  />
                ) : (
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 font-mono text-xs space-y-0.5 overflow-auto">
                    {diffLines.map((line, idx) => (
                      <div
                        key={idx}
                        className={
                          line.type === 'removed'
                            ? 'bg-rose-100 text-rose-900 px-2 py-0.5 rounded'
                            : line.type === 'added'
                              ? 'bg-emerald-100 text-emerald-900 px-2 py-0.5 rounded'
                              : 'text-slate-700 px-2 py-0.5'
                        }
                      >
                        <span className="select-none mr-2 font-bold">
                          {line.type === 'removed' ? '-' : line.type === 'added' ? '+' : ' '}
                        </span>
                        {line.text || ' '}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="px-4 py-3 border-t border-slate-200 bg-slate-50 flex items-center justify-between gap-2">
                <div className="text-[11px] text-slate-500 flex items-center gap-2">
                  <span>
                    {activePage?.is_verified
                      ? `Terverifikasi oleh ${activePage.verified_by || 'admin'}`
                      : 'Belum diverifikasi'}
                  </span>
                  {hasUnsavedDraft && (
                    <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold">
                      Draft belum disimpan
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={verifyMutation.isPending}
                    onClick={() => verifyMutation.mutate(true)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-emerald-600 text-white hover:bg-emerald-700 disabled:opacity-50 cursor-pointer"
                  >
                    <CheckCircle2 size={14} />
                    Simpan & Tandai Valid
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
