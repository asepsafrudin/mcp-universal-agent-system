import React, { useState, useEffect, useMemo } from 'react';
import axios from 'axios';
import { 
  Layers, Search, Filter, Plus, ExternalLink, Download, FileSpreadsheet,
  ChevronDown, ChevronRight, ChevronUp, CheckCircle2, AlertCircle, Building2, Send, X, Check,
  BookOpen, Sparkles, Scale, Info, RefreshCw, Landmark, FolderArchive, ArrowRight
} from 'lucide-react';
import { cn } from '../../lib/utils';
import { BidangItem, getSubditMapping, formatTextWithBold } from './types';

// Helper formatting otentik (Bold, Italic, Strikethrough, Red-Text)
function renderFormattedLegalHtml(text: string) {
  if (!text) return null;
  let formatted = text
    .replace(/<font color=['"]?red['"]?>(.*?)<\/font>/gi, '<span class="text-rose-700 bg-rose-50 font-bold px-1 py-0.5 rounded border border-rose-200">$1</span>')
    .replace(/\*\*(.*?)\*\*/g, '<strong class="font-extrabold text-slate-950 bg-amber-100/70 px-0.5 rounded">$1</strong>')
    .replace(/~~(.*?)~~/g, '<span class="line-through text-rose-600 decoration-rose-500 decoration-2 font-medium">$1</span>')
    .replace(/\*(.*?)\*/g, '<em class="italic text-indigo-950">$1</em>');

  return <span dangerouslySetInnerHTML={{ __html: formatted }} />;
}

export default function LampiranPage() {
  const [matriksData, setMatriksData] = useState<BidangItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedBidang, setSelectedBidang] = useState<string>('SEMUA');
  const [filterKlasifikasi, setFilterKlasifikasi] = useState<string>('SEMUA');
  const [filterSupd, setFilterSupd] = useState<string>('SEMUA');
  const [filterUsulanStatus, setFilterUsulanStatus] = useState<'SEMUA' | 'HAS_PROPOSAL' | 'ONLY_KL' | 'ONLY_DAERAH' | 'STATUS_QUO'>('SEMUA');
  const [searchTerm, setSearchTerm] = useState('');
  
  // Accordion state
  const [expandedBidang, setExpandedBidang] = useState<Record<string, boolean>>({ 'A': true, 'B': true });
  const [expandedSubUrusan, setExpandedSubUrusan] = useState<Record<string, boolean>>({});

  // Lintas Bidang state
  const [lintasSelectedInstansi, setLintasSelectedInstansi] = useState<string>('SEMUA');
  const [lintasSearch, setLintasSearch] = useState<string>('');
  const [lintasVisibleCount, setLintasVisibleCount] = useState<number>(20);

  // Modal Submission State
  const [isSubmitModalOpen, setIsSubmitModalOpen] = useState(false);
  const [submitForm, setSubmitForm] = useState({
    instansi_pengusul: '',
    tipe_instansi: 'PEMPROV',
    nama_pejabat: '',
    nomor_surat_pengantar: '',
    bidang_kode: 'B',
    nama_sub_urusan: '',
    permasalahan_lapangan: '',
    usulan_rekomendasi_redaksional: '',
    tipologi_perubahan: 'REFORMULASI',
    rujukan_regulasi_nspk: '',
    file_surat_url: ''
  });
  const [submitSuccessMsg, setSubmitSuccessMsg] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const fetchLampiranData = async () => {
    try {
      setLoading(true);
      const res = await axios.get('/api/uu23/matriks-komparasi');
      if (res.data && res.data.data) {
        const data: BidangItem[] = res.data.data;
        setMatriksData(data);

        // Inisialisasi Adaptive Accordion: Buka sub-urusan yang memiliki usulan secara otomatis
        const initialSubState: Record<string, boolean> = {};
        data.forEach(bidang => {
          const totalKl = bidang.usulan_kl_bidang?.length || 0;
          const totalDaerah = bidang.usulan_daerah_bidang?.length || 0;
          const hasBidangProposal = totalKl > 0 || totalDaerah > 0;

          bidang.sub_urusan_list.forEach(sub => {
            const subKey = `${bidang.kode}-${sub.nomor}`;
            // Jika bidang memiliki usulan, buka sub-urusan pertama atau sub-urusan terkait
            initialSubState[subKey] = hasBidangProposal && (sub.nomor <= 2 || totalKl > 0 || totalDaerah > 0);
          });
        });
        setExpandedSubUrusan(initialSubState);
      }
    } catch (err) {
      console.error("Gagal memuat matriks lampiran urusan:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLampiranData();
  }, []);

  const toggleBidang = (kode: string) => {
    setExpandedBidang(prev => ({
      ...prev,
      [kode]: !prev[kode]
    }));
  };

  const toggleSubUrusan = (subKey: string, e?: React.MouseEvent) => {
    if (e) e.stopPropagation();
    setExpandedSubUrusan(prev => ({
      ...prev,
      [subKey]: !prev[subKey]
    }));
  };

  const expandAllBidang = () => {
    const all: Record<string, boolean> = {};
    const allSub: Record<string, boolean> = {};
    matriksData.forEach(b => {
      all[b.kode] = true;
      b.sub_urusan_list.forEach(s => {
        allSub[`${b.kode}-${s.nomor}`] = true;
      });
    });
    setExpandedBidang(all);
    setExpandedSubUrusan(allSub);
  };

  const collapseStatusQuo = () => {
    const newSub: Record<string, boolean> = {};
    matriksData.forEach(b => {
      const hasBidangProposal = (b.usulan_kl_bidang?.length || 0) > 0 || (b.usulan_daerah_bidang?.length || 0) > 0;
      b.sub_urusan_list.forEach(s => {
        const subKey = `${b.kode}-${s.nomor}`;
        newSub[subKey] = hasBidangProposal;
      });
    });
    setExpandedSubUrusan(newSub);
  };

  const collapseAll = () => {
    setExpandedBidang({});
    setExpandedSubUrusan({});
  };

  const handleSubmitProposal = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setIsSubmitting(true);
      await axios.post('/api/uu23/client/submit', submitForm);
      setSubmitSuccessMsg('Usulan berhasil dikirim ke Meja Kurasi Analis Ditjen Bangda!');
      setTimeout(() => {
        setIsSubmitModalOpen(false);
        setSubmitSuccessMsg('');
        setSubmitForm({
          instansi_pengusul: '',
          tipe_instansi: 'PEMPROV',
          nama_pejabat: '',
          nomor_surat_pengantar: '',
          bidang_kode: 'B',
          nama_sub_urusan: '',
          permasalahan_lapangan: '',
          usulan_rekomendasi_redaksional: '',
          tipologi_perubahan: 'REFORMULASI',
          rujukan_regulasi_nspk: '',
          file_surat_url: ''
        });
      }, 2000);
    } catch (err) {
      console.error("Gagal submit proposal:", err);
      alert("Terjadi kesalahan saat mengirim usulan.");
    } finally {
      setIsSubmitting(false);
    }
  };

  // 6 Bidang Wajib Pelayanan Dasar
  const WAJIB_DASAR_KODES = ['A', 'B', 'C', 'D', 'E', 'F'];
  // 8 Bidang Urusan Pilihan
  const PILIHAN_KODES = ['X', 'Y', 'Z', 'AA', 'BB', 'CC', 'DD', 'EE'];

  const getKlasifikasiBadge = (kode: string) => {
    if (kode === 'LINTAS_BIDANG') {
      return {
        label: 'Lintas Sektor & Kelembagaan',
        badgeClass: 'bg-purple-100 text-purple-800 border-purple-200'
      };
    }
    if (WAJIB_DASAR_KODES.includes(kode)) {
      return {
        label: 'Wajib Pelayanan Dasar',
        badgeClass: 'bg-rose-100 text-rose-800 border-rose-200'
      };
    }
    if (PILIHAN_KODES.includes(kode)) {
      return {
        label: 'Urusan Pilihan',
        badgeClass: 'bg-emerald-100 text-emerald-800 border-emerald-200'
      };
    }
    return {
      label: 'Wajib Non-Pelayanan Dasar',
      badgeClass: 'bg-blue-100 text-blue-800 border-blue-200'
    };
  };

  const getDimensiTag = (substansi: string = '', uraian: string = '', kluster: string = '') => {
    const combined = `${substansi} ${uraian} ${kluster}`.toLowerCase();
    const isManajerial = [
      'kelembagaan', 'kecamatan', 'sotk', 'manajerial', 'koordinasi', 'supervisi',
      'apip', 'inspektorat', 'kepegawaian', 'peran camat', 'struktur', 'tata kelola',
      'pembinaan', 'pengawasan', 'binwas', 'forkopimda', 'kesbangpol', 'kerja sama',
      'asn', 'perangkat daerah', 'sdm', 'sarana', 'prasarana', 'sarpras', 'dak', 'apbd'
    ].some(k => combined.includes(k));

    if (isManajerial) {
      return {
        label: '🏛️ Manajerial',
        badgeClass: 'bg-indigo-50 text-indigo-700 border-indigo-200'
      };
    }
    return {
      label: '⚖️ Substansi Yuridis',
      badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200'
    };
  };

  const filteredBidangList = useMemo(() => {
    return matriksData.filter(bidang => {
      // Filter Kode Bidang
      if (selectedBidang !== 'SEMUA' && bidang.kode !== selectedBidang) return false;

      // Filter Klasifikasi Baku
      if (filterKlasifikasi === 'WAJIB_DASAR' && !WAJIB_DASAR_KODES.includes(bidang.kode)) return false;
      if (filterKlasifikasi === 'WAJIB_NON_DASAR' && (WAJIB_DASAR_KODES.includes(bidang.kode) || PILIHAN_KODES.includes(bidang.kode))) return false;
      if (filterKlasifikasi === 'PILIHAN' && !PILIHAN_KODES.includes(bidang.kode)) return false;

      // Filter SUPD
      if (filterSupd !== 'SEMUA') {
        const mapping = getSubditMapping(bidang.nama_bidang);
        if (!mapping.direktorat.toLowerCase().includes(filterSupd.toLowerCase())) return false;
      }

      // Filter Status Usulan
      const hasKL = (bidang.usulan_kl_bidang?.length || 0) > 0;
      const hasDaerah = (bidang.usulan_daerah_bidang?.length || 0) > 0;
      const hasProposal = hasKL || hasDaerah;

      if (filterUsulanStatus === 'HAS_PROPOSAL' && !hasProposal) return false;
      if (filterUsulanStatus === 'ONLY_KL' && !hasKL) return false;
      if (filterUsulanStatus === 'ONLY_DAERAH' && !hasDaerah) return false;
      if (filterUsulanStatus === 'STATUS_QUO' && hasProposal) return false;

      // Filter Search Term
      if (searchTerm) {
        const q = searchTerm.toLowerCase();
        const matchBidang = bidang.nama_bidang.toLowerCase().includes(q) || bidang.kode.toLowerCase().includes(q);
        const matchSub = bidang.sub_urusan_list.some(sub => 
          sub.nama_sub_urusan.toLowerCase().includes(q) ||
          sub.kewenangan_eksisting.pusat.teks_umum.toLowerCase().includes(q) ||
          sub.kewenangan_eksisting.provinsi.teks_umum.toLowerCase().includes(q) ||
          sub.kewenangan_eksisting.kab_kota.teks_umum.toLowerCase().includes(q)
        );
        const matchUsulanKL = bidang.usulan_kl_bidang.some(u => 
          u.instansi.toLowerCase().includes(q) ||
          u.substansi.toLowerCase().includes(q) ||
          u.rekomendasi.toLowerCase().includes(q)
        );
        const matchUsulanDaerah = bidang.usulan_daerah_bidang.some(u => 
          u.daerah.toLowerCase().includes(q) ||
          u.substansi.toLowerCase().includes(q) ||
          u.rekomendasi.toLowerCase().includes(q)
        );
        return matchBidang || matchSub || matchUsulanKL || matchUsulanDaerah;
      }

      return true;
    });
  }, [matriksData, selectedBidang, filterKlasifikasi, filterSupd, filterUsulanStatus, searchTerm]);

  // Statistik agregat
  const totalSubUrusanCount = useMemo(() => {
    return matriksData.reduce((acc, b) => acc + (b.sub_urusan_list?.length || 0), 0);
  }, [matriksData]);

  const totalBidangWithProposals = useMemo(() => {
    return matriksData.filter(b => (b.usulan_kl_bidang?.length || 0) > 0 || (b.usulan_daerah_bidang?.length || 0) > 0).length;
  }, [matriksData]);

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* EXECUTIVE SUMMARY BANNER */}
      <div className="bg-gradient-to-r from-slate-900 via-blue-950 to-slate-900 text-white p-6 sm:p-7 rounded-3xl border border-blue-500/30 shadow-xl relative overflow-hidden">
        <div className="absolute right-0 top-0 w-96 h-96 bg-blue-500/10 rounded-full blur-3xl pointer-events-none" />

        <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-6 relative z-10">
          <div className="space-y-2 max-w-3xl">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="px-3 py-1 bg-blue-500/20 text-blue-300 border border-blue-400/30 text-xs font-bold rounded-lg uppercase tracking-wider flex items-center gap-1.5">
                <Layers size={14} className="text-blue-400" />
                Matriks Komparasi 32 Bidang Urusan Konkuren
              </span>
              <span className="px-3 py-1 bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-xs font-semibold rounded-lg">
                Dual-Lens (K/L & 16 Pemda)
              </span>
              <span className="px-3 py-1 bg-indigo-500/20 text-indigo-300 border border-indigo-400/30 text-xs font-semibold rounded-lg">
                {totalSubUrusanCount} Sub-Urusan Terpetakan
              </span>
            </div>
            <h1 className="text-xl sm:text-2xl font-black tracking-tight text-white flex items-center gap-2.5">
              <Layers className="text-blue-400 shrink-0" size={26} />
              Lampiran Pembagian Urusan Pemerintahan Konkuren
            </h1>
            <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
              Komparasi 3 Kolom Komprehensif antara <span className="text-blue-300 font-semibold">Naskah Eksisting UU 23/2014</span> (Pusat, Provinsi, Kab/Kota) bersanding langsung dengan <span className="text-amber-300 font-semibold">Saran Masukan K/L Teknis</span> dan <span className="text-emerald-300 font-semibold">Usulan Reformulasi Pemerintah Daerah</span>.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <button
              onClick={() => setIsSubmitModalOpen(true)}
              className="px-4 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold transition-all shadow-md flex items-center gap-1.5 border border-blue-400 hover:shadow-blue-500/25"
            >
              <Plus size={16} />
              <span>Input Usulan Baru</span>
            </button>
          </div>
        </div>

        {/* METADATA STRIP */}
        <div className="mt-6 pt-5 border-t border-slate-800 grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
          <div>
            <span className="text-slate-400 block text-[11px]">Total Bidang Urusan:</span>
            <span className="font-bold text-white text-sm">32 Bidang</span>
            <span className="text-slate-400 block text-[10px]">Wajib Dasar, Non-Dasar & Pilihan</span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Total Sub-Urusan:</span>
            <span className="font-bold text-blue-300 text-sm">{totalSubUrusanCount} Sub-Urusan</span>
            <span className="text-slate-400 block text-[10px]">3 Tingkat Kewenangan</span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Bidang Terdampak Usulan:</span>
            <span className="font-bold text-amber-300 text-sm">{totalBidangWithProposals} Bidang</span>
            <span className="text-slate-400 block text-[10px]">Memiliki Masukan K/L / Pemda</span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Sistem Tampilan:</span>
            <span className="font-bold text-emerald-300 text-sm">Adaptive Accordion</span>
            <span className="text-slate-400 block text-[10px]">Lipatan Otomatis Status Quo</span>
          </div>
        </div>
      </div>

      {/* FILTER CONTROLS & DUAL-LENS TOOLBAR */}
      <div className="bg-white p-5 sm:p-6 rounded-3xl border border-slate-200 shadow-sm space-y-4">
        {/* ROW 1: SEARCH & BIDANG SELECTOR */}
        <div className="flex flex-col lg:flex-row gap-3 items-stretch lg:items-center justify-between">
          <div className="flex flex-1 flex-col sm:flex-row gap-3">
            {/* SEARCH */}
            <div className="relative flex-1">
              <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Cari bidang urusan, sub-urusan, atau kata kunci norma kewenangan..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white transition-all"
              />
              {searchTerm && (
                <button
                  onClick={() => setSearchTerm('')}
                  className="absolute right-3 top-2.5 text-xs text-slate-400 hover:text-slate-600"
                >
                  ✕
                </button>
              )}
            </div>

            {/* SELECT BIDANG */}
            <div className="w-full sm:w-80">
              <select
                value={selectedBidang}
                onChange={(e) => setSelectedBidang(e.target.value)}
                className="w-full px-3 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs sm:text-sm font-semibold text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="SEMUA">Semua Bidang Urusan ({matriksData.length} Bidang)</option>
                {matriksData.map(b => (
                  <option key={b.kode} value={b.kode}>Bidang {b.kode}: {b.nama_bidang}</option>
                ))}
              </select>
            </div>
          </div>

          {/* BULK ACTION BUTTONS */}
          <div className="flex items-center gap-2 justify-end flex-wrap">
            <button
              onClick={expandAllBidang}
              className="px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold transition-all flex items-center gap-1.5"
              title="Buka seluruh lipatan bidang dan sub-urusan"
            >
              <ChevronDown size={14} />
              <span>Buka Semua</span>
            </button>
            <button
              onClick={collapseStatusQuo}
              className="px-3 py-2 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 rounded-xl text-xs font-semibold transition-all flex items-center gap-1.5"
              title="Lipat sub-urusan yang status quo, hanya buka yang ada usulan"
            >
              <Sparkles size={14} />
              <span>Lipat Status Quo</span>
            </button>
            <button
              onClick={collapseAll}
              className="px-3 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold transition-all flex items-center gap-1.5"
              title="Tutup seluruh lipatan"
            >
              <ChevronUp size={14} />
              <span>Tutup Semua</span>
            </button>
          </div>
        </div>

        {/* ROW 2: STATUS FILTER BUTTONS & KLASIFIKASI BAKU */}
        <div className="flex flex-col xl:flex-row items-stretch xl:items-center justify-between gap-3 pt-3 border-t border-slate-100">
          {/* FILTER STATUS USULAN DUAL-LENS */}
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1 xl:pb-0">
            <span className="text-xs font-bold text-slate-700 flex items-center gap-1 shrink-0 mr-1">
              <Filter size={13} className="text-blue-600" />
              Status:
            </span>

            <button
              onClick={() => setFilterUsulanStatus('SEMUA')}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-xl transition-all whitespace-nowrap",
                filterUsulanStatus === 'SEMUA' ? "bg-slate-900 text-white font-bold shadow-sm" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              )}
            >
              Semua Sub-Urusan
            </button>

            <button
              onClick={() => setFilterUsulanStatus('HAS_PROPOSAL')}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-xl transition-all flex items-center gap-1.5 whitespace-nowrap",
                filterUsulanStatus === 'HAS_PROPOSAL' ? "bg-amber-600 text-white font-bold shadow-sm" : "bg-amber-50 text-amber-800 border border-amber-200 hover:bg-amber-100"
              )}
            >
              <Sparkles size={13} />
              <span>💡 Ada Usulan ({totalBidangWithProposals} Bidang)</span>
            </button>

            <button
              onClick={() => setFilterUsulanStatus('ONLY_KL')}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-xl transition-all flex items-center gap-1.5 whitespace-nowrap",
                filterUsulanStatus === 'ONLY_KL' ? "bg-blue-600 text-white font-bold shadow-sm" : "bg-blue-50 text-blue-800 border border-blue-200 hover:bg-blue-100"
              )}
            >
              <Scale size={13} />
              <span>🏛️ Usulan K/L</span>
            </button>

            <button
              onClick={() => setFilterUsulanStatus('ONLY_DAERAH')}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-xl transition-all flex items-center gap-1.5 whitespace-nowrap",
                filterUsulanStatus === 'ONLY_DAERAH' ? "bg-emerald-600 text-white font-bold shadow-sm" : "bg-emerald-50 text-emerald-800 border border-emerald-200 hover:bg-emerald-100"
              )}
            >
              <Building2 size={13} />
              <span>🏢 Usulan Daerah</span>
            </button>

            <button
              onClick={() => setFilterUsulanStatus('STATUS_QUO')}
              className={cn(
                "px-3 py-1.5 text-xs font-semibold rounded-xl transition-all flex items-center gap-1.5 whitespace-nowrap",
                filterUsulanStatus === 'STATUS_QUO' ? "bg-slate-700 text-white font-bold shadow-sm" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              )}
            >
              <BookOpen size={13} />
              <span>📜 Status Quo</span>
            </button>
          </div>

          {/* KLASIFIKASI & SUPD DROPDOWNS */}
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={filterKlasifikasi}
              onChange={(e) => setFilterKlasifikasi(e.target.value)}
              className="px-3 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="SEMUA">Semua Klasifikasi Baku</option>
              <option value="WAJIB_DASAR">🟥 Wajib Pelayanan Dasar (6 Bidang)</option>
              <option value="WAJIB_NON_DASAR">🟦 Wajib Non-Pelayanan Dasar (18 Bidang)</option>
              <option value="PILIHAN">🟩 Urusan Pilihan (8 Bidang)</option>
            </select>

            <select
              value={filterSupd}
              onChange={(e) => setFilterSupd(e.target.value)}
              className="px-3 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="SEMUA">Semua Dit. SUPD</option>
              <option value="SUPD I">SUPD I (Perekonomian & SDA)</option>
              <option value="SUPD II">SUPD II (Sarpras & Infrastruktur)</option>
              <option value="SUPD III">SUPD III (PMK & Kesra)</option>
              <option value="SUPD IV">SUPD IV (Pemerintahan & Desa)</option>
            </select>
          </div>
        </div>
      </div>

      {/* MATRIX COMPILATION LIST */}
      {loading ? (
        <div className="bg-white p-12 text-center rounded-3xl border border-slate-200 shadow-sm space-y-3">
          <div className="w-8 h-8 border-3 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto" />
          <p className="text-sm font-semibold text-slate-600">Memuat Matriks Komparasi 32 Bidang Urusan Lampiran UU 23/2014...</p>
        </div>
      ) : filteredBidangList.length === 0 ? (
        <div className="bg-white p-12 text-center rounded-3xl border border-slate-200 shadow-sm space-y-2">
          <Info size={32} className="mx-auto text-slate-400" />
          <h3 className="text-base font-bold text-slate-800">Tidak ada bidang urusan yang cocok dengan filter</h3>
          <p className="text-xs text-slate-500">Sesuaikan filter status usulan, pencarian, atau klasifikasi baku urusan.</p>
        </div>
      ) : (
        <div className="space-y-6">
          {filteredBidangList.map((bidang) => {
            const isExpanded = expandedBidang[bidang.kode] ?? false;
            const klasifikasi = getKlasifikasiBadge(bidang.kode);
            const supd = getSubditMapping(bidang.nama_bidang);
            const totalKl = bidang.usulan_kl_bidang?.length || 0;
            const totalDaerah = bidang.usulan_daerah_bidang?.length || 0;
            const hasProposals = totalKl > 0 || totalDaerah > 0;

            return (
              <div 
                key={bidang.kode}
                className={cn(
                  "bg-white rounded-3xl border shadow-sm overflow-hidden transition-all duration-200",
                  hasProposals ? "border-amber-200/90 shadow-amber-500/5 hover:border-amber-300" : "border-slate-200 hover:border-slate-300"
                )}
              >
                {/* BIDANG ACCORDION HEADER */}
                <div
                  onClick={() => toggleBidang(bidang.kode)}
                  className={cn(
                    "p-5 border-b flex flex-col sm:flex-row sm:items-center justify-between gap-3 cursor-pointer select-none transition-all",
                    isExpanded 
                      ? "bg-gradient-to-r from-slate-900 to-slate-950 text-white border-slate-800" 
                      : "bg-gradient-to-r from-slate-50 via-white to-slate-50 text-slate-900 border-slate-200 hover:bg-slate-100/60"
                  )}
                >
                  <div className="flex items-center gap-3.5">
                    <div className={cn(
                      "w-10 h-10 rounded-2xl font-black flex items-center justify-center text-sm shadow-md shrink-0",
                      isExpanded ? "bg-blue-500 text-white shadow-blue-500/30" : "bg-blue-600 text-white shadow-blue-500/20"
                    )}>
                      {bidang.kode}
                    </div>
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className={cn("font-extrabold text-base tracking-tight", isExpanded ? "text-white" : "text-slate-900")}>
                          Bidang {bidang.kode}: {bidang.nama_bidang}
                        </h3>
                        <span className={cn("px-2.5 py-0.5 rounded-full text-[10px] font-bold border", isExpanded ? "bg-white/10 text-white border-white/20" : klasifikasi.badgeClass)}>
                          {klasifikasi.label}
                        </span>
                        {hasProposals && (
                          <span className="px-2 py-0.5 bg-amber-500/20 text-amber-300 border border-amber-400/30 text-[10px] font-bold rounded-md flex items-center gap-1">
                            <Sparkles size={11} />
                            Terdampak Usulan
                          </span>
                        )}
                      </div>
                      <p className={cn("text-xs mt-0.5 flex items-center gap-2", isExpanded ? "text-slate-300" : "text-slate-500")}>
                        <span>Dit. Pengampu: <strong>{supd.direktorat}</strong> ({supd.subdit})</span>
                        <span>•</span>
                        <span>
                          {bidang.sub_urusan_list.length > 0 
                            ? `${bidang.sub_urusan_list.length} Sub-Urusan`
                            : `✨ 19 K/L Terkait • Lintas Sektor & Makro`}
                        </span>
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 self-end sm:self-center flex-wrap">
                    <span className={cn(
                      "px-2.5 py-1 rounded-xl text-xs font-semibold border",
                      totalKl > 0 
                        ? (isExpanded ? "bg-amber-500/20 text-amber-300 border-amber-400/30" : "bg-amber-50 text-amber-800 border-amber-200")
                        : (isExpanded ? "bg-slate-800 text-slate-400 border-slate-700" : "bg-slate-100 text-slate-500 border-slate-200")
                    )}>
                      {totalKl} Usulan K/L
                    </span>
                    <span className={cn(
                      "px-2.5 py-1 rounded-xl text-xs font-semibold border",
                      totalDaerah > 0 
                        ? (isExpanded ? "bg-emerald-500/20 text-emerald-300 border-emerald-400/30" : "bg-emerald-50 text-emerald-800 border-emerald-200")
                        : (isExpanded ? "bg-slate-800 text-slate-400 border-slate-700" : "bg-slate-100 text-slate-500 border-slate-200")
                    )}>
                      {totalDaerah} Usulan Daerah
                    </span>
                    <div className={cn(
                      "w-8 h-8 rounded-xl flex items-center justify-center transition-all ml-1",
                      isExpanded ? "bg-white/10 text-white" : "bg-slate-100 text-slate-600"
                    )}>
                      <ChevronDown size={18} className={cn("transition-transform duration-200", isExpanded && "rotate-180")} />
                    </div>
                  </div>
                </div>

                {/* BIDANG EXPANDED CONTENT */}
                {isExpanded && (
                  <div className="p-4 sm:p-6 space-y-6 bg-slate-50/50">
                    {bidang.sub_urusan_list.length === 0 ? (
                      /* KHUSUS LINTAS_BIDANG (CROSS-CUTTING / MAKRO) */
                      (() => {
                        const allUsulan = bidang.usulan_kl_bidang || [];
                        
                        // Ekstrak daftar instansi unik beserta hitungannya
                        const instansiMap: Record<string, number> = {};
                        allUsulan.forEach(u => {
                          const inst = u.instansi || 'K/L Terkait';
                          instansiMap[inst] = (instansiMap[inst] || 0) + 1;
                        });
                        const instansiList = Object.keys(instansiMap).sort((a, b) => instansiMap[b] - instansiMap[a]);

                        // Filter berdasarkan instansi dan search
                        const filteredUsulan = allUsulan.filter(u => {
                          const matchInst = lintasSelectedInstansi === 'SEMUA' || (u.instansi || '').toLowerCase() === lintasSelectedInstansi.toLowerCase();
                          if (!matchInst) return false;
                          if (!lintasSearch) return true;
                          const q = lintasSearch.toLowerCase();
                          return (
                            (u.instansi || '').toLowerCase().includes(q) ||
                            (u.substansi || '').toLowerCase().includes(q) ||
                            (u.permasalahan || '').toLowerCase().includes(q) ||
                            (u.rekomendasi || '').toLowerCase().includes(q)
                          );
                        });

                        const paginatedUsulan = filteredUsulan.slice(0, lintasVisibleCount);

                        return (
                          <div className="space-y-5">
                            {/* BANNER PENJELASAN LINTAS BIDANG */}
                            <div className="p-4 sm:p-5 bg-gradient-to-r from-slate-900 to-slate-950 text-white rounded-2xl border border-slate-600/30 shadow-md">
                              <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
                                <div>
                                  <div className="flex items-center gap-2">
                                    <Sparkles size={16} className="text-amber-400" />
                                    <h4 className="font-extrabold text-sm sm:text-base text-white">
                                      Kluster Agregasi Masukan Lintas Sektor, Makro & Kelembagaan
                                    </h4>
                                  </div>
                                  <p className="text-xs text-slate-300 mt-1 max-w-3xl leading-relaxed">
                                    Berisi <strong className="text-amber-300 font-bold">{allUsulan.length} butir usulan resmi</strong> dari <strong className="text-blue-300 font-bold">{instansiList.length} Kementerian/Lembaga</strong> yang mencakup reformulasi norma umum, harmonisasi regulasi sektoral, SPM, tata kelola persampahan, sistem informasi (SIPD), dan kelembagaan daerah di luar pembagian sektoral A s.d. FF.
                                  </p>
                                </div>
                                <div className="text-right shrink-0">
                                  <span className="px-3 py-1 bg-white/10 text-amber-300 border border-white/20 rounded-xl text-xs font-bold shadow-2xs">
                                    {allUsulan.length} Usulan Terkatalog
                                  </span>
                                </div>
                              </div>

                              {/* CONTROLS SEARCH & FILTER INSTANSI */}
                              <div className="mt-4 pt-3 border-t border-white/10 flex flex-col sm:flex-row gap-3 items-stretch sm:items-center justify-between">
                                <div className="relative flex-1">
                                  <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                                  <input
                                    type="text"
                                    placeholder="Cari kata kunci dalam usulan lintas sektor..."
                                    value={lintasSearch}
                                    onChange={(e) => { setLintasSearch(e.target.value); setLintasVisibleCount(20); }}
                                    className="w-full pl-8 pr-3 py-1.5 bg-slate-800/80 border border-slate-700 rounded-xl text-xs text-white placeholder:text-slate-400 focus:outline-none focus:ring-1 focus:ring-blue-400"
                                  />
                                </div>

                                <div className="flex items-center gap-2">
                                  <span className="text-xs text-slate-300 font-medium whitespace-nowrap">Filter K/L:</span>
                                  <select
                                    value={lintasSelectedInstansi}
                                    onChange={(e) => { setLintasSelectedInstansi(e.target.value); setLintasVisibleCount(20); }}
                                    className="px-3 py-1.5 bg-slate-800 border border-slate-700 rounded-xl text-xs font-semibold text-white focus:outline-none focus:ring-1 focus:ring-blue-400 max-w-[240px] truncate"
                                  >
                                    <option value="SEMUA">Semua Instansi ({allUsulan.length})</option>
                                    {instansiList.map(inst => (
                                      <option key={inst} value={inst}>{inst} ({instansiMap[inst]})</option>
                                    ))}
                                  </select>
                                </div>
                              </div>
                            </div>

                            {/* QUICK INSTANSI PILLS */}
                            <div className="flex flex-wrap gap-1.5 items-center">
                              <button
                                onClick={() => { setLintasSelectedInstansi('SEMUA'); setLintasVisibleCount(20); }}
                                className={cn(
                                  "px-2.5 py-1 rounded-lg text-xs font-semibold transition-all",
                                  lintasSelectedInstansi === 'SEMUA'
                                    ? "bg-slate-900 text-white shadow-xs"
                                    : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
                                )}
                              >
                                Semua K/L ({allUsulan.length})
                              </button>
                              {instansiList.slice(0, 10).map(inst => {
                                const isSel = lintasSelectedInstansi.toLowerCase() === inst.toLowerCase();
                                const displayName = inst.split('/')[0].replace(/^Kementerian\s+/i, 'Kem. ').replace(/^Kemenko\s+/i, 'Kemenko ');
                                return (
                                  <button
                                    key={inst}
                                    onClick={() => { setLintasSelectedInstansi(inst); setLintasVisibleCount(20); }}
                                    className={cn(
                                      "px-2.5 py-1 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5 truncate max-w-[260px]",
                                      isSel
                                        ? "bg-blue-600 text-white shadow-xs"
                                        : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
                                    )}
                                    title={inst}
                                  >
                                    <span className="truncate">{displayName}</span>
                                    <span className={cn(
                                      "px-1.5 py-0.2 rounded-full text-[9.5px]",
                                      isSel ? "bg-blue-700 text-white" : "bg-slate-100 text-slate-600"
                                    )}>
                                      {instansiMap[inst]}
                                    </span>
                                  </button>
                                );
                              })}
                            </div>

                            {/* GRID USULAN K/L LINTAS SEKTOR */}
                            {filteredUsulan.length === 0 ? (
                              <div className="p-8 bg-white text-center rounded-2xl border border-slate-200 text-slate-500 text-xs">
                                Tidak ada usulan yang cocok dengan filter atau kata kunci pencarian.
                              </div>
                            ) : (
                              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                                {paginatedUsulan.map((kl, idx) => {
                                  const tag = getDimensiTag(kl.substansi, (kl.rekomendasi || '') + ' ' + (kl.permasalahan || ''), bidang.nama_bidang);
                                  const gdriveUrl = kl.file_url || kl.source_metadata?.gdrive_view_url || kl.source_metadata?.source_url;
                                  const fileName = kl.file_name || kl.source_metadata?.filename || `Masukan ${kl.instansi}`;

                                  return (
                                    <div 
                                      key={idx}
                                      className="p-4 bg-white rounded-2xl border border-slate-200 hover:border-amber-300 shadow-2xs hover:shadow-xs transition-all space-y-2.5 text-xs flex flex-col justify-between"
                                    >
                                      <div className="space-y-2">
                                        <div className="flex items-center justify-between gap-2 flex-wrap pb-2 border-b border-slate-100">
                                          <div className="flex items-center gap-1.5">
                                            <Building2 size={14} className="text-amber-600 shrink-0" />
                                            <span className="font-bold text-slate-900 text-xs truncate max-w-[280px]" title={kl.instansi}>
                                              {kl.instansi}
                                            </span>
                                          </div>
                                          <span className={cn("px-2 py-0.5 rounded text-[9px] font-bold border", tag.badgeClass)}>
                                            {tag.label}
                                          </span>
                                        </div>

                                        {kl.substansi && (
                                          <div className="font-bold text-slate-900 leading-snug">
                                            {kl.substansi}
                                          </div>
                                        )}

                                        {kl.permasalahan && (
                                          <div className="text-slate-600 bg-slate-50 p-2.5 rounded-xl border border-slate-200/80 leading-relaxed text-[11.5px] font-serif">
                                            <strong className="text-amber-900 block text-[10.5px] uppercase tracking-wider mb-0.5">Permasalahan / Latar Belakang:</strong>
                                            {renderFormattedLegalHtml(kl.permasalahan)}
                                          </div>
                                        )}

                                        {kl.rekomendasi && (
                                          <div className="text-slate-800 bg-amber-50/70 p-2.5 rounded-xl border border-amber-200 leading-relaxed text-[11.5px]">
                                            <strong className="text-amber-950 block text-[10.5px] uppercase tracking-wider mb-0.5">💡 Rekomendasi Solusi & Rumusan Redaksional:</strong>
                                            {renderFormattedLegalHtml(kl.rekomendasi)}
                                          </div>
                                        )}
                                      </div>

                                      {gdriveUrl && (
                                        <div className="pt-2 flex items-center justify-between text-[11px] border-t border-slate-100 mt-2">
                                          <span className="text-slate-500 truncate max-w-[200px]" title={fileName}>
                                            📄 {fileName}
                                          </span>
                                          <a
                                            href={gdriveUrl}
                                            target="_blank"
                                            rel="noreferrer"
                                            className="px-2.5 py-1 bg-amber-600 hover:bg-amber-700 text-white rounded-lg font-bold text-[10.5px] flex items-center gap-1 transition-all shadow-2xs"
                                          >
                                            <ExternalLink size={12} />
                                            <span>Buka Berkas</span>
                                          </a>
                                        </div>
                                      )}
                                    </div>
                                  );
                                })}
                              </div>
                            )}

                            {/* LOAD MORE BUTTON */}
                            {filteredUsulan.length > lintasVisibleCount && (
                              <div className="text-center pt-2">
                                <button
                                  onClick={() => setLintasVisibleCount(prev => prev + 20)}
                                  className="px-4 py-2 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 rounded-xl text-xs font-bold transition-all shadow-2xs"
                                >
                                  Tampilkan 20 Usulan Berikutnya (Menampilkan {lintasVisibleCount} dari {filteredUsulan.length})
                                </button>
                              </div>
                            )}
                          </div>
                        );
                      })()
                    ) : (
                      /* LIST SUB-URUSAN STANDARD (A s.d. FF) */
                      bidang.sub_urusan_list.map((sub) => {
                        const subKey = `${bidang.kode}-${sub.nomor}`;
                        const isSubExpanded = expandedSubUrusan[subKey] ?? false;

                        // Usulan K/L & Pemda untuk sub-urusan ini
                        const usulanKLForSub = bidang.usulan_kl_bidang || [];
                        const usulanDaerahForSub = bidang.usulan_daerah_bidang || [];
                        const hasSubProposal = usulanKLForSub.length > 0 || usulanDaerahForSub.length > 0;

                        return (
                          <div 
                            key={sub.nomor}
                            className={cn(
                              "rounded-2xl border transition-all duration-200 overflow-hidden",
                              hasSubProposal 
                                ? "bg-white border-amber-200 shadow-sm" 
                                : "bg-white/90 border-slate-200 hover:border-slate-300"
                            )}
                          >
                            {/* SUB-URUSAN ACCORDION BAR */}
                            <div 
                              onClick={(e) => toggleSubUrusan(subKey, e)}
                              className={cn(
                                "p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 cursor-pointer select-none transition-all",
                                isSubExpanded 
                                  ? (hasSubProposal ? "bg-amber-50/60 border-b border-amber-200" : "bg-slate-100/70 border-b border-slate-200")
                                  : (hasSubProposal ? "bg-amber-50/30 hover:bg-amber-50/50" : "bg-white hover:bg-slate-50")
                              )}
                            >
                              <div className="flex items-center gap-3">
                                <span className={cn(
                                  "px-2.5 py-1 rounded-xl text-xs font-black shrink-0",
                                  hasSubProposal ? "bg-amber-600 text-white" : "bg-slate-700 text-white"
                                )}>
                                  Sub {sub.nomor}
                                </span>
                                <div>
                                  <div className="flex items-center gap-2 flex-wrap">
                                    <h4 className="font-bold text-slate-900 text-sm">
                                      {sub.nama_sub_urusan}
                                    </h4>
                                    {hasSubProposal ? (
                                      <span className="px-2 py-0.5 rounded text-[10px] font-extrabold bg-amber-100 text-amber-900 border border-amber-300">
                                        💡 Terdampak Usulan Dual-Lens
                                      </span>
                                    ) : (
                                      <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-slate-100 text-slate-600 border border-slate-200">
                                        📜 Status Quo
                                      </span>
                                    )}
                                  </div>
                                  <p className="text-[11px] text-slate-500 mt-0.5">
                                    Pembagian Kewenangan: Pusat • Daerah Provinsi • Daerah Kabupaten/Kota
                                  </p>
                                </div>
                              </div>

                              <div className="flex items-center gap-2 self-end sm:self-center">
                                {hasSubProposal && (
                                  <span className="text-[11px] text-amber-800 font-semibold bg-amber-100/80 px-2 py-0.5 rounded-lg border border-amber-200">
                                    {usulanKLForSub.length} K/L • {usulanDaerahForSub.length} Pemda
                                  </span>
                                )}
                                <button
                                  type="button"
                                  className="p-1 rounded-lg bg-white border border-slate-200 text-slate-500 hover:text-slate-800"
                                >
                                  {isSubExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                                </button>
                              </div>
                            </div>

                            {/* SUB-URUSAN EXPANDED: 3-COLUMN SIDE-BY-SIDE MATRIX */}
                            {isSubExpanded && (
                              <div className="p-4 sm:p-5 bg-slate-50/40">
                                <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                                  {/* KOLOM 1: NASKAH EKSISTING UU 23/2014 */}
                                  <div className="space-y-3 bg-white p-4 rounded-2xl border border-slate-200 shadow-2xs">
                                    <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                                      <span className="text-xs font-black text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                                        <BookOpen size={14} className="text-blue-600" />
                                        1. Naskah Eksisting UU 23
                                      </span>
                                      <span className="text-[10px] px-2 py-0.5 bg-blue-50 text-blue-800 border border-blue-200 font-bold rounded">
                                        Otentik BPK RI
                                      </span>
                                    </div>

                                    {/* TIER PUSAT */}
                                    <div className="p-3 bg-slate-50 rounded-xl border border-slate-200 space-y-1.5">
                                      <div className="flex items-center justify-between">
                                        <span className="text-[11px] font-bold text-slate-800 flex items-center gap-1">
                                          🏛️ Kewenangan Pusat:
                                        </span>
                                      </div>
                                      <p className="text-xs text-slate-700 leading-relaxed font-serif">
                                        {sub.kewenangan_eksisting.pusat.teks_umum || '-'}
                                      </p>
                                      {sub.kewenangan_eksisting.pusat.butir?.length > 0 && (
                                        <ul className="text-xs text-slate-600 space-y-1 list-disc list-inside pt-1 font-serif">
                                          {sub.kewenangan_eksisting.pusat.butir.map((b, i) => (
                                            <li key={i}><strong className="text-slate-800">{b.huruf}.</strong> {b.teks}</li>
                                          ))}
                                        </ul>
                                      )}
                                    </div>

                                    {/* TIER PROVINSI */}
                                    <div className="p-3 bg-indigo-50/50 rounded-xl border border-indigo-200/70 space-y-1.5">
                                      <div className="flex items-center justify-between">
                                        <span className="text-[11px] font-bold text-indigo-950 flex items-center gap-1">
                                          🏢 Kewenangan Daerah Provinsi:
                                        </span>
                                      </div>
                                      <p className="text-xs text-slate-700 leading-relaxed font-serif">
                                        {sub.kewenangan_eksisting.provinsi.teks_umum || '-'}
                                      </p>
                                      {sub.kewenangan_eksisting.provinsi.butir?.length > 0 && (
                                        <ul className="text-xs text-slate-600 space-y-1 list-disc list-inside pt-1 font-serif">
                                          {sub.kewenangan_eksisting.provinsi.butir.map((b, i) => (
                                            <li key={i}><strong className="text-indigo-950">{b.huruf}.</strong> {b.teks}</li>
                                          ))}
                                        </ul>
                                      )}
                                    </div>

                                    {/* TIER KAB/KOTA */}
                                    <div className="p-3 bg-emerald-50/50 rounded-xl border border-emerald-200/70 space-y-1.5">
                                      <div className="flex items-center justify-between">
                                        <span className="text-[11px] font-bold text-emerald-950 flex items-center gap-1">
                                          🏡 Kewenangan Daerah Kab/Kota:
                                        </span>
                                      </div>
                                      <p className="text-xs text-slate-700 leading-relaxed font-serif">
                                        {sub.kewenangan_eksisting.kab_kota.teks_umum || '-'}
                                      </p>
                                      {sub.kewenangan_eksisting.kab_kota.butir?.length > 0 && (
                                        <ul className="text-xs text-slate-600 space-y-1 list-disc list-inside pt-1 font-serif">
                                          {sub.kewenangan_eksisting.kab_kota.butir.map((b, i) => (
                                            <li key={i}><strong className="text-emerald-950">{b.huruf}.</strong> {b.teks}</li>
                                          ))}
                                        </ul>
                                      )}
                                    </div>
                                  </div>

                                  {/* KOLOM 2: USULAN KEMENTERIAN / LEMBAGA */}
                                  <div className="space-y-3 bg-white p-4 rounded-2xl border border-slate-200 shadow-2xs">
                                    <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                                      <span className="text-xs font-black text-amber-950 uppercase tracking-wider flex items-center gap-1.5">
                                        <Scale size={14} className="text-amber-600" />
                                        2. Masukan K/L Teknis
                                      </span>
                                      <span className="text-[10px] px-2 py-0.5 bg-amber-50 text-amber-800 border border-amber-200 font-bold rounded">
                                        {usulanKLForSub.length} Masukan
                                      </span>
                                    </div>

                                    {usulanKLForSub.length === 0 ? (
                                      <div className="p-6 rounded-xl border border-dashed border-slate-200 text-center space-y-1.5 bg-slate-50/50 my-auto">
                                        <span className="text-xs text-slate-400 italic block">
                                          Status Quo: Belum ada usulan perubahan kewenangan dari K/L untuk sub-urusan ini.
                                        </span>
                                        <span className="text-[10px] text-slate-400">
                                          Kewenangan berlaku sesuai teks eksisting UU 23/2014.
                                        </span>
                                      </div>
                                    ) : (
                                      <div className="space-y-3 max-h-[500px] overflow-y-auto pr-1">
                                        {usulanKLForSub.map((kl, kIdx) => {
                                          const tag = getDimensiTag(kl.substansi, (kl.rekomendasi || '') + ' ' + (kl.permasalahan || ''), bidang.nama_bidang);
                                          const gdriveUrl = kl.file_url || kl.source_metadata?.gdrive_view_url || kl.source_metadata?.source_url;
                                          const fileName = kl.file_name || kl.source_metadata?.filename || `Masukan ${kl.instansi}`;

                                          return (
                                            <div key={kIdx} className="p-3.5 bg-amber-50/40 rounded-xl border border-amber-200/80 space-y-2 text-xs">
                                              <div className="flex items-center justify-between gap-2 flex-wrap">
                                                <span className="font-black text-amber-950 flex items-center gap-1.5">
                                                  <Building2 size={13} className="text-amber-700 shrink-0" />
                                                  {kl.instansi}
                                                </span>
                                                <span className={cn("px-2 py-0.5 rounded text-[9px] font-bold border", tag.badgeClass)}>
                                                  {tag.label}
                                                </span>
                                              </div>

                                              <div className="font-bold text-slate-900">
                                                {kl.substansi}
                                              </div>

                                              {kl.permasalahan && (
                                                <div className="text-slate-600 bg-white p-2 rounded-lg border border-amber-100 leading-relaxed text-[11.5px]">
                                                  <strong className="text-slate-800 block text-[10.5px] uppercase tracking-wider text-amber-900 mb-0.5">Permasalahan Lapangan:</strong>
                                                  {renderFormattedLegalHtml(kl.permasalahan)}
                                                </div>
                                              )}

                                              {kl.rekomendasi && (
                                                <div className="text-slate-800 bg-amber-100/50 p-2.5 rounded-lg border border-amber-200 leading-relaxed text-[11.5px]">
                                                  <strong className="text-amber-950 block text-[10.5px] uppercase tracking-wider mb-0.5">Rekomendasi / Rumusan Baru:</strong>
                                                  {renderFormattedLegalHtml(kl.rekomendasi)}
                                                </div>
                                              )}

                                              {gdriveUrl && (
                                                <div className="pt-1 flex items-center justify-between text-[10.5px] border-t border-amber-200/60">
                                                  <span className="text-slate-500 truncate max-w-[170px]" title={fileName}>
                                                    📄 {fileName}
                                                  </span>
                                                  <a
                                                    href={gdriveUrl}
                                                    target="_blank"
                                                    rel="noreferrer"
                                                    className="px-2 py-0.5 bg-amber-600 hover:bg-amber-700 text-white rounded font-bold text-[10px] flex items-center gap-1 transition-all"
                                                  >
                                                    Buka Berkas 🔗
                                                  </a>
                                                </div>
                                              )}
                                            </div>
                                          );
                                        })}
                                      </div>
                                    )}
                                  </div>

                                  {/* KOLOM 3: USULAN PEMERINTAH DAERAH (16 PEMDA) */}
                                  <div className="space-y-3 bg-white p-4 rounded-2xl border border-slate-200 shadow-2xs">
                                    <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                                      <span className="text-xs font-black text-emerald-950 uppercase tracking-wider flex items-center gap-1.5">
                                        <Building2 size={14} className="text-emerald-600" />
                                        3. Masukan Pemda (16 Daerah)
                                      </span>
                                      <span className="text-[10px] px-2 py-0.5 bg-emerald-50 text-emerald-800 border border-emerald-200 font-bold rounded">
                                        {usulanDaerahForSub.length} Masukan
                                      </span>
                                    </div>

                                    {usulanDaerahForSub.length === 0 ? (
                                      <div className="p-6 rounded-xl border border-dashed border-slate-200 text-center space-y-1.5 bg-slate-50/50 my-auto">
                                        <span className="text-xs text-slate-400 italic block">
                                          Status Quo: Belum ada usulan perubahan kewenangan dari Pemda untuk sub-urusan ini.
                                        </span>
                                        <span className="text-[10px] text-slate-400">
                                          Kewenangan berlaku sesuai teks eksisting UU 23/2014.
                                        </span>
                                      </div>
                                    ) : (
                                      <div className="space-y-3 max-h-[500px] overflow-y-auto pr-1">
                                        {usulanDaerahForSub.map((da, dIdx) => {
                                          const tag = getDimensiTag(da.substansi, (da.rekomendasi || '') + ' ' + (da.permasalahan || ''), bidang.nama_bidang);
                                          const gdriveUrl = da.file_url || da.source_metadata?.gdrive_view_url || da.source_metadata?.source_url;
                                          const fileName = da.file_name || da.source_metadata?.filename || `Masukan ${da.daerah || da.daerah_nama}`;
                                          const hasBold = (da.rekomendasi && da.rekomendasi.includes('**')) || (da.permasalahan && da.permasalahan.includes('**'));

                                          return (
                                            <div key={dIdx} className="p-3.5 bg-emerald-50/40 rounded-xl border border-emerald-200/80 space-y-2 text-xs">
                                              <div className="flex items-center justify-between gap-2 flex-wrap">
                                                <span className="font-black text-emerald-950 flex items-center gap-1.5">
                                                  <Building2 size={13} className="text-emerald-700 shrink-0" />
                                                  {da.daerah || da.daerah_nama}
                                                </span>
                                                <div className="flex items-center gap-1">
                                                  <span className={cn("px-2 py-0.5 rounded text-[9px] font-bold border", tag.badgeClass)}>
                                                    {tag.label}
                                                  </span>
                                                  {hasBold && (
                                                    <span className="px-1.5 py-0.5 bg-amber-100 text-amber-900 border border-amber-300 rounded text-[9px] font-extrabold flex items-center gap-0.5">
                                                      <Sparkles size={10} className="text-amber-700" />
                                                      Usulan Baru
                                                    </span>
                                                  )}
                                                </div>
                                              </div>

                                               <div className="font-bold text-slate-900">
                                                 {da.substansi || (da as any).pokok_substansi || '-'}
                                               </div>

                                              {da.permasalahan && (
                                                <div className="text-slate-600 bg-white p-2 rounded-lg border border-emerald-100 leading-relaxed text-[11.5px] font-serif">
                                                  <strong className="text-slate-800 block text-[10.5px] uppercase tracking-wider text-emerald-900 mb-0.5">Permasalahan Daerah:</strong>
                                                  {renderFormattedLegalHtml(da.permasalahan)}
                                                </div>
                                              )}

                                              {da.rekomendasi && (
                                                <div className="text-slate-800 bg-emerald-100/50 p-2.5 rounded-lg border border-emerald-200 leading-relaxed text-[11.5px] font-serif">
                                                  <strong className="text-emerald-950 block text-[10.5px] uppercase tracking-wider mb-0.5">Rekomendasi / Redaksional:</strong>
                                                  {renderFormattedLegalHtml(da.rekomendasi)}
                                                </div>
                                              )}

                                              {gdriveUrl && (
                                                <div className="pt-1 flex items-center justify-between text-[10.5px] border-t border-emerald-200/60">
                                                  <span className="text-slate-500 truncate max-w-[170px]" title={fileName}>
                                                    📄 {fileName}
                                                  </span>
                                                  <a
                                                    href={gdriveUrl}
                                                    target="_blank"
                                                    rel="noreferrer"
                                                    className="px-2 py-0.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded font-bold text-[10px] flex items-center gap-1 transition-all"
                                                  >
                                                    Buka Berkas 🔗
                                                  </a>
                                                </div>
                                              )}
                                            </div>
                                          );
                                        })}
                                      </div>
                                    )}
                                  </div>
                                </div>
                              </div>
                            )}
                          </div>
                        );
                      })
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* MODAL INPUT USULAN BARU */}
      {isSubmitModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-3xl max-w-2xl w-full p-6 sm:p-7 space-y-5 shadow-2xl border border-slate-100 my-8">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-xl bg-blue-600 flex items-center justify-center text-white">
                  <Plus size={18} />
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-900">Formulir Masukan Lampiran Urusan UU 23</h3>
                  <p className="text-xs text-slate-500">Kirim usulan perubahan pembagian urusan ke Meja Kurasi Analis Ditjen Bangda</p>
                </div>
              </div>
              <button
                onClick={() => setIsSubmitModalOpen(false)}
                className="p-1.5 rounded-xl hover:bg-slate-100 text-slate-400 hover:text-slate-600"
              >
                <X size={18} />
              </button>
            </div>

            {submitSuccessMsg ? (
              <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 p-6 rounded-2xl text-center space-y-2">
                <CheckCircle2 size={36} className="text-emerald-600 mx-auto" />
                <h4 className="font-bold text-sm">Usulan Berhasil Diajukan!</h4>
                <p className="text-xs">{submitSuccessMsg}</p>
              </div>
            ) : (
              <form onSubmit={handleSubmitProposal} className="space-y-4 text-xs">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">Instansi Pengusul</label>
                    <input
                      type="text"
                      required
                      placeholder="Contoh: Pemprov Jawa Barat / Kemenaker"
                      value={submitForm.instansi_pengusul}
                      onChange={(e) => setSubmitForm({ ...submitForm, instansi_pengusul: e.target.value })}
                      className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-blue-500"
                    />
                  </div>

                  <div>
                    <label className="font-bold text-slate-700 block mb-1">Tipe Pengusul</label>
                    <select
                      value={submitForm.tipe_instansi}
                      onChange={(e) => setSubmitForm({ ...submitForm, tipe_instansi: e.target.value })}
                      className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-blue-500 font-medium"
                    >
                      <option value="PEMPROV">Pemerintah Provinsi (Pemprov)</option>
                      <option value="PEMKAB">Pemerintah Kabupaten (Pemkab)</option>
                      <option value="PEMKOT">Pemerintah Kota (Pemkot)</option>
                      <option value="KEMENTERIAN">Kementerian / Lembaga Teknis</option>
                      <option value="ASOSIASI">Asosiasi Pemda (APPSI/APEKSI/APKASI)</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">Nomor Surat Pengantar Resmi</label>
                    <input
                      type="text"
                      required
                      placeholder="Contoh: 100.2.1/542/Bappeda"
                      value={submitForm.nomor_surat_pengantar}
                      onChange={(e) => setSubmitForm({ ...submitForm, nomor_surat_pengantar: e.target.value })}
                      className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-blue-500"
                    />
                  </div>

                  <div>
                    <label className="font-bold text-slate-700 block mb-1">Bidang Urusan Terkait</label>
                    <select
                      value={submitForm.bidang_kode}
                      onChange={(e) => setSubmitForm({ ...submitForm, bidang_kode: e.target.value })}
                      className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-blue-500 font-semibold"
                    >
                      {matriksData.map(b => (
                        <option key={b.kode} value={b.kode}>Bidang {b.kode}: {b.nama_bidang}</option>
                      ))}
                    </select>
                  </div>
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Nama Sub-Urusan / Matriks Sasaran</label>
                  <input
                    type="text"
                    required
                    placeholder="Contoh: Sub-Urusan Perlindungan Hutan / Penempatan Tenaga Kerja"
                    value={submitForm.nama_sub_urusan}
                    onChange={(e) => setSubmitForm({ ...submitForm, nama_sub_urusan: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-blue-500"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Permasalahan Lapangan / Justifikasi</label>
                  <textarea
                    rows={3}
                    required
                    placeholder="Uraikan kendala operasional, tumpang tindih regulasi, atau kebutuhan penyesuaian kewenangan..."
                    value={submitForm.permasalahan_lapangan}
                    onChange={(e) => setSubmitForm({ ...submitForm, permasalahan_lapangan: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-blue-500 leading-relaxed"
                  />
                </div>

                <div>
                  <label className="font-bold text-slate-700 block mb-1">Usulan Rumusan / Rekomendasi Redaksional Baru</label>
                  <textarea
                    rows={3}
                    required
                    placeholder="Tuliskan rumusan redaksional pembagian kewenangan yang diusulkan..."
                    value={submitForm.usulan_rekomendasi_redaksional}
                    onChange={(e) => setSubmitForm({ ...submitForm, usulan_rekomendasi_redaksional: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-blue-500 leading-relaxed font-serif"
                  />
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="font-bold text-slate-700 block mb-1">Tipologi Usulan</label>
                    <select
                      value={submitForm.tipologi_perubahan}
                      onChange={(e) => setSubmitForm({ ...submitForm, tipologi_perubahan: e.target.value })}
                      className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-blue-500 font-medium"
                    >
                      <option value="REFORMULASI">Reformulasi Redaksional Norma</option>
                      <option value="PENAMBAHAN_SUB_URUSAN">Penambahan Sub-Urusan Baru</option>
                      <option value="PENYERAHAN_KEWENANGAN">Penyerahan/Peralihan Kewenangan</option>
                      <option value="PENYEMPURNAAN_NSPK">Harmonisasi Regulasi NSPK</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-bold text-slate-700 block mb-1">Tautan / Link Berkas Pendukung (GDrive/PDF)</label>
                    <input
                      type="url"
                      placeholder="https://drive.google.com/..."
                      value={submitForm.file_surat_url}
                      onChange={(e) => setSubmitForm({ ...submitForm, file_surat_url: e.target.value })}
                      className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:ring-2 focus:ring-blue-500"
                    />
                  </div>
                </div>

                <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-100">
                  <button
                    type="button"
                    onClick={() => setIsSubmitModalOpen(false)}
                    className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl font-bold"
                  >
                    Batal
                  </button>
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="px-5 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl font-bold shadow-md flex items-center gap-1.5 disabled:opacity-50"
                  >
                    {isSubmitting ? (
                      <RefreshCw size={14} className="animate-spin" />
                    ) : (
                      <Send size={14} />
                    )}
                    <span>{isSubmitting ? 'Mengirim...' : 'Kirim Usulan'}</span>
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
