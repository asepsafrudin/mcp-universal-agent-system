import React, { useState, useEffect, useMemo } from 'react';
import axios from 'axios';
import { 
  Building2, Search, Filter, Plus, ExternalLink, Download, 
  ChevronDown, ChevronRight, CheckCircle2, AlertCircle, Edit3,
  BookOpen, Sparkles, Scale, Info, RefreshCw, Layers, Send, X,
  Check, FileText, ArrowRight, ShieldCheck, Landmark
} from 'lucide-react';
import { cn } from '../../lib/utils';
import { InventarisBangdaItem, LaporanSesditjenData, getSubditMapping, SOTK_BANGDA_MASTER } from './types';

// Import Lampiran Sub-Urusan Map
import lampiranSubUrusanData from './lampiran_sub_urusan_map.json';

const LAMPIRAN_SUB_MAP: Record<string, string[]> = lampiranSubUrusanData as Record<string, string[]>;

export const getSubUrusanByBidang = (bidang: string): string[] => {
  if (!bidang) return [];
  const normalized = bidang.trim().toUpperCase();
  // Exact match
  if (LAMPIRAN_SUB_MAP[normalized]) {
    return LAMPIRAN_SUB_MAP[normalized];
  }
  // Partial search
  const foundKey = Object.keys(LAMPIRAN_SUB_MAP).find(k => 
    normalized.includes(k) || k.includes(normalized)
  );
  if (foundKey) {
    return LAMPIRAN_SUB_MAP[foundKey];
  }
  return [];
};

export const cleanProblemText = (text: string | undefined | null): string => {
  if (!text) return '';
  return text
    .replace(/^permasalahan\s+(umum\s+)?(di\s+)?tingkat\s+pusat\s*:\s*/i, '')
    .replace(/^permasalahan\s+(umum\s+)?(di\s+)?tingkat\s+daerah\s*:\s*/i, '')
    .replace(/^permasalahan\s+(pusat|daerah)\s*:\s*/i, '')
    .replace(/^masukan\s+tingkat\s+(pusat|daerah)\s*:\s*/i, '')
    .trim();
};

// Definisi 3 Kategori Klasifikasi Urusan Konkuren & Pembagian Bidang Resmi Berdasarkan UU No. 23 Tahun 2014 (Pasal 11 & 12)
export interface KonkurenCategoryInfo {
  id: string;
  label: string;
  pasal: string;
  badge_color: string;
  bidang_list: string[];
}

export const KONKUREN_CATEGORIES: KonkurenCategoryInfo[] = [
  {
    id: 'Urusan Wajib Pelayanan Dasar',
    label: 'Urusan Wajib Pelayanan Dasar',
    pasal: 'Pasal 12 ayat (1) UU 23/2014',
    badge_color: 'bg-rose-100 text-rose-800 border-rose-300',
    bidang_list: [
      'Pendidikan',
      'Kesehatan',
      'Pekerjaan Umum dan Penataan Ruang',
      'Perumahan Rakyat dan Kawasan Permukiman',
      'Ketenteraman, Ketertiban Umum, dan Pelindungan Masyarakat',
      'Sosial'
    ]
  },
  {
    id: 'Urusan Wajib Bukan Pelayanan Dasar',
    label: 'Urusan Wajib Bukan Pelayanan Dasar',
    pasal: 'Pasal 12 ayat (2) UU 23/2014',
    badge_color: 'bg-amber-100 text-amber-800 border-amber-300',
    bidang_list: [
      'Tenaga Kerja',
      'Pemberdayaan Perempuan dan Perlindungan Anak',
      'Pangan',
      'Pertanahan',
      'Lingkungan Hidup',
      'Administrasi Kependudukan dan Pencatatan Sipil',
      'Pemberdayaan Masyarakat dan Desa',
      'Pengendalian Penduduk dan Keluarga Berencana',
      'Perhubungan',
      'Komunikasi dan Informatika',
      'Koperasi, Usaha Kecil, dan Menengah',
      'Penanaman Modal',
      'Kepemudaan dan Olahraga',
      'Statistik',
      'Persandian',
      'Kebudayaan',
      'Perpustakaan',
      'Kearsipan'
    ]
  },
  {
    id: 'Urusan Pilihan',
    label: 'Urusan Pilihan',
    pasal: 'Pasal 12 ayat (3) UU 23/2014',
    badge_color: 'bg-emerald-100 text-emerald-800 border-emerald-300',
    bidang_list: [
      'Kelautan dan Perikanan',
      'Pariwisata',
      'Pertanian',
      'Kehutanan',
      'Energi dan Sumber Daya Mineral',
      'Perdagangan',
      'Perindustrian',
      'Transmigrasi'
    ]
  }
];

export const getKonkurenInfo = (konkuren: string): KonkurenCategoryInfo => {
  const found = KONKUREN_CATEGORIES.find(c => 
    c.id.toLowerCase() === (konkuren || '').toLowerCase() || 
    c.label.toLowerCase() === (konkuren || '').toLowerCase() ||
    (konkuren || '').toLowerCase().includes(c.id.toLowerCase())
  );
  return found || KONKUREN_CATEGORIES[0];
};

export const getBidangListByKonkuren = (konkuren: string): string[] => {
  return getKonkurenInfo(konkuren).bidang_list;
};

const GOOGLE_FORM_EDIT_URL = "https://docs.google.com/forms/d/1zBlddN_HrFA811Kl5oBkrE-XhTPToGseXh7hplMS9es/edit?usp=drive_web&ouid=103918046770166022330";
const GOOGLE_FORM_VIEW_URL = "https://docs.google.com/forms/d/1zBlddN_HrFA811Kl5oBkrE-XhTPToGseXh7hplMS9es/viewform";

