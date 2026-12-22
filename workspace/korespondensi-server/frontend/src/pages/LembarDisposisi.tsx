import React, { useState, useEffect, useCallback } from 'react';
import {
  FileCheck2,
  Search,
  RefreshCw,
  Download,
  Printer,
  Edit3,
  Calendar,
  User,
  Users,
  CheckCircle2,
  Clock,
  AlertCircle,
  FileText,
  X,
  Filter,
  Check,
  Building2,
  Inbox,
  ArrowUpRight,
  ShieldCheck,
  FileSpreadsheet,
  Layers,
  Sparkles,
} from 'lucide-react';
import { toast } from 'sonner';
import { api } from '../lib/api';
import { formatDateID, formatDateTimeID } from '../lib/utils';
import { DisposisiPrintModal } from '../components/DisposisiPrintModal';

interface LembarDisposisiData {
  id: number;
  surat_id: number;
  unique_id: string;
  agenda_puu: string | null;
  direktorat: string | null;
  nomor_surat: string | null;
  tanggal_surat: string | null;
  tgl_diterima: string | null;
  no_agenda_ses: string | null;
  perihal: string | null;
  tindakan: string[] | null;
  ketua_tim: string[] | null;
  anggota_tim: string[] | null;
  catatan_disposisi: string | null;
  penanggung_jawab: string | null;
  tanggal_disposisi_puu: string | null;
  status: 'belum_proses' | 'proses' | 'selesai' | string;
  notes: string | null;
  sumber_surat: 'eksternal' | 'internal' | string;
  file_scan_url: string | null;
  created_at: string;
  updated_at: string;
}

interface DisposisiOptions {
  ketua_tim: string[];
  anggota_tim: string[];
  tindakan: string[];
  penanggung_jawab_default: string;
}

