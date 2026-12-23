import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  BookOpenCheck,
  CheckCircle2,
  Copy,
  ExternalLink,
  Eye,
  Search,
  X,
} from 'lucide-react';
import api from '../lib/api';
import ProdukHukumDiffWorkbench from './ProdukHukumDiffWorkbench';

interface ProdukHukumItem {
  no: number;
  file_id: string;
  nomor: string;
  jenis_peraturan: string;
  hierarki_level: number;
  judul: string;
  filename: string;
  tanggal: string;
  tanggal_iso: string;
  tanggal_sumber: string;
  pejabat_penandatangan: string;
  unit_bangda: string[];
  page_count: number;
  ocr_page_count: number;
  verified_ocr_pages: number;
  status_verifikasi: 'unverified' | 'in_progress' | 'verified' | 'stale' | 'not_ocr';
  quality_flags: string[];
  sha256: string;
  duplicate_of: string[];
  drive_url: string;
}

const FLAG_BADGE: Record<string, { label: string; cls: string }> = {
  missing_date: { label: 'Cek Tgl', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  missing_pejabat: { label: 'Cek Pejabat', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  missing_nomor: { label: 'Cek Nomor', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  generic_title: { label: 'Judul Generik', cls: 'bg-purple-50 text-purple-800 border-purple-200' },
  not_ocr: { label: 'Belum OCR', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
};

interface ProdukHukumListResponse {
  status: string;
  items: ProdukHukumItem[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
  jenis_options: string[];
  summary: {
    total_docs: number;
    verified_docs: number;
    not_ocr_docs: number;
    duplicate_groups: number;
  };
}

const STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  verified: { label: 'Terverifikasi', cls: 'bg-emerald-100 text-emerald-800 border-emerald-200' },
  in_progress: { label: 'Sebagian', cls: 'bg-blue-100 text-blue-800 border-blue-200' },
  stale: { label: 'Stale', cls: 'bg-amber-100 text-amber-800 border-amber-200' },
  not_ocr: { label: 'Belum di-OCR', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
  unverified: { label: 'Belum Verifikasi', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
};

export interface ProdukHukumModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export default function ProdukHukumModal({ isOpen, onClose }: ProdukHukumModalProps) {
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [jenisFilter, setJenisFilter] = useState('all');
  const [flagFilter, setFlagFilter] = useState('all');
  const [onlyOcr, setOnlyOcr] = useState(false);
  const [onlyDuplicates, setOnlyDuplicates] = useState(false);
  const [sortBy, setSortBy] = useState<'no' | 'hierarki' | 'tanggal' | 'judul' | 'status'>('tanggal');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);
  const [selectedFileId, setSelectedFileId] = useState<string | null>(null);

  const { data, isLoading, isError } = useQuery<ProdukHukumListResponse>({
    queryKey: ['produk-hukum-list', search, statusFilter, jenisFilter, flagFilter, onlyOcr, onlyDuplicates, sortBy, sortDir, page],
    queryFn: async () => {
      const res = await api.get('/produk-hukum', {
        params: {
          q: search || undefined,
          status: statusFilter,
          jenis: jenisFilter,
          flag: flagFilter,
          only_ocr: onlyOcr,
          only_duplicates: onlyDuplicates,
          sort_by: sortBy,
          sort_dir: sortDir,
          page,
          limit: 20,
        },
      });
      return res.data;
    },
    enabled: isOpen,
  });

  if (!isOpen) return null;

  return (
    <>
      <div
        className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm"
        role="dialog"
        aria-modal="true"
      >
        <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-6xl max-h-[88vh] flex flex-col overflow-hidden">
          {/* Header */}
          <div className="px-6 py-4 border-b border-slate-200 bg-slate-50 flex items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-blue-600 text-white flex items-center justify-center">
                <BookOpenCheck size={18} />
              </div>
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Indeks Produk Hukum Bangda
                </h2>
                <p className="text-xs text-slate-500">
                  Korpus OCR & Verifikasi Visual HITL (`produk_hukum_bangda`)
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={onClose}
              className="p-2 rounded-xl text-slate-400 hover:text-slate-700 hover:bg-slate-200/70 cursor-pointer"
              aria-label="Tutup Modal"
            >
              <X size={18} />
            </button>
          </div>

          {/* Summary & Filters */}
          <div className="px-6 py-3 border-b border-slate-200 bg-white space-y-3">
            {data?.summary && (
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setStatusFilter('all');
                    setFlagFilter('all');
                    setOnlyDuplicates(false);
                    setOnlyOcr(false);
                    setPage(1);
                  }}
                  className="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold cursor-pointer"
                  title="Tampilkan semua dokumen"
                >
                  Total: {data.summary.total_docs} dokumen
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setStatusFilter((s) => (s === 'verified' ? 'all' : 'verified'));
                    setPage(1);
                  }}
                  className={`px-2.5 py-1 rounded-lg font-semibold inline-flex items-center gap-1 cursor-pointer ${
                    statusFilter === 'verified'
                      ? 'bg-emerald-600 text-white'
                      : 'bg-emerald-50 hover:bg-emerald-100 text-emerald-700'
                  }`}
                >
                  <CheckCircle2 size={13} /> Terverifikasi: {data.summary.verified_docs}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setOnlyDuplicates((v) => !v);
                    setPage(1);
                  }}
                  className={`px-2.5 py-1 rounded-lg font-semibold inline-flex items-center gap-1 cursor-pointer ${
                    onlyDuplicates
                      ? 'bg-amber-600 text-white'
                      : 'bg-amber-50 hover:bg-amber-100 text-amber-800'
                  }`}
                >
                  <Copy size={13} /> Grup Duplikat Hash: {data.summary.duplicate_groups}
                </button>
                {data.summary.not_ocr_docs > 0 && (
                  <button
                    type="button"
                    onClick={() => {
                      setStatusFilter((s) => (s === 'not_ocr' ? 'all' : 'not_ocr'));
                      setOnlyOcr(false);
                      setOnlyDuplicates(false);
                      setPage(1);
                    }}
                    className={`px-2.5 py-1 rounded-lg font-medium inline-flex items-center gap-1 cursor-pointer ${
                      statusFilter === 'not_ocr'
                        ? 'bg-rose-600 text-white'
                        : 'bg-slate-100 hover:bg-slate-200 text-slate-700'
                    }`}
                    title="Klik untuk langsung menyaring dokumen yang belum di-OCR"
                  >
                    <AlertTriangle size={13} /> Belum di-OCR: {data.summary.not_ocr_docs}
                  </button>
                )}
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative flex-1 min-w-[220px]">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => {
                    setSearch(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Cari nomor, judul, file_id, atau unit Bangda..."
                  className="w-full pl-9 pr-3 py-1.5 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>

              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="text-xs rounded-xl border border-slate-200 px-3 py-1.5 bg-white"
              >
                <option value="all">Semua Status</option>
                <option value="unverified">Belum Verifikasi</option>
                <option value="in_progress">Sebagian</option>
                <option value="verified">Terverifikasi</option>
                <option value="stale">Stale</option>
                <option value="not_ocr">Belum di-OCR</option>
              </select>

              <select
                value={jenisFilter}
                onChange={(e) => {
                  setJenisFilter(e.target.value);
                  setPage(1);
                }}
                className="text-xs rounded-xl border border-slate-200 px-3 py-1.5 bg-white"
              >
                <option value="all">Semua Jenis</option>
                {(data?.jenis_options || []).map((j) => (
                  <option key={j} value={j}>
                    {j}
                  </option>
                ))}
              </select>

              <select
                value={flagFilter}
                onChange={(e) => {
                  setFlagFilter(e.target.value);
                  setPage(1);
                }}
                className="text-xs rounded-xl border border-slate-200 px-3 py-1.5 bg-white"
              >
                <option value="all">Semua Kualitas</option>
                <option value="missing_date">Perlu Cek Tanggal</option>
                <option value="missing_pejabat">Perlu Cek Pejabat</option>
                <option value="generic_title">Judul Generik</option>
                <option value="missing_nomor">Perlu Cek Nomor</option>
                <option value="duplicate_hash">Duplikat Hash</option>
                <option value="not_ocr">Belum di-OCR</option>
              </select>

              <select
                value={`${sortBy}:${sortDir}`}
                onChange={(e) => {
                  const [sb, sd] = e.target.value.split(':') as ['no' | 'hierarki' | 'tanggal' | 'judul' | 'status', 'asc' | 'desc'];
                  setSortBy(sb);
                  setSortDir(sd);
                  setPage(1);
                }}
                className="text-xs rounded-xl border border-slate-200 px-3 py-1.5 bg-white"
              >
                <option value="hierarki:asc">Urut: Hierarki Produk Hukum</option>
                <option value="no:asc">Urut: Default (No)</option>
                <option value="tanggal:desc">Tanggal Terbaru</option>
                <option value="tanggal:asc">Tanggal Terlama</option>
                <option value="judul:asc">Judul A-Z</option>
              </select>

              <label className="inline-flex items-center gap-1.5 text-xs text-slate-700 px-2.5 py-1.5 rounded-xl border border-slate-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={onlyOcr}
                  onChange={(e) => {
                    setOnlyOcr(e.target.checked);
                    setPage(1);
                  }}
                />
                Ada Halaman OCR
              </label>

              <label className="inline-flex items-center gap-1.5 text-xs text-slate-700 px-2.5 py-1.5 rounded-xl border border-slate-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={onlyDuplicates}
                  onChange={(e) => {
                    setOnlyDuplicates(e.target.checked);
                    setPage(1);
                  }}
                />
                Duplikat Hash
              </label>
            </div>
          </div>

          {/* Scrollable Table */}
          <div className="flex-1 overflow-auto min-h-0">
            {isLoading ? (
              <div className="p-10 text-center text-sm text-slate-500">Memuat indeks...</div>
            ) : isError ? (
              <div className="p-10 text-center text-sm text-rose-600">
                Gagal memuat data Produk Hukum Bangda.
              </div>
            ) : !data?.items.length ? (
              <div className="p-10 text-center text-sm text-slate-500">
                Tidak ada dokumen yang cocok dengan filter.
              </div>
            ) : (
              <table className="w-full text-left border-collapse text-xs">
                <thead className="sticky top-0 bg-slate-100 border-b border-slate-200 text-slate-700 z-10">
                  <tr>
                    <th className="py-2.5 px-3 font-bold w-12">No</th>
                    <th className="py-2.5 px-3 font-bold w-28">Jenis</th>
                    <th className="py-2.5 px-3 font-bold w-32">Nomor</th>
                    <th className="py-2.5 px-3 font-bold">Tentang / Nama Berkas</th>
                    <th className="py-2.5 px-3 font-bold w-32">Tanggal</th>
                    <th className="py-2.5 px-3 font-bold w-40">Pejabat Penandatangan</th>
                    <th className="py-2.5 px-3 font-bold w-40">Unit Bangda</th>
                    <th className="py-2.5 px-3 font-bold w-36">Status</th>
                    <th className="py-2.5 px-3 font-bold w-36 text-right">Aksi</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((item) => {
                    const badge = STATUS_BADGE[item.status_verifikasi] || STATUS_BADGE.unverified;
                    return (
                      <tr key={item.file_id} className="hover:bg-slate-50/80">
                        <td className="py-2.5 px-3 text-slate-500">{item.no}</td>
                        <td className="py-2.5 px-3">
                          <span className="inline-block px-2 py-0.5 rounded-md bg-indigo-50 text-indigo-800 border border-indigo-200 text-[10px] font-bold">
                            {item.jenis_peraturan}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 font-mono text-[11px] text-slate-800">
                          {item.nomor}
                        </td>
                        <td className="py-2.5 px-3">
                          <div className="font-semibold text-slate-900 line-clamp-2">{item.judul}</div>
                          <div className="text-[11px] text-slate-400 mt-0.5 flex items-center gap-2 flex-wrap">
                            <span>{item.filename}</span>
                            {item.duplicate_of.length > 0 && (
                              <span
                                className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 font-semibold"
                                title={`SHA-256 identik dengan: ${item.duplicate_of.join(', ')}`}
                              >
                                Duplikat Hash ({item.duplicate_of.length})
                              </span>
                            )}
                            {item.quality_flags
                              .filter((fl) => fl !== 'not_in_readme' && fl !== 'duplicate_hash')
                              .map((fl) => {
                                const fb = FLAG_BADGE[fl];
                                return fb ? (
                                  <span
                                    key={fl}
                                    className={`px-1.5 py-0.5 rounded border text-[10px] font-medium ${fb.cls}`}
                                  >
                                    {fb.label}
                                  </span>
                                ) : null;
                              })}
                          </div>
                        </td>
                        <td className="py-2.5 px-3 text-slate-700">{item.tanggal}</td>
                        <td className="py-2.5 px-3 text-[11px] text-slate-700">
                          {item.pejabat_penandatangan || '-'}
                        </td>
                        <td className="py-2.5 px-3">
                          {item.unit_bangda.length > 0 ? (
                            <div className="flex flex-wrap gap-1">
                              {item.unit_bangda.slice(0, 2).map((u) => (
                                <span
                                  key={u}
                                  className="px-1.5 py-0.5 rounded bg-blue-50 text-blue-800 text-[10px] font-medium"
                                >
                                  {u}
                                </span>
                              ))}
                              {item.unit_bangda.length > 2 && (
                                <span className="text-[10px] text-slate-500">
                                  +{item.unit_bangda.length - 2}
                                </span>
                              )}
                            </div>
                          ) : (
                            <span className="text-slate-400">-</span>
                          )}
                        </td>
                        <td className="py-2.5 px-3">
                          <span className={`inline-block px-2 py-0.5 rounded-full border text-[10px] font-semibold ${badge.cls}`}>
                            {badge.label}
                          </span>
                          {item.ocr_page_count > 0 && (
                            <div className="text-[10px] text-slate-400 mt-0.5">
                              {item.verified_ocr_pages}/{item.ocr_page_count} OCR
                            </div>
                          )}
                        </td>
                        <td className="py-2.5 px-3 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <a
                              href={item.drive_url}
                              target="_blank"
                              rel="noreferrer"
                              className="p-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100"
                              title="Buka di Google Drive"
                            >
                              <ExternalLink size={13} />
                            </a>
                            <button
                              type="button"
                              onClick={() => setSelectedFileId(item.file_id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-blue-600 text-white font-semibold hover:bg-blue-700 cursor-pointer"
                            >
                              <Eye size={13} />
                              Verifikasi
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>

          {/* Pagination Footer */}
          <div className="px-6 py-3 border-t border-slate-200 bg-slate-50 flex items-center justify-between text-xs">
            <span className="text-slate-500">
              Menampilkan {data?.items.length || 0} dari {data?.total || 0} dokumen
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="px-3 py-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
              >
                Sebelumnya
              </button>
              <span className="font-semibold text-slate-700">
                Hal {data?.page || 1} / {data?.total_pages || 1}
              </span>
              <button
                type="button"
                disabled={!data || page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="px-3 py-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-100 disabled:opacity-40 cursor-pointer"
              >
                Berikutnya
              </button>
            </div>
          </div>
        </div>
      </div>

      {selectedFileId && (
        <ProdukHukumDiffWorkbench
          fileId={selectedFileId}
          onClose={() => setSelectedFileId(null)}
        />
      )}
    </>
  );
}