export default function DimSubditBangdaPage() {
  const [items, setItems] = useState<InventarisBangdaItem[]>([]);
  const [laporanSes, setLaporanSes] = useState<LaporanSesditjenData | null>(null);
  const [loading, setLoading] = useState(false);
  
  // View Modes: 'cards' | 'table' | 'laporan-ses'
  const [viewMode, setViewMode] = useState<'cards' | 'table' | 'laporan-ses'>('cards');
  const [selectedBidang, setSelectedBidang] = useState<string>('SEMUA');
  const [selectedSupd, setSelectedSupd] = useState<string>('SEMUA');
  const [selectedKonkuren, setSelectedKonkuren] = useState<string>('SEMUA');
  const [searchTerm, setSearchTerm] = useState<string>('');
  
  // Reverse Input Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [modalInputTab, setModalInputTab] = useState<'pusat' | 'daerah' | 'split'>('pusat');
  const [editingItem, setEditingItem] = useState<InventarisBangdaItem | null>(null);
  const [formData, setFormData] = useState({
    id: 0,
    email_address: 'analis.bangda@kemendagri.go.id',
    urusan_konkuren: 'Urusan Wajib Pelayanan Dasar',
    bidang_urusan: 'Pendidikan',
    sub_urusan: '',
    permasalahan_umum_pusat: '',
    kewenangan_pusat: '',
    nspk_pusat: '',
    alokasi_anggaran_pusat: '',
    permasalahan_umum_daerah: '',
    kewenangan_daerah: '',
    kebijakan_nspk_daerah: '',
    solusi_pusat: '',
    solusi_daerah: '',
    tindak_lanjut_pusat: '',
    tindak_lanjut_daerah: ''
  });
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [successToast, setSuccessToast] = useState<string | null>(null);

  // Daftar 32 Bidang Urusan untuk Form & Filter
  const BIDANG_LIST = [
    'Pendidikan', 'Kesehatan', 'Pekerjaan Umum dan Penataan Ruang', 
    'Perumahan Rakyat dan Kawasan Permukiman', 'Ketenteraman, Ketertiban Umum, dan Pelindungan Masyarakat', 
    'Sosial', 'Tenaga Kerja', 'Pemberdayaan Perempuan dan Perlindungan Anak', 'Pangan', 
    'Pertanahan', 'Lingkungan Hidup', 'Administrasi Kependudukan dan Pencatatan Sipil', 
    'Pemberdayaan Masyarakat dan Desa', 'Pengendalian Penduduk dan Keluarga Berencana', 
    'Perhubungan', 'Komunikasi dan Informatika', 'Koperasi, Usaha Kecil, dan Menengah', 
    'Penanaman Modal', 'Kepemudaan dan Olahraga', 'Statistik', 'Persandian', 
    'Kebudayaan', 'Perpustakaan', 'Kearsipan', 'Kelautan dan Perikanan', 'Pariwisata', 
    'Pertanian', 'Kehutanan', 'Energi dan Sumber Daya Mineral', 'Perdagangan', 'Perindustrian', 'Transmigrasi'
  ];

  const fetchData = async () => {
    try {
      setLoading(true);
      const [resInv, resSes] = await Promise.all([
        axios.get('/api/uu23/inventaris-bangda'),
        axios.get('/api/uu23/laporan-sesditjen').catch(() => ({ data: { data: null } }))
      ]);

      if (resInv.data && resInv.data.data) {
        setItems(resInv.data.data);
      }
      if (resSes.data && resSes.data.data) {
        setLaporanSes(resSes.data.data);
      }
    } catch (err) {
      console.error("Gagal memuat inventarisasi masalah subdit bangda:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  // State untuk kontrol input Sub-Urusan (Dependensi Lampiran UU 23)
  const [isCustomSubUrusan, setIsCustomSubUrusan] = useState(false);

  // 1. Daftar Bidang Urusan yang aktif berdasarkan Klasifikasi Urusan Konkuren (Tier 1 -> Tier 2)
  const availableBidangList = useMemo(() => {
    return getBidangListByKonkuren(formData.urusan_konkuren);
  }, [formData.urusan_konkuren]);

  // 2. Daftar Sub-Urusan Resmi Lampiran UU 23 berdasarkan Bidang Urusan yang aktif (Tier 2 -> Tier 3)
  const availableSubUrusanList = useMemo(() => {
    return getSubUrusanByBidang(formData.bidang_urusan);
  }, [formData.bidang_urusan]);

  // Handler saat Klasifikasi Urusan Konkuren berubah (Otomatis menyaring daftar Bidang Urusan yang aktif)
  const handleKonkurenChangeInForm = (newKonkuren: string) => {
    const bidangList = getBidangListByKonkuren(newKonkuren);
    const isCurrentBidangValid = bidangList.includes(formData.bidang_urusan);
    const newBidang = isCurrentBidangValid ? formData.bidang_urusan : (bidangList[0] || 'Pendidikan');
    const subs = getSubUrusanByBidang(newBidang);
    const defaultSub = subs.length > 0 ? subs[0] : 'Umum / Lintas Sub-Urusan';

    setIsCustomSubUrusan(false);
    setFormData(prev => ({
      ...prev,
      urusan_konkuren: newKonkuren,
      bidang_urusan: newBidang,
      sub_urusan: defaultSub
    }));
  };

  // Handler saat user mengganti bidang urusan di form
  const handleBidangChangeInForm = (newBidang: string) => {
    const subs = getSubUrusanByBidang(newBidang);
    const defaultSub = subs.length > 0 ? subs[0] : 'Umum / Lintas Sub-Urusan';
    setIsCustomSubUrusan(false);
    setFormData(prev => ({
      ...prev,
      bidang_urusan: newBidang,
      sub_urusan: defaultSub
    }));
  };

  const handleOpenCreateModal = () => {
    const defaultKonkuren = 'Urusan Wajib Pelayanan Dasar';
    const bidangList = getBidangListByKonkuren(defaultKonkuren);
    const defaultBidang = bidangList[0] || 'Pendidikan';
    const subs = getSubUrusanByBidang(defaultBidang);
    const defaultSub = subs.length > 0 ? subs[0] : 'Umum / Lintas Sub-Urusan';

    setEditingItem(null);
    setIsCustomSubUrusan(false);
    setModalInputTab('pusat');
    setFormData({
      id: 0,
      email_address: 'analis.bangda@kemendagri.go.id',
      urusan_konkuren: defaultKonkuren,
      bidang_urusan: defaultBidang,
      sub_urusan: defaultSub,
      permasalahan_umum_pusat: '',
      kewenangan_pusat: '',
      nspk_pusat: '',
      alokasi_anggaran_pusat: '',
      permasalahan_umum_daerah: '',
      kewenangan_daerah: '',
      kebijakan_nspk_daerah: '',
      solusi_pusat: '',
      solusi_daerah: '',
      tindak_lanjut_pusat: '',
      tindak_lanjut_daerah: ''
    });
    setIsModalOpen(true);
  };

  const handleOpenEditModal = (item: InventarisBangdaItem) => {
    const itemKonkuren = item.urusan_konkuren || 'Urusan Wajib Pelayanan Dasar';
    const validBidangList = getBidangListByKonkuren(itemKonkuren);
    const currentBidang = item.bidang_urusan && validBidangList.includes(item.bidang_urusan)
      ? item.bidang_urusan
      : (item.bidang_urusan || validBidangList[0]);
    const subs = getSubUrusanByBidang(currentBidang);
    const currentSub = item.sub_urusan || '';

    // Cek apakah sub-urusan ada dalam daftar resmi lampiran
    const isOfficial = subs.includes(currentSub) || currentSub === 'Umum / Lintas Sub-Urusan' || currentSub === '';
    setIsCustomSubUrusan(!isOfficial && Boolean(currentSub));
    setModalInputTab('pusat');

    setEditingItem(item);
    setFormData({
      id: item.id,
      email_address: 'analis.bangda@kemendagri.go.id',
      urusan_konkuren: itemKonkuren,
      bidang_urusan: currentBidang,
      sub_urusan: currentSub || (subs.length > 0 ? subs[0] : 'Umum / Lintas Sub-Urusan'),
      permasalahan_umum_pusat: item.permasalahan_pusat || '',
      kewenangan_pusat: item.kewenangan_pusat || '',
      nspk_pusat: item.nspk_pusat || '',
      alokasi_anggaran_pusat: item.anggaran_pusat || '',
      permasalahan_umum_daerah: item.permasalahan_daerah || '',
      kewenangan_daerah: item.kewenangan_daerah || '',
      kebijakan_nspk_daerah: item.nspk_daerah || '',
      solusi_pusat: item.solusi_pusat || '',
      solusi_daerah: item.solusi_daerah || '',
      tindak_lanjut_pusat: item.tindak_lanjut_pusat || '',
      tindak_lanjut_daerah: item.tindak_lanjut_daerah || ''
    });
    setIsModalOpen(true);
  };

  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setIsSubmitting(true);
      const payload = {
        ...formData,
        id: formData.id > 0 ? formData.id : undefined
      };
      const res = await axios.post('/api/uu23/inventaris-bangda/submit', payload);
      if (res.data && res.data.status === 'success') {
        setSuccessToast(res.data.message || 'Data berhasil disimpan!');
        setTimeout(() => setSuccessToast(null), 3500);
        setIsModalOpen(false);
        fetchData();
      }
    } catch (err) {
      console.error("Gagal submit kuesioner:", err);
      alert("Terjadi kesalahan saat menyimpan data kuesioner.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const filteredItems = useMemo(() => {
    return items.filter(item => {
      // Filter Bidang
      if (selectedBidang !== 'SEMUA') {
        if (!item.bidang_urusan.toLowerCase().includes(selectedBidang.toLowerCase())) return false;
      }

      // Filter SUPD
      if (selectedSupd !== 'SEMUA') {
        const mapping = getSubditMapping(item.bidang_urusan);
        if (!mapping.direktorat.toLowerCase().includes(selectedSupd.toLowerCase())) return false;
      }

      // Filter Konkuren
      if (selectedKonkuren !== 'SEMUA') {
        if (!item.urusan_konkuren.toLowerCase().includes(selectedKonkuren.toLowerCase())) return false;
      }

      // Search Term
      if (searchTerm) {
        const q = searchTerm.toLowerCase();
        return (
          item.bidang_urusan.toLowerCase().includes(q) ||
          item.sub_urusan.toLowerCase().includes(q) ||
          item.permasalahan_pusat.toLowerCase().includes(q) ||
          item.permasalahan_daerah.toLowerCase().includes(q) ||
          item.solusi_pusat.toLowerCase().includes(q) ||
          item.solusi_daerah.toLowerCase().includes(q)
        );
      }

      return true;
    });
  }, [items, selectedBidang, selectedSupd, selectedKonkuren, searchTerm]);

  // Statistik unik bidang terisi
  const uniqueBidangCount = useMemo(() => {
    return new Set(items.map(i => i.bidang_urusan.trim())).size;
  }, [items]);

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* SUCCESS TOAST NOTIFICATION */}
      {successToast && (
        <div className="fixed bottom-6 right-6 z-50 bg-emerald-700 text-white px-5 py-3.5 rounded-2xl shadow-2xl flex items-center gap-3 border border-emerald-500 animate-pulse">
          <CheckCircle2 size={20} className="text-emerald-200" />
          <span className="text-xs font-bold">{successToast}</span>
        </div>
      )}

      {/* EXECUTIVE SUMMARY BANNER */}
      <div className="bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white p-6 sm:p-7 rounded-3xl border border-indigo-500/30 shadow-xl relative overflow-hidden">
        <div className="absolute -right-12 -top-12 w-80 h-80 bg-indigo-500/10 rounded-full blur-3xl pointer-events-none" />

        <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-6 relative z-10">
          <div className="space-y-2 max-w-3xl">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="px-3 py-1 bg-indigo-500/20 text-indigo-300 border border-indigo-400/30 text-xs font-bold rounded-lg uppercase tracking-wider flex items-center gap-1.5">
                <Building2 size={14} className="text-indigo-400" />
                DIM Kuesioner Internal Ditjen Bina Bangda
              </span>
              <span className="px-3 py-1 bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-xs font-semibold rounded-lg">
                Sumber: Google Form Resmi
              </span>
              <span className="px-3 py-1 bg-blue-500/20 text-blue-300 border border-blue-400/30 text-xs font-semibold rounded-lg">
                {items.length} Respon Subdit
              </span>
            </div>
            <h1 className="text-xl sm:text-2xl font-black tracking-tight text-white flex items-center gap-2.5">
              <Layers className="text-indigo-400 shrink-0" size={26} />
              Inventarisasi Masalah Implementasi UU 23/2014 (Subdit Bangda)
            </h1>
            <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
              Basis data inventarisasi masalah dan telaahan solusi hasil pengisian kuesioner oleh masing-masing Bagian dan Sub-Direktorat di lingkungan Ditjen Bina Pembangunan Daerah.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <button
              onClick={handleOpenCreateModal}
              className="px-4 py-2.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-bold transition-all shadow-md flex items-center gap-1.5 border border-indigo-400 hover:shadow-indigo-500/25"
            >
              <Plus size={16} />
              <span>Input / Koreksi Data Kuesioner</span>
            </button>
            <a
              href={GOOGLE_FORM_EDIT_URL}
              target="_blank"
              rel="noreferrer"
              className="px-3.5 py-2.5 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-xl text-xs font-semibold border border-slate-700 flex items-center gap-1.5 transition-all"
            >
              <ExternalLink size={14} />
              <span>Buka Google Form Asli</span>
            </a>
          </div>
        </div>

        {/* METADATA STRIP */}
        <div className="mt-6 pt-5 border-t border-slate-800 grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
          <div>
            <span className="text-slate-400 block text-[11px]">Total Respon Subdit:</span>
            <span className="font-bold text-white text-sm">{items.length} Respon Masalah</span>
            <span className="text-slate-400 block text-[10px]">Tingkat Pusat & Daerah</span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Cakupan Bidang Urusan:</span>
            <span className="font-bold text-indigo-300 text-sm">{uniqueBidangCount} Bidang Terpetakan</span>
            <span className="text-slate-400 block text-[10px]">Urusan Wajib Dasar, Non-Dasar & Pilihan</span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Direktorat Pengampu:</span>
            <span className="font-bold text-blue-300 text-sm">PEIPD, SUPD I–IV & Setdit</span>
            <span className="text-slate-400 block text-[10px]">Sesuai SOTK Ditjen Bangda</span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Fitur Reverse Input:</span>
            <span className="font-bold text-emerald-300 text-sm">Aktif (Live Sync)</span>
            <span className="text-slate-400 block text-[10px]">Koreksi Langsung di Frontend</span>
          </div>
        </div>
      </div>

      {/* FILTER CONTROLS & VIEW SWITCHER */}
      <div className="bg-white p-5 sm:p-6 rounded-3xl border border-slate-200 shadow-sm space-y-4">
        <div className="flex flex-col lg:flex-row gap-3 items-stretch lg:items-center justify-between">
          {/* SEARCH INPUT */}
          <div className="relative flex-1">
            <Search size={18} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Cari kata kunci permasalahan pusat, daerah, solusi, atau nama sub-urusan..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full pl-10 pr-4 py-2.5 bg-slate-50 border border-slate-200 rounded-xl text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white transition-all"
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

          {/* VIEW MODE TOGGLE */}
          <div className="inline-flex p-1 bg-slate-100 rounded-2xl border border-slate-200 self-end lg:self-center">
            <button
              onClick={() => setViewMode('cards')}
              className={cn(
                "px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5",
                viewMode === 'cards' ? "bg-indigo-600 text-white shadow-xs" : "text-slate-600 hover:text-slate-900"
              )}
            >
              <Layers size={14} />
              <span>Grid Respon</span>
            </button>
            <button
              onClick={() => setViewMode('table')}
              className={cn(
                "px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5",
                viewMode === 'table' ? "bg-indigo-600 text-white shadow-xs" : "text-slate-600 hover:text-slate-900"
              )}
            >
              <FileText size={14} />
              <span>Tabel Matriks</span>
            </button>
            <button
              onClick={() => setViewMode('laporan-ses')}
              className={cn(
                "px-3.5 py-1.5 text-xs font-bold rounded-xl transition-all flex items-center gap-1.5",
                viewMode === 'laporan-ses' ? "bg-indigo-600 text-white shadow-xs" : "text-slate-600 hover:text-slate-900"
              )}
            >
              <BookOpen size={14} />
              <span>Naskah 5 BAB</span>
            </button>
          </div>
        </div>

        {/* DROPDOWN FILTERS */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-slate-100">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="text-xs font-bold text-slate-700 flex items-center gap-1">
              <Filter size={13} className="text-indigo-600" />
              Filter Data:
            </span>

            <select
              value={selectedBidang}
              onChange={(e) => setSelectedBidang(e.target.value)}
              className="px-3 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="SEMUA">Semua Bidang Urusan</option>
              {BIDANG_LIST.map((b, idx) => (
                <option key={idx} value={b}>{b}</option>
              ))}
            </select>

            <select
              value={selectedSupd}
              onChange={(e) => setSelectedSupd(e.target.value)}
              className="px-3 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="SEMUA">Semua Dit. Pembina</option>
              <option value="PEIPD">Dit. PEIPD (Perencanaan/Evaluasi)</option>
              <option value="SUPD I">Dit. SUPD I (Perekonomian & SDA)</option>
              <option value="SUPD II">Dit. SUPD II (Sarpras & Infrastruktur)</option>
              <option value="SUPD III">Dit. SUPD III (PMK & Kesra)</option>
              <option value="SUPD IV">Dit. SUPD IV (Pemerintahan & Desa)</option>
              <option value="Sekretariat">Sekretariat Ditjen</option>
            </select>

            <select
              value={selectedKonkuren}
              onChange={(e) => setSelectedKonkuren(e.target.value)}
              className="px-3 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-bold text-slate-700 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="SEMUA">Semua Jenis Urusan</option>
              <option value="Pelayanan Dasar">Wajib Pelayanan Dasar</option>
              <option value="Bukan Pelayanan Dasar">Wajib Non-Pelayanan Dasar</option>
              <option value="Pilihan">Urusan Pilihan</option>
            </select>
          </div>

          <span className="text-xs text-slate-500 font-semibold">
            Menampilkan <strong>{filteredItems.length}</strong> dari {items.length} data respon
          </span>
        </div>
      </div>

      {/* CONTENT: VIEW MODE 1 - CARDS */}
      {viewMode === 'cards' && (
        <div className="space-y-4">
          {loading ? (
            <div className="bg-white p-12 text-center rounded-3xl border border-slate-200 shadow-sm space-y-3">
              <div className="w-8 h-8 border-3 border-indigo-600 border-t-transparent rounded-full animate-spin mx-auto" />
              <p className="text-sm font-semibold text-slate-600">Memuat data kuesioner subdit Ditjen Bina Bangda...</p>
            </div>
          ) : filteredItems.length === 0 ? (
            <div className="bg-white p-12 text-center rounded-3xl border border-slate-200 shadow-sm space-y-2">
              <Info size={32} className="mx-auto text-slate-400" />
              <h3 className="text-base font-bold text-slate-800">Tidak ada respon yang cocok</h3>
              <p className="text-xs text-slate-500">Sesuaikan filter pencarian, bidang urusan, atau direktorat pembina.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4">
              {filteredItems.map((item) => {
                const supd = getSubditMapping(item.bidang_urusan);

                return (
                  <div 
                    key={item.id}
                    className="bg-white rounded-3xl border border-slate-200 hover:border-indigo-300 shadow-sm p-5 sm:p-6 space-y-4 transition-all duration-200"
                  >
                    {/* CARD HEADER */}
                    <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 pb-3 border-b border-slate-100">
                      <div className="flex items-center gap-3">
                        <div className="w-9 h-9 rounded-xl bg-indigo-50 border border-indigo-200 text-indigo-700 font-black text-xs flex items-center justify-center shrink-0">
                          #{item.id}
                        </div>
                        <div>
                          <div className="flex items-center gap-2 flex-wrap">
                            <h3 className="font-extrabold text-slate-900 text-sm sm:text-base">
                              {item.bidang_urusan}
                            </h3>
                            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-indigo-100 text-indigo-800 border border-indigo-200">
                              {item.urusan_konkuren}
                            </span>
                            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-slate-100 text-slate-700 border border-slate-200">
                              {supd.direktorat} ({supd.subdit})
                            </span>
                          </div>
                          <p className="text-xs text-slate-500 mt-0.5">
                            Sub-Urusan Sasaran: <strong className="text-slate-800">{item.sub_urusan || 'Umum / Lintas Sub-Urusan'}</strong>
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-2 self-end sm:self-center">
                        <button
                          onClick={() => handleOpenEditModal(item)}
                          className="px-3 py-1.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 shadow-2xs"
                        >
                          <Edit3 size={13} />
                          <span>Koreksi / Edit</span>
                        </button>
                      </div>
                    </div>

                    {/* DUAL-TIER FEEDBACK: PUSAT VS DAERAH */}
                    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                      {/* TIER PUSAT */}
                      <div className="p-4 bg-amber-50/40 rounded-2xl border border-amber-200/80 space-y-3">
                        <div className="flex items-center justify-between pb-2 border-b border-amber-200/60">
                          <span className="text-xs font-black text-amber-950 uppercase tracking-wider flex items-center gap-1.5">
                            <Landmark size={14} className="text-amber-700" />
                            Permasalahan Tingkat Pusat (K/L & Regulasi)
                          </span>
                        </div>

                        {item.permasalahan_pusat ? (
                          <div className="space-y-2 text-xs">
                            <div className="text-slate-700 bg-white p-3 rounded-xl border border-amber-200/60 leading-relaxed font-serif shadow-2xs">
                              {cleanProblemText(item.permasalahan_pusat)}
                            </div>

                            {item.kewenangan_pusat && (
                              <div className="text-slate-600 text-[11.5px] leading-relaxed bg-amber-50/50 p-2 rounded-lg border border-amber-200/40">
                                <strong className="text-amber-900 font-semibold">Kewenangan Pusat:</strong> {item.kewenangan_pusat}
                              </div>
                            )}

                            {item.solusi_pusat && (
                              <div className="text-slate-800 bg-amber-100/70 p-2.5 rounded-xl border border-amber-200 text-[11.5px] leading-relaxed">
                                <strong className="text-amber-950 block text-[10.5px] uppercase tracking-wider mb-0.5">💡 Rekomendasi Solusi & Harmonisasi Regulasi:</strong>
                                {item.solusi_pusat}
                              </div>
                            )}
                          </div>
                        ) : (
                          <span className="text-xs text-slate-400 italic block py-2">
                            Tidak terdapat catatan permasalahan di tingkat pusat.
                          </span>
                        )}
                      </div>

                      {/* TIER DAERAH */}
                      <div className="p-4 bg-emerald-50/40 rounded-2xl border border-emerald-200/80 space-y-3">
                        <div className="flex items-center justify-between pb-2 border-b border-emerald-200/60">
                          <span className="text-xs font-black text-emerald-950 uppercase tracking-wider flex items-center gap-1.5">
                            <Building2 size={14} className="text-emerald-700" />
                            Permasalahan Tingkat Daerah (Provinsi / Kab-Kota)
                          </span>
                        </div>

                        {item.permasalahan_daerah ? (
                          <div className="space-y-2 text-xs">
                            <div className="text-slate-700 bg-white p-3 rounded-xl border border-emerald-200/60 leading-relaxed font-serif shadow-2xs">
                              {cleanProblemText(item.permasalahan_daerah)}
                            </div>

                            {item.kewenangan_daerah && (
                              <div className="text-slate-600 text-[11.5px] leading-relaxed bg-emerald-50/50 p-2 rounded-lg border border-emerald-200/40">
                                <strong className="text-emerald-900 font-semibold">Kewenangan Daerah:</strong> {item.kewenangan_daerah}
                              </div>
                            )}

                            {item.solusi_daerah && (
                              <div className="text-slate-800 bg-emerald-100/70 p-2.5 rounded-xl border border-emerald-200 text-[11.5px] leading-relaxed">
                                <strong className="text-emerald-950 block text-[10.5px] uppercase tracking-wider mb-0.5">💡 Rekomendasi Solusi & Pembinaan Daerah:</strong>
                                {item.solusi_daerah}
                              </div>
                            )}
                          </div>
                        ) : (
                          <span className="text-xs text-slate-400 italic block py-2">
                            Tidak terdapat catatan permasalahan di tingkat daerah.
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* CONTENT: VIEW MODE 2 - TABLE */}
      {viewMode === 'table' && (
        <div className="bg-white rounded-3xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="bg-slate-900 text-white font-bold border-b border-slate-800">
                  <th className="p-4 w-14 text-center">ID</th>
                  <th className="p-4 w-48">Bidang & Urusan</th>
                  <th className="p-4 w-48">Sub-Urusan</th>
                  <th className="p-4">Permasalahan Pusat</th>
                  <th className="p-4">Permasalahan Daerah</th>
                  <th className="p-4 w-24 text-center">Aksi</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredItems.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50 transition-colors">
                    <td className="p-4 text-center font-bold text-slate-500">#{item.id}</td>
                    <td className="p-4">
                      <div className="font-bold text-slate-900">{item.bidang_urusan}</div>
                      <div className="text-[10px] text-indigo-600 font-semibold">{item.urusan_konkuren}</div>
                    </td>
                    <td className="p-4 font-semibold text-slate-700">
                      {item.sub_urusan || '-'}
                    </td>
                    <td className="p-4 text-slate-600 leading-relaxed max-w-xs font-serif text-[11.5px]">
                      {item.permasalahan_pusat ? (
                        <div className="line-clamp-3" title={item.permasalahan_pusat}>
                          {item.permasalahan_pusat}
                        </div>
                      ) : (
                        <span className="text-slate-400 italic">-</span>
                      )}
                    </td>
                    <td className="p-4 text-slate-600 leading-relaxed max-w-xs font-serif text-[11.5px]">
                      {item.permasalahan_daerah ? (
                        <div className="line-clamp-3" title={item.permasalahan_daerah}>
                          {item.permasalahan_daerah}
                        </div>
                      ) : (
                        <span className="text-slate-400 italic">-</span>
                      )}
                    </td>
                    <td className="p-4 text-center">
                      <button
                        onClick={() => handleOpenEditModal(item)}
                        className="px-2.5 py-1 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 rounded-lg font-bold text-[11px] border border-indigo-200"
                      >
                        Edit
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* CONTENT: VIEW MODE 3 - LAPORAN RESMI 5 BAB */}
      {viewMode === 'laporan-ses' && laporanSes && (
        <div className="bg-white rounded-3xl border border-slate-200 shadow-sm p-6 sm:p-8 space-y-8">
          {/* LAPORAN HEADER */}
          <div className="text-center space-y-2 pb-6 border-b border-slate-200">
            <span className="px-3 py-1 bg-blue-100 text-blue-800 font-bold text-xs rounded-full uppercase">
              Dokumen Resmi Hasil Pengolahan Kuesioner
            </span>
            <h2 className="text-xl sm:text-2xl font-black text-slate-900 max-w-2xl mx-auto tracking-tight">
              {laporanSes.judul}
            </h2>
            <div className="text-xs text-slate-600 space-y-0.5 pt-2">
              <p>Kepada: <strong>{laporanSes.kepada}</strong></p>
              <p>Penyusun: <strong>{laporanSes.penyusun}</strong> • Tanggal: <strong>{laporanSes.tanggal}</strong></p>
            </div>
          </div>

          {/* BAB-BY-BAB READER */}
          <div className="space-y-6">
            {laporanSes.bab_list.map((bab, bIdx) => (
              <div key={bIdx} className="p-5 sm:p-6 bg-slate-50 rounded-2xl border border-slate-200 space-y-3">
                <h3 className="font-extrabold text-slate-900 text-base flex items-center gap-2">
                  <BookOpen size={18} className="text-indigo-600" />
                  {bab.judul}
                </h3>
                <div className="space-y-2 text-xs sm:text-sm text-slate-700 leading-relaxed font-serif">
                  {bab.paragraf.map((p, pIdx) => (
                    <p key={pIdx} className={cn(p.style.startsWith('List') && "pl-4 list-item list-disc")}>
                      {p.text}
                    </p>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* MODAL REVERSE INPUT / KOREKSI DATA KUESIONER */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-3xl max-w-4xl w-full p-6 sm:p-7 space-y-5 shadow-2xl border border-slate-100 my-8">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-2xl bg-indigo-600 flex items-center justify-center text-white shadow-md shadow-indigo-500/20">
                  <Edit3 size={18} />
                </div>
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    {formData.id > 0 ? `Koreksi Kuesioner Subdit (ID #${formData.id})` : 'Input Data Kuesioner Baru'}
                  </h3>
                  <p className="text-xs text-slate-500">
                    Form telaahan inventarisasi masalah dan rekomendasi implementasi UU 23/2014
                  </p>
                </div>
              </div>
              <button
                onClick={() => setIsModalOpen(false)}
                className="p-2 rounded-xl hover:bg-slate-100 text-slate-400 hover:text-slate-600 transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleFormSubmit} className="space-y-4 text-xs">
              {/* BAGIAN I: KLASIFIKASI & IDENTIFIKASI URUSAN (3-TIER CASCADING) */}
              <div className="p-4 bg-slate-50/80 rounded-2xl border border-slate-200/80 space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {/* TIER 1: KLASIFIKASI URUSAN KONKUREN */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="font-bold text-slate-700 block">
                        1. Klasifikasi Urusan Konkuren
                      </label>
                      <span className={cn(
                        "text-[9.5px] font-extrabold px-2 py-0.5 rounded-md border tracking-tight",
                        getKonkurenInfo(formData.urusan_konkuren).badge_color
                      )}>
                        ⚖️ {getKonkurenInfo(formData.urusan_konkuren).pasal}
                      </span>
                    </div>
                    <select
                      value={formData.urusan_konkuren}
                      onChange={(e) => handleKonkurenChangeInForm(e.target.value)}
                      className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl focus:ring-2 focus:ring-indigo-500 font-semibold text-slate-800"
                    >
                      {KONKUREN_CATEGORIES.map(cat => (
                        <option key={cat.id} value={cat.id}>
                          {cat.label} ({cat.bidang_list.length} Bidang)
                        </option>
                      ))}
                    </select>
                  </div>

                  {/* TIER 2: BIDANG URUSAN (TERFILTER OTOMATIS) */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="font-bold text-slate-700 block">
                        2. Bidang Urusan
                      </label>
                      <span className="text-[10px] text-indigo-600 font-semibold">
                        {availableBidangList.length} Bidang Aktif
                      </span>
                    </div>
                    <select
                      value={formData.bidang_urusan}
                      onChange={(e) => handleBidangChangeInForm(e.target.value)}
                      className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl focus:ring-2 focus:ring-indigo-500 font-semibold text-slate-800"
                    >
                      {availableBidangList.map((b, idx) => (
                        <option key={idx} value={b}>
                          {idx + 1}. {b}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* TIER 3: SUB-URUSAN SASARAN (LAMPIRAN UU 23) */}
                <div>
                  <div className="flex items-center justify-between mb-1">
                    <label className="font-bold text-slate-700 block">
                      3. Nama Sub-Urusan Sasaran
                    </label>
                    <span className="text-[10px] text-indigo-600 font-semibold flex items-center gap-1">
                      <Sparkles size={11} />
                      {availableSubUrusanList.length > 0 
                        ? `${availableSubUrusanList.length} Sub-Urusan Baku Lampiran UU 23` 
                        : 'Lintas Bidang'}
                    </span>
                  </div>

                  {!isCustomSubUrusan ? (
                    <select
                      value={formData.sub_urusan}
                      onChange={(e) => {
                        if (e.target.value === '__CUSTOM__') {
                          setIsCustomSubUrusan(true);
                          setFormData({ ...formData, sub_urusan: '' });
                        } else {
                          setFormData({ ...formData, sub_urusan: e.target.value });
                        }
                      }}
                      className="w-full px-3 py-2 bg-white border border-indigo-200 rounded-xl focus:ring-2 focus:ring-indigo-500 font-medium text-slate-800"
                    >
                      <option value="Umum / Lintas Sub-Urusan">Umum / Lintas Sub-Urusan</option>
                      {availableSubUrusanList.length > 0 && (
                        <optgroup label={`Sub-Urusan Lampiran UU 23 (${formData.bidang_urusan})`}>
                          {availableSubUrusanList.map((sub, idx) => (
                            <option key={idx} value={sub}>
                              {idx + 1}. {sub}
                            </option>
                          ))}
                        </optgroup>
                      )}
                      <option value="__CUSTOM__">✍️ + Input Manual / Usulan Sub-Urusan Baru...</option>
                    </select>
                  ) : (
                    <div className="flex gap-2">
                      <input
                        type="text"
                        required
                        placeholder="Ketikkan nama sub-urusan baru atau spesifik..."
                        value={formData.sub_urusan}
                        onChange={(e) => setFormData({ ...formData, sub_urusan: e.target.value })}
                        className="flex-1 px-3 py-2 bg-white border border-indigo-300 rounded-xl focus:ring-2 focus:ring-indigo-500 font-medium"
                      />
                      <button
                        type="button"
                        onClick={() => {
                          setIsCustomSubUrusan(false);
                          const subs = availableSubUrusanList;
                          setFormData({ ...formData, sub_urusan: subs.length > 0 ? subs[0] : 'Umum / Lintas Sub-Urusan' });
                        }}
                        className="px-3 py-2 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-xl text-xs font-semibold whitespace-nowrap"
                      >
                        Pilih dari Lampiran
                      </button>
                    </div>
                  )}
                </div>
              </div>

              {/* BAGIAN II: TAB SWITCHER UNTUK PEMISAHAN MASUKAN PUSAT & DAERAH */}
              <div className="space-y-3 pt-1">
                <div className="flex items-center justify-between border-b border-slate-200 pb-2">
                  <div className="flex items-center gap-1.5 p-1 bg-slate-100 rounded-xl border border-slate-200">
                    <button
                      type="button"
                      onClick={() => setModalInputTab('pusat')}
                      className={cn(
                        "px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center gap-2",
                        modalInputTab === 'pusat'
                          ? "bg-amber-600 text-white shadow-sm"
                          : "text-slate-600 hover:text-slate-900 hover:bg-slate-200/70"
                      )}
                    >
                      <Landmark size={14} />
                      <span>🏛️ Masukan Tingkat Pusat</span>
                      {(formData.permasalahan_umum_pusat || formData.solusi_pusat) && (
                        <span className="w-2 h-2 rounded-full bg-emerald-400" />
                      )}
                    </button>

                    <button
                      type="button"
                      onClick={() => setModalInputTab('daerah')}
                      className={cn(
                        "px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center gap-2",
                        modalInputTab === 'daerah'
                          ? "bg-emerald-600 text-white shadow-sm"
                          : "text-slate-600 hover:text-slate-900 hover:bg-slate-200/70"
                      )}
                    >
                      <Building2 size={14} />
                      <span>🏢 Masukan Tingkat Daerah</span>
                      {(formData.permasalahan_umum_daerah || formData.solusi_daerah) && (
                        <span className="w-2 h-2 rounded-full bg-emerald-400" />
                      )}
                    </button>

                    <button
                      type="button"
                      onClick={() => setModalInputTab('split')}
                      className={cn(
                        "px-3 py-1.5 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5",
                        modalInputTab === 'split'
                          ? "bg-indigo-600 text-white shadow-sm"
                          : "text-slate-500 hover:text-slate-800 hover:bg-slate-200/70"
                      )}
                    >
                      <Layers size={13} />
                      <span>Split View (Keduanya)</span>
                    </button>
                  </div>

                  <span className="text-[11px] text-slate-400 italic hidden sm:inline">
                    {modalInputTab === 'pusat' && "Mode fokus uraian regulasi & K/L Pusat"}
                    {modalInputTab === 'daerah' && "Mode fokus pelaksanaan Pemprov & Pemkab/Pemkot"}
                    {modalInputTab === 'split' && "Mode perbandingan berdampingan"}
                  </span>
                </div>

                {/* KONTEN TAB PUSAT (LUAS & LEGA) */}
                {modalInputTab === 'pusat' && (
                  <div className="p-5 bg-amber-50/60 rounded-2xl border border-amber-200/80 space-y-4 animate-fadeIn">
                    <div className="flex items-center justify-between pb-2 border-b border-amber-200/60">
                      <div>
                        <span className="font-extrabold text-amber-950 block text-xs uppercase tracking-wider">
                          🏛️ Masukan Tingkat Pusat (K/L, Harmonisasi Regulasi & Kebijakan Nasional)
                        </span>
                        <p className="text-[11px] text-amber-800/80">
                          Identifikasi disharmoni regulasi sektoral, tumpang tindih kewenangan kementerian/lembaga, dan usulan norma revisi UU 23/2014.
                        </p>
                      </div>
                      <span className="px-2.5 py-1 bg-amber-100 text-amber-900 text-[10px] font-bold rounded-lg border border-amber-300">
                        Fokus Pusat
                      </span>
                    </div>

                    <div>
                      <label className="font-bold text-slate-800 block mb-1 text-xs">
                        Permasalahan Umum Tingkat Pusat
                      </label>
                      <textarea
                        rows={5}
                        placeholder="Uraikan kendala koordinasi lintas K/L, regulasi yang saling bertentangan, kekosongan norma hukum, atau tumpang tindih urusan..."
                        value={formData.permasalahan_umum_pusat}
                        onChange={(e) => setFormData({ ...formData, permasalahan_umum_pusat: e.target.value })}
                        className="w-full px-3.5 py-2.5 bg-white border border-amber-200 rounded-xl focus:ring-2 focus:ring-amber-500 leading-relaxed text-slate-800 text-xs shadow-2xs"
                      />
                    </div>

                    <div>
                      <label className="font-bold text-slate-800 block mb-1 text-xs">
                        Rekomendasi Solusi & Harmonisasi Norma Pusat
                      </label>
                      <textarea
                        rows={5}
                        placeholder="Uraikan usulan harmonisasi norma/kebijakan tingkat pusat, penegasan pasal di RUU Pemda, atau penerbitan regulasi pelaksanaan (PP/Perpres/Permen)..."
                        value={formData.solusi_pusat}
                        onChange={(e) => setFormData({ ...formData, solusi_pusat: e.target.value })}
                        className="w-full px-3.5 py-2.5 bg-white border border-amber-200 rounded-xl focus:ring-2 focus:ring-amber-500 leading-relaxed font-serif text-slate-800 text-xs shadow-2xs"
                      />
                    </div>

                    <div className="flex justify-end pt-1">
                      <button
                        type="button"
                        onClick={() => setModalInputTab('daerah')}
                        className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white rounded-xl text-xs font-bold transition-all shadow-sm flex items-center gap-1.5"
                      >
                        <span>Lanjut ke Masukan Tingkat Daerah</span>
                        <ArrowRight size={14} />
                      </button>
                    </div>
                  </div>
                )}

                {/* KONTEN TAB DAERAH (LUAS & LEGA) */}
                {modalInputTab === 'daerah' && (
                  <div className="p-5 bg-emerald-50/60 rounded-2xl border border-emerald-200/80 space-y-4 animate-fadeIn">
                    <div className="flex items-center justify-between pb-2 border-b border-emerald-200/60">
                      <div>
                        <span className="font-extrabold text-emerald-950 block text-xs uppercase tracking-wider">
                          🏢 Masukan Tingkat Daerah (Provinsi, Kabupaten, dan Kota)
                        </span>
                        <p className="text-[11px] text-emerald-800/80">
                          Identifikasi kendala pelaksanaan kewenangan di Pemda, kesiapan SPM, kapasitas fiskal, dan kebutuhan pembinaan teknis.
                        </p>
                      </div>
                      <span className="px-2.5 py-1 bg-emerald-100 text-emerald-900 text-[10px] font-bold rounded-lg border border-emerald-300">
                        Fokus Daerah
                      </span>
                    </div>

                    <div>
                      <label className="font-bold text-slate-800 block mb-1 text-xs">
                        Permasalahan Tingkat Daerah (Provinsi / Kab-Kota)
                      </label>
                      <textarea
                        rows={5}
                        placeholder="Uraikan kendala operasional pelaksanaan urusan di Pemprov / Pemkab / Pemkot, kesiapan regulasi daerah (Perda/Perkada), atau keterbatasan SDM/anggaran..."
                        value={formData.permasalahan_umum_daerah}
                        onChange={(e) => setFormData({ ...formData, permasalahan_umum_daerah: e.target.value })}
                        className="w-full px-3.5 py-2.5 bg-white border border-emerald-200 rounded-xl focus:ring-2 focus:ring-emerald-500 leading-relaxed text-slate-800 text-xs shadow-2xs"
                      />
                    </div>

                    <div>
                      <label className="font-bold text-slate-800 block mb-1 text-xs">
                        Rekomendasi Solusi & Tindak Lanjut Daerah
                      </label>
                      <textarea
                        rows={5}
                        placeholder="Uraikan rekomendasi pembinaan teknis K/L ke Pemda, penyesuaian kewenangan antartingkatan pemerintahan, standar operasional, atau fasilitasi GWPP..."
                        value={formData.solusi_daerah}
                        onChange={(e) => setFormData({ ...formData, solusi_daerah: e.target.value })}
                        className="w-full px-3.5 py-2.5 bg-white border border-emerald-200 rounded-xl focus:ring-2 focus:ring-emerald-500 leading-relaxed font-serif text-slate-800 text-xs shadow-2xs"
                      />
                    </div>

                    <div className="flex justify-between items-center pt-1">
                      <button
                        type="button"
                        onClick={() => setModalInputTab('pusat')}
                        className="px-4 py-2 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-xl text-xs font-bold transition-all"
                      >
                        <span>⬅ Kembali ke Masukan Pusat</span>
                      </button>
                      <span className="text-[11px] text-emerald-800 font-medium">
                        ✓ Siap disimpan ke database
                      </span>
                    </div>
                  </div>
                )}

                {/* KONTEN SPLIT VIEW (BERDAMPINGAN) */}
                {modalInputTab === 'split' && (
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 animate-fadeIn">
                    {/* KOLOM PUSAT */}
                    <div className="p-4 bg-amber-50/50 rounded-2xl border border-amber-200 space-y-3">
                      <span className="font-extrabold text-amber-950 block uppercase tracking-wider text-[11px] flex items-center gap-1.5">
                        <Landmark size={13} />
                        🏛️ Masukan Tingkat Pusat
                      </span>
                      <div>
                        <label className="font-bold text-slate-700 block mb-1 text-[11px]">Permasalahan Pusat</label>
                        <textarea
                          rows={4}
                          placeholder="Kendala koordinasi lintas K/L, regulasi bertentangan..."
                          value={formData.permasalahan_umum_pusat}
                          onChange={(e) => setFormData({ ...formData, permasalahan_umum_pusat: e.target.value })}
                          className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl focus:ring-2 focus:ring-amber-500 leading-relaxed text-xs"
                        />
                      </div>
                      <div>
                        <label className="font-bold text-slate-700 block mb-1 text-[11px]">Rekomendasi Solusi Pusat</label>
                        <textarea
                          rows={4}
                          placeholder="Usulan harmonisasi norma / kebijakan pusat..."
                          value={formData.solusi_pusat}
                          onChange={(e) => setFormData({ ...formData, solusi_pusat: e.target.value })}
                          className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl focus:ring-2 focus:ring-amber-500 leading-relaxed font-serif text-xs"
                        />
                      </div>
                    </div>

                    {/* KOLOM DAERAH */}
                    <div className="p-4 bg-emerald-50/50 rounded-2xl border border-emerald-200 space-y-3">
                      <span className="font-extrabold text-emerald-950 block uppercase tracking-wider text-[11px] flex items-center gap-1.5">
                        <Building2 size={13} />
                        🏢 Masukan Tingkat Daerah
                      </span>
                      <div>
                        <label className="font-bold text-slate-700 block mb-1 text-[11px]">Permasalahan Daerah</label>
                        <textarea
                          rows={4}
                          placeholder="Kendala pelaksanaan di Pemprov / Pemkab / Pemkot..."
                          value={formData.permasalahan_umum_daerah}
                          onChange={(e) => setFormData({ ...formData, permasalahan_umum_daerah: e.target.value })}
                          className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl focus:ring-2 focus:ring-emerald-500 leading-relaxed text-xs"
                        />
                      </div>
                      <div>
                        <label className="font-bold text-slate-700 block mb-1 text-[11px]">Rekomendasi Solusi Daerah</label>
                        <textarea
                          rows={4}
                          placeholder="Usulan perbaikan kewenangan atau pembinaan daerah..."
                          value={formData.solusi_daerah}
                          onChange={(e) => setFormData({ ...formData, solusi_daerah: e.target.value })}
                          className="w-full px-3 py-2 bg-white border border-slate-200 rounded-xl focus:ring-2 focus:ring-emerald-500 leading-relaxed font-serif text-xs"
                        />
                      </div>
                    </div>
                  </div>
                )}
              </div>

              {/* FOOTER AKSI MODAL */}
              <div className="flex items-center justify-between pt-4 border-t border-slate-100">
                <a
                  href={GOOGLE_FORM_EDIT_URL}
                  target="_blank"
                  rel="noreferrer"
                  className="text-slate-400 hover:text-indigo-600 text-[11px] flex items-center gap-1"
                >
                  <ExternalLink size={12} />
                  <span>Buka Form Google Asli</span>
                </a>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setIsModalOpen(false)}
                    className="px-4 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl font-bold"
                  >
                    Batal
                  </button>
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl font-bold shadow-md flex items-center gap-1.5 disabled:opacity-50 transition-all hover:shadow-indigo-500/25"
                  >
                    {isSubmitting ? (
                      <RefreshCw size={14} className="animate-spin" />
                    ) : (
                      <Send size={14} />
                    )}
                    <span>{isSubmitting ? 'Menyimpan...' : 'Simpan Kuesioner'}</span>
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