export default function LembarDisposisi() {
  const [data, setData] = useState<LembarDisposisiData[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [search, setSearch] = useState('');
  const [inputVal, setInputVal] = useState('');
  const [filterStatus, setFilterStatus] = useState<string>('all');
  const [filterSumber, setFilterSumber] = useState<string>('all');
  const [stats, setStats] = useState({ total: 0, belum_proses: 0, proses: 0, selesai: 0 });

  // Modal Edit State
  const [selectedDisposisi, setSelectedDisposisi] = useState<LembarDisposisiData | null>(null);
  const [isEditing, setIsEditing] = useState(false);
  const [saving, setSaving] = useState(false);

  // Modal Print Preview State
  const [printPreviewItem, setPrintPreviewItem] = useState<LembarDisposisiData | null>(null);

  const openPrintPreview = (item: LembarDisposisiData) => {
    setPrintPreviewItem(item);
  };

  // Form Fields State
  const [formAgendaPUU, setFormAgendaPUU] = useState('');
  const [formTglDisposisi, setFormTglDisposisi] = useState('');
  const [formTindakan, setFormTindakan] = useState<string[]>([]);
  const [formKetuaTim, setFormKetuaTim] = useState<string[]>([]);
  const [formAnggotaTim, setFormAnggotaTim] = useState<string[]>([]);
  const [formCatatan, setFormCatatan] = useState('');
  const [formStatus, setFormStatus] = useState('proses');
  const [formPenanggungJawab, setFormPenanggungJawab] = useState('LADY DIANA HANDAYANI, MH');

  // Master Options
  const [options, setOptions] = useState<DisposisiOptions>({
    ketua_tim: [
      'Faisal Baharuddin, SH',
      'Sukma Adi Nugroho, SH',
      'Lucia Hapsari Asrining Rini, SH., MH',
    ],
    anggota_tim: [
      'Romi Nugraha, ST., MA., CPSp',
      'Dennis Rahmat H., S.H',
      'Dedi Kristi Susanto Simatupang, S.H.',
      'Yonatan Maryon Sisco, SH',
      'Asep Safrudin, S.Kom',
      'Fannia, A.md',
      'Amir Salim, SE',
      'Ahmad Subarjo',
    ],
    tindakan: [
      'Proses',
      'Dikoordinasikan',
      'Kaji dan Telaah',
      'Cermati/Tanggapan/Saran',
      'Hadiri dan Laporkan',
      'File',
    ],
    penanggung_jawab_default: 'LADY DIANA HANDAYANI, MH',
  });

  const normalizePersonName = (name: string) => {
    return name.toLowerCase().replace(/[,.\-_]/g, ' ').replace(/\s+/g, ' ').trim();
  };

  const isNameSelected = (selectedList: string[], targetName: string) => {
    const normTarget = normalizePersonName(targetName.split(',')[0]);
    return selectedList.some((s) => {
      const normS = normalizePersonName(s.split(',')[0]);
      return normS === normTarget || normS.includes(normTarget) || normTarget.includes(normS);
    });
  };

  const togglePersonInList = (selectedList: string[], targetName: string) => {
    const normTarget = normalizePersonName(targetName.split(',')[0]);
    const exists = selectedList.some((s) => {
      const normS = normalizePersonName(s.split(',')[0]);
      return normS === normTarget || normS.includes(normTarget) || normTarget.includes(normS);
    });
    if (exists) {
      return selectedList.filter((s) => {
        const normS = normalizePersonName(s.split(',')[0]);
        return !(normS === normTarget || normS.includes(normTarget) || normTarget.includes(normS));
      });
    } else {
      return [...selectedList, targetName];
    }
  };

  const fetchData = useCallback(async (q?: string, statusFilter?: string, sumberFilter?: string) => {
    setLoading(true);
    try {
      const params: Record<string, string | number> = { limit: 100 };
      if (q) params.q = q;
      if (statusFilter && statusFilter !== 'all') params.status = statusFilter;
      if (sumberFilter && sumberFilter !== 'all') params.sumber = sumberFilter;

      const res = await api.get('/disposisi', { params });
      setData(res.data.data || []);
      if (res.data.stats) {
        setStats(res.data.stats);
      }
    } catch (err) {
      console.error(err);
      toast.error('Gagal memuat data lembar disposisi');
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchOptions = useCallback(async () => {
    try {
      const res = await api.get('/disposisi/options');
      if (res.data) setOptions(res.data);
    } catch (err) {
      console.error(err);
    }
  }, []);

  useEffect(() => {
    fetchData();
    fetchOptions();
  }, [fetchData, fetchOptions]);

  const handleSync = async () => {
    setSyncing(true);
    try {
      const res = await api.post('/disposisi/sync');
      toast.success(res.data.message || 'Sinkronisasi berhasil!');
      fetchData(search, filterStatus, filterSumber);
    } catch (err) {
      console.error(err);
      toast.error('Gagal sinkronisasi data disposisi');
    } finally {
      setSyncing(false);
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setSearch(inputVal);
    fetchData(inputVal || undefined, filterStatus, filterSumber);
  };

  const handleReset = () => {
    setInputVal('');
    setSearch('');
    fetchData(undefined, filterStatus, filterSumber);
  };

  const handleStatusTabChange = (st: string) => {
    setFilterStatus(st);
    fetchData(search || undefined, st, filterSumber);
  };

  const handleSumberChange = (sb: string) => {
    setFilterSumber(sb);
    fetchData(search || undefined, filterStatus, sb);
  };

  const openEditModal = (item: LembarDisposisiData) => {
    setSelectedDisposisi(item);
    setFormAgendaPUU(item.agenda_puu || '');
    setFormTglDisposisi(
      item.tanggal_disposisi_puu
        ? item.tanggal_disposisi_puu.split('T')[0]
        : new Date().toISOString().split('T')[0]
    );
    setFormTindakan(Array.isArray(item.tindakan) ? item.tindakan : []);
    setFormKetuaTim(Array.isArray(item.ketua_tim) ? item.ketua_tim : []);
    setFormAnggotaTim(Array.isArray(item.anggota_tim) ? item.anggota_tim : []);
    setFormCatatan(item.catatan_disposisi || '');
    setFormStatus(item.status || 'proses');
    setFormPenanggungJawab(item.penanggung_jawab || options.penanggung_jawab_default);
    setIsEditing(true);
  };

  const toggleTindakan = (val: string) => {
    setFormTindakan((prev) =>
      prev.includes(val) ? prev.filter((t) => t !== val) : [...prev, val]
    );
  };

  const toggleKetuaTim = (val: string) => {
    setFormKetuaTim((prev) => togglePersonInList(prev, val));
  };

  const toggleAnggotaTim = (val: string) => {
    setFormAnggotaTim((prev) => togglePersonInList(prev, val));
  };

  const handleSaveDisposisi = async () => {
    if (!selectedDisposisi) return;
    setSaving(true);
    try {
      const payload = {
        agenda_puu: formAgendaPUU || selectedDisposisi.agenda_puu,
        tanggal_disposisi_puu: formTglDisposisi || null,
        tindakan: formTindakan,
        ketua_tim: formKetuaTim,
        anggota_tim: formAnggotaTim,
        catatan_disposisi: formCatatan,
        status: formStatus,
        penanggung_jawab: formPenanggungJawab,
      };

      const res = await api.put(`/disposisi/${selectedDisposisi.id}`, payload);
      toast.success('Hasil lembar disposisi berhasil disimpan!');
      
      const updated = res.data.data;
      setData((prev) => prev.map((item) => (item.id === selectedDisposisi.id ? { ...item, ...updated } : item)));
      setIsEditing(false);
      setSelectedDisposisi(null);
    } catch (err) {
      console.error(err);
      toast.error('Gagal menyimpan perubahan lembar disposisi');
    } finally {
      setSaving(false);
    }
  };

  const getStatusBadge = (st: string) => {
    switch (st) {
      case 'selesai':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-200">
            <CheckCircle2 size={12} className="text-emerald-600" /> Selesai
          </span>
        );
      case 'proses':
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-blue-100 text-blue-800 border border-blue-200">
            <Clock size={12} className="text-blue-600" /> Dalam Proses
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800 border border-amber-200">
            <AlertCircle size={12} className="text-amber-600" /> Belum Diproses
          </span>
        );
    }
  };

  // Master Structure Modal State
  const [showStrukturModal, setShowStrukturModal] = useState(false);
  const [strukturData, setStrukturData] = useState<any>(null);
  const [loadingStruktur, setLoadingStruktur] = useState(false);

  const fetchStruktur = async () => {
    setLoadingStruktur(true);
    try {
      const res = await api.get('/disposisi/master/organisasi');
      if (res.data) setStrukturData(res.data);
    } catch (err) {
      console.error('Failed to fetch struktur organisasi:', err);
      toast.error('Gagal memuat struktur organisasi');
    } finally {
      setLoadingStruktur(false);
    }
  };

  const handleOpenStruktur = () => {
    fetchStruktur();
    setShowStrukturModal(true);
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 bg-white p-6 rounded-2xl border border-slate-200/80 shadow-sm">
        <div className="flex items-center gap-3.5">
          <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-blue-600 to-indigo-600 flex items-center justify-center text-white shadow-md">
            <FileCheck2 size={24} />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-800 tracking-tight flex items-center gap-2">
              Manajemen Lembar Disposisi PUU
              <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200">
                Master Hub
              </span>
            </h1>
            <p className="text-sm text-slate-500 mt-0.5">
              Pencetakan mailmerge lembar disposisi resmi & pencatatan hasil disposisi manual Penanggung Jawab PUU
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          <button
            onClick={handleOpenStruktur}
            className="px-3.5 py-2.5 bg-indigo-50 hover:bg-indigo-100 text-indigo-700 border border-indigo-200 rounded-xl text-xs font-semibold flex items-center gap-2 transition-all shadow-2xs"
          >
            <Users size={14} />
            <span>Struktur Tim PUU</span>
          </button>
          <button
            onClick={handleSync}
            disabled={syncing}
            className="px-4 py-2.5 bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 rounded-xl text-xs font-semibold flex items-center gap-2 transition-all shadow-2xs"
          >
            <RefreshCw size={14} className={syncing ? 'animate-spin' : ''} />
            {syncing ? 'Menyelaraskan...' : 'Sync Surat Terverifikasi'}
          </button>
        </div>
      </div>

      {/* Metric Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-2xs">
          <div className="flex items-center justify-between text-slate-500 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Total Lembar Disposisi</span>
            <Layers size={16} className="text-slate-400" />
          </div>
          <p className="text-2xl font-black text-slate-800">{stats.total || 0}</p>
          <span className="text-[11px] text-slate-400 mt-1 block">Tercatat di sistem PUU</span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-2xs">
          <div className="flex items-center justify-between text-amber-600 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Belum Diproses</span>
            <AlertCircle size={16} />
          </div>
          <p className="text-2xl font-black text-amber-700">{stats.belum_proses || 0}</p>
          <span className="text-[11px] text-amber-600/80 mt-1 block">Perlu cetak / diisi arahan</span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-2xs">
          <div className="flex items-center justify-between text-blue-600 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Dalam Proses</span>
            <Clock size={16} />
          </div>
          <p className="text-2xl font-black text-blue-700">{stats.proses || 0}</p>
          <span className="text-[11px] text-blue-600/80 mt-1 block">Sedang ditindaklanjuti tim</span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-slate-200/80 shadow-2xs">
          <div className="flex items-center justify-between text-emerald-600 mb-2">
            <span className="text-xs font-semibold uppercase tracking-wider">Selesai Disposisi</span>
            <CheckCircle2 size={16} />
          </div>
          <p className="text-2xl font-black text-emerald-700">{stats.selesai || 0}</p>
          <span className="text-[11px] text-emerald-600/80 mt-1 block">Telah rampung ditindaklanjuti</span>
        </div>
      </div>

      {/* Filter & Search Bar */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200/80 shadow-sm space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          {/* Status Tabs */}
          <div className="flex items-center bg-slate-100/80 p-1 rounded-xl gap-1 overflow-x-auto">
            <button
              onClick={() => handleStatusTabChange('all')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all whitespace-nowrap ${
                filterStatus === 'all'
                  ? 'bg-white text-blue-700 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Semua ({stats.total})
            </button>
            <button
              onClick={() => handleStatusTabChange('belum_proses')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all whitespace-nowrap ${
                filterStatus === 'belum_proses'
                  ? 'bg-white text-amber-700 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Belum Diproses ({stats.belum_proses})
            </button>
            <button
              onClick={() => handleStatusTabChange('proses')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all whitespace-nowrap ${
                filterStatus === 'proses'
                  ? 'bg-white text-blue-700 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Dalam Proses ({stats.proses})
            </button>
            <button
              onClick={() => handleStatusTabChange('selesai')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all whitespace-nowrap ${
                filterStatus === 'selesai'
                  ? 'bg-white text-emerald-700 shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              Selesai ({stats.selesai})
            </button>
          </div>

          {/* Search Form & Sumber Filter */}
          <div className="flex items-center gap-3 flex-wrap">
            <div className="flex items-center bg-slate-100 p-1 rounded-xl text-xs font-medium">
              <button
                onClick={() => handleSumberChange('all')}
                className={`px-2.5 py-1 rounded-lg transition-all ${
                  filterSumber === 'all' ? 'bg-white text-slate-800 font-semibold shadow-2xs' : 'text-slate-500'
                }`}
              >
                Semua Asal
              </button>
              <button
                onClick={() => handleSumberChange('eksternal')}
                className={`px-2.5 py-1 rounded-lg transition-all ${
                  filterSumber === 'eksternal' ? 'bg-white text-blue-700 font-semibold shadow-2xs' : 'text-slate-500'
                }`}
              >
                Eksternal
              </button>
              <button
                onClick={() => handleSumberChange('internal')}
                className={`px-2.5 py-1 rounded-lg transition-all ${
                  filterSumber === 'internal' ? 'bg-white text-indigo-700 font-semibold shadow-2xs' : 'text-slate-500'
                }`}
              >
                Internal
              </button>
            </div>

            <form onSubmit={handleSearch} className="flex items-center gap-2 flex-1 min-w-[240px]">
              <div className="relative flex-1">
                <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={inputVal}
                  onChange={(e) => setInputVal(e.target.value)}
                  placeholder="Cari agenda, nomor, asal, perihal..."
                  className="w-full pl-9 pr-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 transition-all font-medium text-slate-800"
                />
              </div>
              <button
                type="submit"
                className="px-3.5 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-semibold shadow-2xs transition-colors"
              >
                Cari
              </button>
              {(search || inputVal) && (
                <button
                  type="button"
                  onClick={handleReset}
                  className="p-2 bg-slate-100 hover:bg-slate-200 text-slate-600 rounded-xl text-xs transition-colors"
                  title="Reset Pencarian"
                >
                  <X size={14} />
                </button>
              )}
            </form>
          </div>
        </div>
      </div>

      {/* Main Table */}
      <div className="bg-white rounded-2xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-slate-50/80 border-b border-slate-200/80 text-[11px] font-bold text-slate-500 uppercase tracking-wider">
                <th className="py-3.5 px-4 w-28">Agenda PUU</th>
                <th className="py-3.5 px-4 w-36">Tgl Terima / Surat</th>
                <th className="py-3.5 px-4 w-72">Nomor & Asal Surat</th>
                <th className="py-3.5 px-4 min-w-[240px]">Perihal & Arahan Disposisi</th>
                <th className="py-3.5 px-4 w-52">Penugasan Tim</th>
                <th className="py-3.5 px-4 w-32 text-center">Status</th>
                <th className="py-3.5 px-4 w-36 text-center">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-slate-400">
                    <div className="flex flex-col items-center justify-center gap-2">
                      <RefreshCw size={24} className="animate-spin text-blue-500" />
                      <p className="font-medium text-xs">Memuat data lembar disposisi...</p>
                    </div>
                  </td>
                </tr>
              ) : data.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-16 text-center">
                    <div className="max-w-xs mx-auto text-slate-400 space-y-2">
                      <FileSpreadsheet size={36} className="mx-auto text-slate-300" />
                      <p className="font-bold text-slate-700 text-sm">Tidak ada data lembar disposisi</p>
                      <p className="text-xs text-slate-400">
                        {search ? 'Tidak ada hasil yang cocok dengan pencarian Anda.' : 'Klik "Sync Surat Terverifikasi" untuk menarik data baru.'}
                      </p>
                    </div>
                  </td>
                </tr>
              ) : (
                data.map((item) => {
                  const hasTindakan = Array.isArray(item.tindakan) && item.tindakan.length > 0;
                  const hasKetua = Array.isArray(item.ketua_tim) && item.ketua_tim.length > 0;
                  const hasAnggota = Array.isArray(item.anggota_tim) && item.anggota_tim.length > 0;

                  return (
                    <tr key={item.id} className="hover:bg-slate-50/60 transition-colors">
                      {/* Agenda PUU */}
                      <td className="py-3.5 px-4 align-top">
                        <div className="font-mono font-bold text-blue-700 bg-blue-50/80 px-2 py-1 rounded-md inline-block border border-blue-200/60">
                          {item.agenda_puu || '---'}
                        </div>
                        {item.no_agenda_ses && (
                          <span className="text-[10px] text-slate-400 block mt-1 font-mono">
                            Ses: {item.no_agenda_ses}
                          </span>
                        )}
                        <span className="text-[9px] uppercase tracking-wider font-semibold text-slate-400 block mt-0.5">
                          {item.sumber_surat || 'eksternal'}
                        </span>
                      </td>

                      {/* Tanggal */}
                      <td className="py-3.5 px-4 align-top">
                        <div className="font-semibold text-slate-700">
                          Terima: {formatDateID(item.tgl_diterima)}
                        </div>
                        <div className="text-[11px] text-slate-400 mt-0.5">
                          Surat: {formatDateID(item.tanggal_surat)}
                        </div>
                         {item.tanggal_disposisi_puu && (
                          <span className="text-[11px] text-emerald-700 font-medium block mt-0.5">
                            Dispo: {formatDateID(item.tanggal_disposisi_puu)}
                          </span>
                        )}
                      </td>

                      {/* Nomor & Pengirim */}
                      <td className="py-3.5 px-4 align-top">
                        <div className="font-semibold text-slate-800 leading-tight">
                          {item.nomor_surat || 'NO-NUM'}
                        </div>
                        <div className="text-[11px] text-slate-500 mt-1 flex items-start gap-1">
                          <Building2 size={12} className="shrink-0 mt-0.5 text-blue-500" />
                          <span className="line-clamp-2">{item.direktorat || 'Luar Bangda'}</span>
                        </div>
                      </td>

                      {/* Perihal & Arahan */}
                      <td className="py-3.5 px-4 align-top">
                        <p className="text-slate-800 font-medium line-clamp-2 leading-relaxed">
                          {item.perihal || 'Tidak ada perihal'}
                        </p>
                        
                        {/* Tags Tindakan */}
                        {hasTindakan && (
                          <div className="flex flex-wrap gap-1 mt-2">
                            {item.tindakan!.map((t, idx) => (
                              <span
                                key={idx}
                                className="px-1.5 py-0.5 rounded text-[10px] font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200"
                              >
                                ✓ {t}
                              </span>
                            ))}
                          </div>
                        )}

                        {item.catatan_disposisi && (
                          <div className="mt-1.5 p-2 rounded-lg bg-amber-50/70 border border-amber-200/80 text-[11px] text-amber-900 leading-snug">
                            <span className="font-semibold block text-[10px] text-amber-700 uppercase tracking-wider">
                              Catatan Penanggung Jawab:
                            </span>
                            "{item.catatan_disposisi}"
                          </div>
                        )}
                      </td>

                      {/* Penugasan Tim */}
                      <td className="py-3.5 px-4 align-top">
                        {hasKetua && (
                          <div className="mb-1.5">
                            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">
                              Ketua Tim:
                            </span>
                            <div className="flex flex-col gap-0.5 mt-0.5">
                              {item.ketua_tim!.map((k, idx) => (
                                <span key={idx} className="text-xs font-semibold text-slate-800">
                                  • {k}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {hasAnggota && (
                          <div>
                            <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider block">
                              Anggota / PIC:
                            </span>
                            <div className="flex flex-wrap gap-1 mt-1">
                              {item.anggota_tim!.map((a, idx) => (
                                <span
                                  key={idx}
                                  className="px-1.5 py-0.5 rounded text-[10px] font-medium bg-slate-100 text-slate-700 border border-slate-200"
                                >
                                  {a.split(',')[0]}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}

                        {!hasKetua && !hasAnggota && (
                          <span className="text-[11px] text-slate-400 italic">Belum ditugaskan</span>
                        )}
                      </td>

                      {/* Status */}
                      <td className="py-3.5 px-4 align-top text-center">
                        {getStatusBadge(item.status)}
                      </td>

                      {/* Aksi */}
                      <td className="py-3.5 px-4 align-top text-center">
                        <div className="flex items-center justify-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => openPrintPreview(item)}
                            className="p-1.5 bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 rounded-lg transition-colors"
                            title="Pratinjau & Cetak Lembar Disposisi (A5)"
                          >
                            <Printer size={15} />
                          </button>
                          <button
                            type="button"
                            onClick={() => openEditModal(item)}
                            className="p-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg transition-colors flex items-center gap-1 text-[11px] font-medium"
                            title="Input Hasil Disposisi Manual"
                          >
                            <Edit3 size={15} />
                            <span className="hidden sm:inline">Input</span>
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Modal Input Disposisi Manual */}
      {isEditing && selectedDisposisi && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto animate-fadeIn">
          <div className="bg-white rounded-3xl shadow-2xl border border-slate-200 w-full max-w-3xl overflow-hidden flex flex-col max-h-[90vh]">
            {/* Modal Header */}
            <div className="px-6 py-4.5 bg-gradient-to-r from-slate-900 to-slate-800 text-white flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow">
                  <Edit3 size={20} />
                </div>
                <div>
                  <h3 className="font-bold text-base">Input Hasil Disposisi Manual</h3>
                  <p className="text-xs text-slate-300 font-mono">
                    Agenda PUU: {selectedDisposisi.agenda_puu || 'Draft'} &bull; {selectedDisposisi.nomor_surat}
                  </p>
                </div>
              </div>
              <button
                onClick={() => setIsEditing(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-700/60 transition-colors"
              >
                <X size={18} />
              </button>
            </div>

            {/* Modal Body */}
            <div className="p-6 space-y-6 overflow-y-auto flex-1">
              {/* Ringkasan Surat */}
              <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                <div>
                  <span className="text-slate-400 block font-medium">Nomor & Asal Surat</span>
                  <p className="font-bold text-slate-800 mt-0.5">{selectedDisposisi.nomor_surat || '-'}</p>
                  <p className="text-slate-600 mt-0.5">{selectedDisposisi.direktorat || '-'}</p>
                </div>
                <div>
                  <span className="text-slate-400 block font-medium">Perihal</span>
                  <p className="font-medium text-slate-800 mt-0.5 line-clamp-2">{selectedDisposisi.perihal || '-'}</p>
                </div>
              </div>

              {/* Form Input Fields */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {/* Agenda PUU */}
                <div>
                  <label className="text-xs font-bold text-slate-700 block mb-1.5">
                    Nomor Agenda PUU (Buku Kendali)
                  </label>
                  <input
                    type="text"
                    value={formAgendaPUU}
                    onChange={(e) => setFormAgendaPUU(e.target.value)}
                    placeholder="Contoh: 115-L"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-slate-800 font-mono font-bold focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 outline-none"
                  />
                </div>

                {/* Tanggal Disposisi PUU */}
                <div>
                  <label className="text-xs font-bold text-slate-700 block mb-1.5">
                    Tanggal Pengisian Disposisi PUU
                  </label>
                  <input
                    type="date"
                    value={formTglDisposisi}
                    onChange={(e) => setFormTglDisposisi(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-slate-800 font-medium focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 outline-none"
                  />
                </div>
              </div>

              {/* Checklist Tindakan / Arahan */}
              <div>
                <label className="text-xs font-bold text-slate-700 block mb-2">
                  Pilihan Tindakan / Arahan (Checklist Manual):
                </label>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                  {options.tindakan.map((t) => {
                    const isChecked = formTindakan.includes(t);
                    return (
                      <button
                        type="button"
                        key={t}
                        onClick={() => toggleTindakan(t)}
                        className={`px-3 py-2.5 rounded-xl text-xs font-semibold flex items-center justify-between border transition-all ${
                          isChecked
                            ? 'bg-blue-50 text-blue-700 border-blue-300 shadow-2xs'
                            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        <span>{t}</span>
                        {isChecked && <Check size={14} className="text-blue-600" />}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Ketua Tim yang Ditugaskan */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-bold text-slate-700">
                    Ketua Tim yang Ditugaskan:
                  </label>
                  {formKetuaTim.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setFormKetuaTim([])}
                      className="text-[11px] text-red-600 hover:underline"
                    >
                      Hapus Semua
                    </button>
                  )}
                </div>

                {formKetuaTim.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 mb-2">
                    {formKetuaTim.map((k) => (
                      <span
                        key={k}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200 shadow-2xs"
                      >
                        <span>{k}</span>
                        <button
                          type="button"
                          onClick={() => setFormKetuaTim((prev) => prev.filter((item) => item !== k))}
                          className="hover:text-red-600 p-0.5"
                          title="Hapus penugasan ini"
                        >
                          <X size={13} />
                        </button>
                      </span>
                    ))}
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  {options.ketua_tim.map((k) => {
                    const isChecked = isNameSelected(formKetuaTim, k);
                    return (
                      <button
                        type="button"
                        key={k}
                        onClick={() => toggleKetuaTim(k)}
                        className={`p-3 rounded-xl text-left text-xs font-semibold border transition-all ${
                          isChecked
                            ? 'bg-indigo-600 text-white border-indigo-600 shadow-2xs'
                            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span>{k}</span>
                          {isChecked && <Check size={14} className="text-white" />}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Anggota / PIC Tim */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-bold text-slate-700">
                    Anggota / PIC yang Ditugaskan:
                  </label>
                  {formAnggotaTim.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setFormAnggotaTim([])}
                      className="text-[11px] text-red-600 hover:underline"
                    >
                      Hapus Semua
                    </button>
                  )}
                </div>

                {formAnggotaTim.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 mb-2">
                    {formAnggotaTim.map((a) => (
                      <span
                        key={a}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-800 border border-slate-300 shadow-2xs"
                      >
                        <span>{a}</span>
                        <button
                          type="button"
                          onClick={() => setFormAnggotaTim((prev) => prev.filter((item) => item !== a))}
                          className="hover:text-red-600 p-0.5"
                          title="Hapus anggota ini"
                        >
                          <X size={13} />
                        </button>
                      </span>
                    ))}
                  </div>
                )}

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {options.anggota_tim.map((a) => {
                    const isChecked = isNameSelected(formAnggotaTim, a);
                    return (
                      <button
                        type="button"
                        key={a}
                        onClick={() => toggleAnggotaTim(a)}
                        className={`p-2.5 rounded-xl text-left text-[11px] font-semibold border transition-all ${
                          isChecked
                            ? 'bg-slate-900 text-white border-slate-900 shadow-2xs'
                            : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="truncate">{a.split(',')[0]}</span>
                          {isChecked && <Check size={13} className="text-white shrink-0 ml-1" />}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Catatan Arahan */}
              <div>
                <label className="text-xs font-bold text-slate-700 block mb-1.5">
                  Catatan / Instruksi Tambahan Penanggung Jawab PUU:
                </label>
                <textarea
                  value={formCatatan}
                  onChange={(e) => setFormCatatan(e.target.value)}
                  rows={3}
                  placeholder="Tuliskan catatan arahan disposisi penanggung jawab di sini..."
                  className="w-full p-3 rounded-xl border border-slate-200 text-xs text-slate-800 focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 outline-none leading-relaxed font-medium"
                />
              </div>

              {/* Status Disposisi */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="text-xs font-bold text-slate-700 block mb-1.5">
                    Status Progres Disposisi:
                  </label>
                  <select
                    value={formStatus}
                    onChange={(e) => setFormStatus(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-slate-800 font-semibold focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500 outline-none bg-white"
                  >
                    <option value="belum_proses">⏳ Belum Diproses</option>
                    <option value="proses">🔄 Dalam Proses / Sedang Ditindaklanjuti</option>
                    <option value="selesai">✅ Selesai / Terdisposisi</option>
                  </select>
                </div>

                <div>
                  <label className="text-xs font-bold text-slate-700 block mb-1.5">
                    Penanggung Jawab:
                  </label>
                  <input
                    type="text"
                    value={formPenanggungJawab}
                    onChange={(e) => setFormPenanggungJawab(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 text-xs text-slate-700 font-semibold bg-slate-50 outline-none"
                  />
                </div>
              </div>
            </div>

            {/* Modal Footer */}
            <div className="px-6 py-4 bg-slate-50 border-t border-slate-200 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => openPrintPreview(selectedDisposisi)}
                  className="px-4 py-2.5 bg-blue-50 hover:bg-blue-100 text-blue-700 border border-blue-200 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition-colors"
                >
                  <Printer size={14} /> Pratinjau & Cetak (A5)
                </button>
                <a
                  href={`/api/disposisi/${selectedDisposisi.id}/download`}
                  className="px-3.5 py-2.5 bg-white hover:bg-slate-100 text-slate-600 border border-slate-200 rounded-xl text-xs font-medium flex items-center gap-1.5 transition-colors"
                >
                  <Download size={14} /> .docx
                </a>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setIsEditing(false)}
                  className="px-4 py-2.5 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-xl text-xs font-semibold transition-colors"
                >
                  Batal
                </button>
                <button
                  type="button"
                  onClick={handleSaveDisposisi}
                  disabled={saving}
                  className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 disabled:bg-slate-300 text-white rounded-xl text-xs font-bold flex items-center gap-2 transition-all shadow-md"
                >
                  {saving ? (
                    <><RefreshCw size={14} className="animate-spin" /> Menyimpan...</>
                  ) : (
                    <><Check size={14} /> Simpan Hasil Disposisi</>
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Modal Struktur Organisasi & Surat Tugas */}
      {showStrukturModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto animate-fadeIn">
          <div className="bg-white rounded-3xl shadow-2xl border border-slate-200 w-full max-w-5xl overflow-hidden flex flex-col max-h-[90vh]">
            {/* Header */}
            <div className="px-6 py-4.5 bg-gradient-to-r from-slate-900 via-slate-900 to-slate-800 text-white flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-indigo-600 flex items-center justify-center text-white shadow">
                  <Users size={20} />
                </div>
                <div>
                  <h3 className="font-bold text-base flex items-center gap-2">
                    Struktur Organisasi & Tim Kerja Substansi PUU
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-indigo-500/30 text-indigo-200 border border-indigo-400/30">
                      Live dari Master Data
                    </span>
                  </h3>
                  <p className="text-xs text-indigo-200">
                    {strukturData?.surat_tugas ? (
                      `Berdasarkan SK ${strukturData.surat_tugas.pejabat_penetap} No: ${strukturData.surat_tugas.nomor_surat_tugas} (${new Date(strukturData.surat_tugas.tanggal_penetapan).toLocaleDateString('id-ID', { day: 'numeric', month: 'long', year: 'numeric' })})`
                    ) : (
                      'Berdasarkan Surat Tugas Penetapan Tim Kerja PUU'
                    )}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={fetchStruktur}
                  disabled={loadingStruktur}
                  className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800 transition-colors"
                  title="Muat Ulang Data"
                >
                  <RefreshCw size={16} className={loadingStruktur ? 'animate-spin' : ''} />
                </button>
                <button
                  onClick={() => setShowStrukturModal(false)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-700/60 transition-colors"
                >
                  <X size={18} />
                </button>
              </div>
            </div>

            {/* Content */}
            <div className="p-6 space-y-6 overflow-y-auto flex-1 text-xs">
              {loadingStruktur && !strukturData ? (
                <div className="py-20 flex flex-col items-center justify-center text-slate-400">
                  <RefreshCw size={32} className="animate-spin text-indigo-600 mb-3" />
                  <p className="font-medium text-sm">Memuat data struktur organisasi dari database...</p>
                </div>
              ) : (
                <>
                  {/* Penanggung Jawab Card */}
                  {(() => {
                    const pj = (strukturData?.pegawai || []).find(
                      (p: any) => p.peran_organisasi === 'PENANGGUNG_JAWAB' || p.kode_tim === 'TIM_KOORDINATOR'
                    );
                    if (!pj) return null;
                    return (
                      <div className="p-4 rounded-2xl bg-gradient-to-br from-slate-100 to-blue-50 border border-indigo-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-2xs">
                        <div className="flex items-center gap-3.5">
                          <div className="w-12 h-12 rounded-2xl bg-indigo-600 text-white flex items-center justify-center font-bold text-base shadow">
                            PJ
                          </div>
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="text-[10px] font-bold text-indigo-700 uppercase tracking-wider block">
                                Penanggung Jawab Substansi PUU
                              </span>
                              {pj.status_operasional && pj.status_operasional !== 'AKTIF' && (
                                <span className="text-[9px] font-semibold px-2 py-0.5 rounded-full bg-indigo-200 text-indigo-900">
                                  {pj.status_operasional}
                                </span>
                              )}
                            </div>
                            <h4 className="font-bold text-slate-900 text-sm">{pj.nama_gelar}</h4>
                            <p className="text-slate-600 font-mono text-[11px] mt-0.5">
                              NIP: {pj.nip} &bull; {pj.pangkat_gol || pj.golongan || '-'} &bull; {pj.jabatan_fungsional || '-'}
                            </p>
                            {pj.pengganti_nama_gelar && (
                              <p className="text-[11px] text-indigo-700 font-semibold mt-1">
                                Plh/Pengganti Sementara: {pj.pengganti_nama_gelar}
                              </p>
                            )}
                          </div>
                        </div>
                        <div className="flex flex-col items-end gap-1">
                          <span className="px-3 py-1 bg-indigo-100 text-indigo-800 border border-indigo-300 rounded-full font-semibold self-start sm:self-auto text-[11px]">
                            Koordinator Fungsional
                          </span>
                          <span className="text-[10px] text-slate-500 font-mono">
                            {pj.status_kepegawaian || 'PNS'}
                          </span>
                        </div>
                      </div>
                    );
                  })()}

                  {/* Dynamic Tim Kerja Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    {((strukturData?.tim_kerja || []).filter(
                      (t: any) => t.kode_tim !== 'TIM_KOORDINATOR'
                    )).map((tim: any, idx: number) => {
                      const colorStyles = [
                        {
                          badge: 'bg-blue-100 text-blue-800 border-blue-200',
                          headerBg: 'bg-blue-50/80 border-blue-100',
                          ketuaBox: 'bg-blue-50/60 border-blue-200/70',
                          ketuaTitle: 'text-blue-800',
                        },
                        {
                          badge: 'bg-amber-100 text-amber-800 border-amber-200',
                          headerBg: 'bg-amber-50/80 border-amber-100',
                          ketuaBox: 'bg-amber-50/60 border-amber-200/70',
                          ketuaTitle: 'text-amber-800',
                        },
                        {
                          badge: 'bg-emerald-100 text-emerald-800 border-emerald-200',
                          headerBg: 'bg-emerald-50/80 border-emerald-100',
                          ketuaBox: 'bg-emerald-50/60 border-emerald-200/70',
                          ketuaTitle: 'text-emerald-800',
                        },
                        {
                          badge: 'bg-purple-100 text-purple-800 border-purple-200',
                          headerBg: 'bg-purple-50/80 border-purple-100',
                          ketuaBox: 'bg-purple-50/60 border-purple-200/70',
                          ketuaTitle: 'text-purple-800',
                        },
                      ];
                      const style = colorStyles[idx % colorStyles.length];
                      const ketuaList = (strukturData?.pegawai || []).filter(
                        (p: any) => p.tim_id === tim.id && p.peran_organisasi === 'KETUA_TIM'
                      );
                      const anggotaList = (strukturData?.pegawai || []).filter(
                        (p: any) => p.tim_id === tim.id && p.peran_organisasi === 'ANGGOTA'
                      );

                      return (
                        <div
                          key={tim.id || idx}
                          className="p-4 rounded-2xl bg-white border border-slate-200/90 shadow-2xs flex flex-col justify-between space-y-3 hover:border-slate-300 transition-colors"
                        >
                          <div>
                            {/* Team Badge & Code */}
                            <div className="flex items-center justify-between mb-2">
                              <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${style.badge}`}>
                                Tim Kerja {idx + 1}
                              </span>
                              <span className="text-[10px] text-slate-400 font-mono font-medium">
                                {tim.singkatan || tim.kode_tim}
                              </span>
                            </div>
                            <h5 className="font-bold text-slate-800 text-xs mb-2">
                              {tim.nama_tim}
                            </h5>

                            {/* Ketua Tim Box */}
                            <div className="space-y-2 mb-3">
                              {ketuaList.length > 0 ? (
                                ketuaList.map((ketua: any) => (
                                  <div
                                    key={ketua.pegawai_id || ketua.id || ketua.nip}
                                    className={`p-2.5 rounded-xl border ${style.ketuaBox}`}
                                  >
                                    <div className="flex items-center justify-between">
                                      <span className={`text-[9px] font-bold uppercase block ${style.ketuaTitle}`}>
                                        Ketua Tim:
                                      </span>
                                      {ketua.status_operasional && ketua.status_operasional !== 'AKTIF' && (
                                        <span className="text-[8px] font-semibold px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 border border-amber-200">
                                          {ketua.status_operasional}
                                        </span>
                                      )}
                                    </div>
                                    <p className="font-bold text-slate-900 text-xs mt-0.5">{ketua.nama_gelar}</p>
                                    <p className="text-slate-500 font-mono text-[10px] mt-0.5">
                                      {ketua.pangkat_gol || ketua.golongan || '-'} &bull; {ketua.jabatan_fungsional || '-'}
                                    </p>
                                    {ketua.pengganti_nama_gelar && (
                                      <p className="text-[10px] text-indigo-700 font-medium mt-1">
                                        Plh: {ketua.pengganti_nama_gelar}
                                      </p>
                                    )}
                                  </div>
                                ))
                              ) : (
                                <div className="p-2.5 rounded-xl border border-dashed border-slate-200 text-slate-400 text-center text-[10px]">
                                  Ketua Tim belum ditentukan
                                </div>
                              )}
                            </div>

                            {/* Anggota Tim List */}
                            <div className="space-y-1.5">
                              <span className="text-[9px] font-bold text-slate-400 uppercase block">
                                Anggota ({anggotaList.length}):
                              </span>
                              {anggotaList.length > 0 ? (
                                anggotaList.map((anggota: any) => (
                                  <div
                                    key={anggota.pegawai_id || anggota.id || anggota.nip}
                                    className="p-2 rounded-lg bg-slate-50/90 border border-slate-100 hover:border-slate-200 transition-colors"
                                  >
                                    <div className="flex items-center justify-between gap-1">
                                      <p className="font-semibold text-slate-800 text-[11px] truncate">
                                        {anggota.nama_gelar}
                                      </p>
                                      <div className="flex items-center gap-1 shrink-0">
                                        {anggota.status_sk === 'PENDING_SK' && (
                                          <span className="text-[8px] font-bold px-1.5 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200">
                                            Pending SK
                                          </span>
                                        )}
                                        {anggota.status_operasional && anggota.status_operasional !== 'AKTIF' && (
                                          <span className="text-[8px] font-semibold px-1.5 py-0.5 rounded bg-purple-100 text-purple-800 border border-purple-200">
                                            {anggota.status_operasional === 'TUGAS_BELAJAR' ? 'Tubel' : anggota.status_operasional}
                                          </span>
                                        )}
                                      </div>
                                    </div>
                                    <p className="text-slate-500 font-mono text-[10px] mt-0.5">
                                      {anggota.pangkat_gol || anggota.golongan || anggota.status_kepegawaian || 'PNS'} &bull; {anggota.jabatan_fungsional || '-'}
                                    </p>
                                    {anggota.keterangan_transisi && (
                                      <p className="text-[9px] text-slate-400 italic mt-0.5 truncate">
                                        Note: {anggota.keterangan_transisi}
                                      </p>
                                    )}
                                  </div>
                                ))
                              ) : (
                                <p className="text-slate-400 text-[10px] italic">Belum ada anggota terdaftar</p>
                              )}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </>
              )}
            </div>

            {/* Footer */}
            <div className="px-6 py-4 bg-slate-50 border-t border-slate-200 flex items-center justify-between">
              <a
                href="/admin"
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-800 flex items-center gap-1.5 transition-colors"
              >
                <Edit3 size={13} /> Kelola Personel di Menu Admin
              </a>
              <button
                onClick={() => setShowStrukturModal(false)}
                className="px-4 py-2 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-xl text-xs font-semibold transition-colors"
              >
                Tutup
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal Print Preview (A5 PDF Inline + Browser Printer Dialog) */}
      <DisposisiPrintModal
        previewUrl={printPreviewItem ? `/api/disposisi/${printPreviewItem.id}/preview-pdf` : null}
        downloadUrl={printPreviewItem ? `/api/disposisi/${printPreviewItem.id}/download` : undefined}
        subtitle={
          printPreviewItem
            ? `Agenda PUU: ${printPreviewItem.agenda_puu || '-'} • ${printPreviewItem.nomor_surat || '-'}`
            : undefined
        }
        onClose={() => setPrintPreviewItem(null)}
      />
    </div>
  );
}
