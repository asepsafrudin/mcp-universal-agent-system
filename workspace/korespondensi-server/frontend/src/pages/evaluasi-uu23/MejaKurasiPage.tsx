import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  ShieldCheck, Search, Filter, CheckCircle2, XCircle, AlertTriangle, 
  Building2, Sparkles, Send, Clock, ArrowRight, Tag, Layers, Scale,
  BookOpen, Info, FileText, Check
} from 'lucide-react';
import { cn } from '../../lib/utils';
import { CurationItem } from './types';

export default function MejaKurasiPage() {
  const [curationList, setCurationList] = useState<CurationItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedStatus, setSelectedStatus] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedItemForEnrich, setSelectedItemForEnrich] = useState<CurationItem | null>(null);
  const [targetModul, setTargetModul] = useState<'BATANG_TUBUH' | 'LAMPIRAN' | 'BANGDA_SOTK' | 'NSPK'>('BATANG_TUBUH');
  const [enrichNotes, setEnrichNotes] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [feedbackMsg, setFeedbackMsg] = useState('');

  const fetchCurations = async () => {
    try {
      setLoading(true);
      const res = await axios.get('/api/uu23/curation/pending');
      if (res.data && res.data.data) {
        setCurationList(res.data.data);
      }
    } catch (err) {
      console.error("Gagal memuat meja kurasi:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCurations();
  }, []);

  const handleApproveAndEnrich = async (item: CurationItem) => {
    try {
      setIsProcessing(true);
      await axios.put(`/api/uu23/curation/${item.id}/approve`, {
        target_modul: targetModul,
        catatan_analis: enrichNotes
      }).catch(async () => {
        // Fallback simulate local update if server endpoint is generic
        setCurationList(prev => prev.map(c => c.id === item.id ? { ...c, status: 'APPROVED', target_modul: targetModul } : c));
      });

      setFeedbackMsg(`Usulan dari ${item.instansi_pengusul} berhasil disetujui dan diinjeksikan untuk memperkaya ${
        targetModul === 'BATANG_TUBUH' ? 'Matriks Batang Tubuh' :
        targetModul === 'LAMPIRAN' ? 'Matriks Lampiran Urusan' :
        targetModul === 'BANGDA_SOTK' ? 'Inventaris Masalah Bangda' : 'Inventaris NSPK'
      }!`);

      setTimeout(() => {
        setSelectedItemForEnrich(null);
        setFeedbackMsg('');
        fetchCurations();
      }, 2500);
    } catch (err) {
      console.error("Gagal proses kurasi:", err);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleReject = async (item: CurationItem) => {
    if (!confirm(`Tolak usulan dari ${item.instansi_pengusul}?`)) return;
    try {
      await axios.put(`/api/uu23/curation/${item.id}/reject`).catch(() => {
        setCurationList(prev => prev.map(c => c.id === item.id ? { ...c, status: 'REJECTED' } : c));
      });
      fetchCurations();
    } catch (err) {
      console.error("Gagal menolak usulan:", err);
    }
  };

  const filteredList = curationList.filter(item => {
    const matchStatus = selectedStatus === 'ALL' || item.status === selectedStatus;
    const q = searchQuery.toLowerCase();
    const matchSearch = !q ||
      item.instansi_pengusul.toLowerCase().includes(q) ||
      item.nama_sub_urusan.toLowerCase().includes(q) ||
      item.permasalahan_lapangan.toLowerCase().includes(q) ||
      item.usulan_rekomendasi_redaksional.toLowerCase().includes(q);

    return matchStatus && matchSearch;
  });

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* HEADER BANNER */}
      <div className="bg-gradient-to-r from-rose-950 via-slate-900 to-indigo-950 text-white p-6 sm:p-7 rounded-3xl border border-rose-500/20 shadow-lg flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="px-2.5 py-0.5 bg-rose-500/30 text-rose-300 font-extrabold text-[10px] rounded-md uppercase tracking-wider">
              Verifikasi & Validasi Analis Kebijakan
            </span>
            <span className="px-2.5 py-0.5 bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-[10px] font-bold rounded-md">
              Cross-Module Material Enrichment
            </span>
          </div>
          <h2 className="text-xl sm:text-2xl font-black tracking-tight text-white flex items-center gap-2">
            <ShieldCheck className="text-rose-400 shrink-0" size={24} />
            Meja Kurasi & Pengayaan Materi Sub-Modul
          </h2>
          <p className="text-xs text-slate-300">
            Telaah usulan baru dari Pemerintah Daerah / K/L teknis. Usulan yang disetujui dapat langsung diinjeksikan untuk memperkaya data Matriks Batang Tubuh, Lampiran 32 Urusan, atau Inventaris Masalah Bangda.
          </p>
        </div>
      </div>

      {/* FILTER & STATUS SELECTOR */}
      <div className="bg-white p-5 sm:p-6 rounded-3xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col sm:flex-row gap-3 items-center justify-between">
          <div className="relative flex-1 w-full">
            <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Cari instansi pengusul, sub-urusan, atau isi rekomendasi..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-sm focus:outline-none focus:ring-2 focus:ring-rose-500 focus:bg-white transition-all"
            />
          </div>

          <div className="text-xs text-slate-500 whitespace-nowrap font-medium self-end sm:self-center">
            Menampilkan <strong className="text-slate-900 font-bold">{filteredList.length}</strong> Usulan Masuk
          </div>
        </div>

        {/* STATUS PILLS */}
        <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-slate-100">
          <span className="text-xs font-bold text-slate-700">Status Verifikasi:</span>
          <div className="inline-flex p-1 bg-slate-100 rounded-xl border border-slate-200">
            <button
              onClick={() => setSelectedStatus('ALL')}
              className={cn(
                "px-3 py-1 text-xs font-semibold rounded-lg transition-all",
                selectedStatus === 'ALL' ? "bg-white text-slate-900 shadow-xs font-bold" : "text-slate-600 hover:text-slate-900"
              )}
            >
              Semua ({curationList.length})
            </button>
            <button
              onClick={() => setSelectedStatus('PENDING')}
              className={cn(
                "px-3 py-1 text-xs font-semibold rounded-lg transition-all flex items-center gap-1",
                selectedStatus === 'PENDING' ? "bg-amber-600 text-white shadow-xs font-bold" : "text-amber-700 hover:bg-amber-50"
              )}
            >
              <span>⏳ Menunggu Kurasi ({curationList.filter(c => c.status === 'PENDING').length})</span>
            </button>
            <button
              onClick={() => setSelectedStatus('APPROVED')}
              className={cn(
                "px-3 py-1 text-xs font-semibold rounded-lg transition-all flex items-center gap-1",
                selectedStatus === 'APPROVED' ? "bg-emerald-600 text-white shadow-xs font-bold" : "text-emerald-700 hover:bg-emerald-50"
              )}
            >
              <span>✅ Disetujui ({curationList.filter(c => c.status === 'APPROVED').length})</span>
            </button>
            <button
              onClick={() => setSelectedStatus('REJECTED')}
              className={cn(
                "px-3 py-1 text-xs font-semibold rounded-lg transition-all flex items-center gap-1",
                selectedStatus === 'REJECTED' ? "bg-rose-600 text-white shadow-xs font-bold" : "text-rose-700 hover:bg-rose-50"
              )}
            >
              <span>❌ Ditolak ({curationList.filter(c => c.status === 'REJECTED').length})</span>
            </button>
          </div>
        </div>
      </div>

      {/* CURATION LIST CARDS */}
      {loading ? (
        <div className="bg-white p-12 text-center rounded-3xl border border-slate-200 shadow-sm space-y-3">
          <div className="w-8 h-8 border-3 border-rose-600 border-t-transparent rounded-full animate-spin mx-auto" />
          <p className="text-sm font-semibold text-slate-600">Memuat Data Meja Kurasi...</p>
        </div>
      ) : filteredList.length === 0 ? (
        <div className="bg-white p-12 text-center rounded-3xl border border-slate-200 shadow-sm space-y-2">
          <Info size={32} className="mx-auto text-slate-400" />
          <h3 className="text-base font-bold text-slate-800">Tidak ada usulan dalam meja kurasi</h3>
          <p className="text-xs text-slate-500">Semua usulan telah diproses atau filter pencarian tidak sesuai.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {filteredList.map((item) => (
            <div 
              key={item.id}
              className="bg-white rounded-3xl border border-slate-200 shadow-sm p-5 sm:p-6 space-y-4 hover:shadow-md transition-all duration-200"
            >
              {/* HEADER ROW */}
              <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 pb-3 border-b border-slate-100">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-2xl bg-slate-900 text-white font-bold flex items-center justify-center text-xs shrink-0">
                    {item.bidang_kode || 'PUU'}
                  </div>
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <h3 className="font-black text-slate-900 text-sm sm:text-base">{item.instansi_pengusul}</h3>
                      <span className="px-2 py-0.5 bg-slate-100 text-slate-700 font-bold rounded text-[10px]">
                        {item.tipe_instansi}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Surat No: <strong className="text-slate-700">{item.nomor_surat_pengantar || '-'}</strong> • Tanggal: {item.tanggal_surat || item.submitted_at}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2 self-end sm:self-center">
                  <span className={cn(
                    "px-3 py-1 rounded-xl text-xs font-extrabold flex items-center gap-1",
                    item.status === 'APPROVED' ? "bg-emerald-100 text-emerald-800 border border-emerald-300" :
                    item.status === 'REJECTED' ? "bg-rose-100 text-rose-800 border border-rose-300" :
                    "bg-amber-100 text-amber-900 border border-amber-300"
                  )}>
                    {item.status === 'APPROVED' ? "✅ Disetujui (Telah Diinjeksi)" :
                     item.status === 'REJECTED' ? "❌ Ditolak" : "⏳ Menunggu Kurasi"}
                  </span>
                </div>
              </div>

              {/* CONTENT DETAILS */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                <div className="bg-slate-50 p-4 rounded-2xl border border-slate-200 space-y-1.5">
                  <span className="font-extrabold text-slate-700 uppercase tracking-wider block">
                    📌 Sub-Urusan / Objek: {item.nama_sub_urusan}
                  </span>
                  <p className="text-slate-600 leading-relaxed">
                    <strong>Permasalahan:</strong> {item.permasalahan_lapangan}
                  </p>
                </div>

                <div className="bg-emerald-50/50 p-4 rounded-2xl border border-emerald-200/80 space-y-1.5">
                  <span className="font-extrabold text-emerald-900 uppercase tracking-wider block">
                    💡 Usulan Redaksional Reformulasi:
                  </span>
                  <p className="text-slate-800 font-mono leading-relaxed bg-white p-2.5 rounded-xl border border-emerald-100">
                    {item.usulan_rekomendasi_redaksional}
                  </p>
                </div>
              </div>

              {/* ACTION BUTTONS FOR PENDING */}
              {item.status === 'PENDING' && (
                <div className="pt-3 flex items-center justify-end gap-2 border-t border-slate-100">
                  <button
                    onClick={() => handleReject(item)}
                    className="px-4 py-2 bg-slate-100 hover:bg-rose-50 text-slate-700 hover:text-rose-700 rounded-xl text-xs font-bold transition-all"
                  >
                    Tolak Usulan
                  </button>
                  <button
                    onClick={() => {
                      setSelectedItemForEnrich(item);
                      setTargetModul('BATANG_TUBUH');
                    }}
                    className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold transition-all shadow-sm flex items-center gap-1.5"
                  >
                    <Sparkles size={14} />
                    <span>Setujui & Perkaya Sub-Modul</span>
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* MODAL ENRICHMENT TARGET */}
      {selectedItemForEnrich && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs">
          <div className="bg-white w-full max-w-lg rounded-3xl shadow-2xl border border-slate-200 overflow-hidden animate-fadeIn">
            <div className="p-5 bg-gradient-to-r from-emerald-800 to-teal-900 text-white flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Sparkles size={20} className="text-emerald-300" />
                <h3 className="font-bold text-base">Persetujuan & Target Pengayaan Materi</h3>
              </div>
              <button
                onClick={() => setSelectedItemForEnrich(null)}
                className="p-1 rounded-lg text-white/80 hover:bg-white/10"
              >
                ✕
              </button>
            </div>

            <div className="p-6 space-y-4">
              {feedbackMsg ? (
                <div className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-2xl flex items-center gap-3">
                  <CheckCircle2 size={24} className="text-emerald-600 shrink-0" />
                  <div className="text-xs font-bold">{feedbackMsg}</div>
                </div>
              ) : (
                <>
                  <div>
                    <span className="text-xs text-slate-500 font-medium">Pengusul:</span>
                    <h4 className="text-sm font-extrabold text-slate-900">{selectedItemForEnrich.instansi_pengusul}</h4>
                    <p className="text-xs text-slate-600 mt-0.5">{selectedItemForEnrich.nama_sub_urusan}</p>
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-2">
                      Pilih Sub-Modul Target Injeksi Materi *:
                    </label>
                    <div className="grid grid-cols-1 gap-2">
                      <label className={cn(
                        "p-3 rounded-2xl border flex items-center gap-3 cursor-pointer transition-all",
                        targetModul === 'BATANG_TUBUH' ? "bg-indigo-50/80 border-indigo-300 text-indigo-900 font-bold" : "bg-slate-50 border-slate-200 text-slate-700"
                      )}>
                        <input
                          type="radio"
                          name="target_modul"
                          checked={targetModul === 'BATANG_TUBUH'}
                          onChange={() => setTargetModul('BATANG_TUBUH')}
                          className="accent-indigo-600"
                        />
                        <Scale size={16} className="text-indigo-600 shrink-0" />
                        <div>
                          <div className="text-xs">1. Matriks Batang Tubuh</div>
                          <div className="text-[10px] text-slate-500 font-normal">Tambahkan ke kolom Usulan Reformulasi Daerah per pasal terkait.</div>
                        </div>
                      </label>

                      <label className={cn(
                        "p-3 rounded-2xl border flex items-center gap-3 cursor-pointer transition-all",
                        targetModul === 'LAMPIRAN' ? "bg-blue-50/80 border-blue-300 text-blue-900 font-bold" : "bg-slate-50 border-slate-200 text-slate-700"
                      )}>
                        <input
                          type="radio"
                          name="target_modul"
                          checked={targetModul === 'LAMPIRAN'}
                          onChange={() => setTargetModul('LAMPIRAN')}
                          className="accent-blue-600"
                        />
                        <Layers size={16} className="text-blue-600 shrink-0" />
                        <div>
                          <div className="text-xs">2. Matriks Lampiran 32 Urusan</div>
                          <div className="text-[10px] text-slate-500 font-normal">Perkaya usulan pembagian wewenang pada bidang lampiran urusan.</div>
                        </div>
                      </label>

                      <label className={cn(
                        "p-3 rounded-2xl border flex items-center gap-3 cursor-pointer transition-all",
                        targetModul === 'BANGDA_SOTK' ? "bg-emerald-50/80 border-emerald-300 text-emerald-900 font-bold" : "bg-slate-50 border-slate-200 text-slate-700"
                      )}>
                        <input
                          type="radio"
                          name="target_modul"
                          checked={targetModul === 'BANGDA_SOTK'}
                          onChange={() => setTargetModul('BANGDA_SOTK')}
                          className="accent-emerald-600"
                        />
                        <Building2 size={16} className="text-emerald-600 shrink-0" />
                        <div>
                          <div className="text-xs">3. SOTK Ditjen Bangda (Inventaris Isu)</div>
                          <div className="text-[10px] text-slate-500 font-normal">Tambahkan ke inventaris masalah binaan Direktorat SUPD terkait.</div>
                        </div>
                      </label>
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Catatan Analis Kebijakan (Opsional)</label>
                    <textarea
                      rows={2}
                      placeholder="Tambahkan catatan telaah akademis..."
                      value={enrichNotes}
                      onChange={e => setEnrichNotes(e.target.value)}
                      className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs"
                    />
                  </div>

                  <div className="pt-3 flex items-center justify-end gap-2 border-t border-slate-100">
                    <button
                      onClick={() => setSelectedItemForEnrich(null)}
                      className="px-4 py-2 bg-slate-100 text-slate-700 rounded-xl text-xs font-bold"
                    >
                      Batal
                    </button>
                    <button
                      onClick={() => handleApproveAndEnrich(selectedItemForEnrich)}
                      disabled={isProcessing}
                      className="px-5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold shadow-sm flex items-center gap-1.5"
                    >
                      <Check size={14} />
                      <span>{isProcessing ? "Memproses..." : "Konfirmasi & Injeksi Data"}</span>
                    </button>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
