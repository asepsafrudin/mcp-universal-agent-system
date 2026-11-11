import React from 'react';

export interface LaporanSesditjenData {
  judul: string;
  kepada: string;
  penyusun: string;
  tanggal: string;
  bab_list: Array<{
    judul: string;
    paragraf: Array<{ style: string; text: string }>;
    sub_items: Array<{ type: string; nama: string }>;
  }>;
  tabel_statistik: Array<{
    kode: string;
    nama_bidang: string;
    total_sub: string;
    terisi: string;
  }>;
  bidang_list: Array<{
    nama_bidang: string;
    sub_urusan_list: Array<{
      nama_sub_urusan: string;
      konten: Array<{
        style: string;
        text: string;
        is_bullet: boolean;
        is_heading_letter: boolean;
      }>;
    }>;
  }>;
  blank_spots: string[];
}

export interface SummaryData {
  total_bidang_lampiran: number;
  total_sub_urusan: number;
  total_butir_kewenangan_eksisting: number;
  total_usulan_kl: number;
  total_usulan_daerah: number;
  total_usulan_terintegrasi: number;
  total_regulasi_nspk: number;
  client_submissions_pending: number;
  client_submissions_approved: number;
}

export interface BidangItem {
  kode: string;
  judul: string;
  nama_bidang: string;
  is_new_bidang?: boolean;
  nspk_terkait?: string[];
  dokumen_sumber_gdrive?: Array<{
    instansi?: string;
    daerah?: string;
    file_name?: string;
    filename?: string;
    file_id?: string;
    url?: string;
    gdrive_view_url?: string;
    format?: string;
  }>;
  sub_urusan_list: Array<{
    nomor: number;
    nama_sub_urusan: string;
    kewenangan_eksisting: {
      pusat: { teks_umum: string; butir: Array<{ huruf: string; teks: string }> };
      provinsi: { teks_umum: string; butir: Array<{ huruf: string; teks: string }> };
      kab_kota: { teks_umum: string; butir: Array<{ huruf: string; teks: string }> };
    };
  }>;
  usulan_kl_bidang: Array<{
    instansi: string;
    file_name?: string;
    file_url?: string;
    substansi: string;
    permasalahan: string;
    rekomendasi: string;
    keterangan?: string;
    source_metadata?: any;
  }>;
  usulan_daerah_bidang: Array<{
    daerah: string;
    daerah_nama?: string;
    file_name?: string;
    file_url?: string;
    substansi: string;
    permasalahan: string;
    rekomendasi: string;
    keterangan?: string;
    source_metadata?: any;
  }>;
}

export interface NspkItem {
  bidang: string;
  jenis: string;
  judul_regulasi: string;
  halaman: number;
  nomor_regulasi?: string;
  tahun?: number;
  file_url?: string;
  status_berlaku?: string;
}

export interface KorespondensiItem {
  id: number;
  unique_id: string;
  tanggal_surat: string;
  tahun_arsip?: number | string;
  dari: string;
  hal: string;
  disposisi: string;
  nomor_surat?: string;
  kategori_pengusul?: string;
  lampiran_file_url?: string;
}

export interface CurationItem {
  id: string;
  instansi_pengusul: string;
  tipe_instansi: string;
  nomor_surat_pengantar: string;
  tanggal_surat: string;
  bidang_kode: string;
  nama_sub_urusan: string;
  permasalahan_lapangan: string;
  usulan_rekomendasi_redaksional: string;
  tipologi_perubahan: string;
  status: string;
  submitted_at: string;
  verified_badge: string;
  target_modul?: 'BATANG_TUBUH' | 'LAMPIRAN' | 'BANGDA_SOTK' | 'NSPK';
  catatan_analis?: string;
}

export interface ProblemStructuredItem {
  kategori: string;
  uraian: string[];
}

export interface DetailStructured {
  filename?: string;
  jenis_urusan?: string;
  bidang_urusan?: string;
  sub_urusan?: string;
  responden?: string[];
  masalah_pusat_structured?: ProblemStructuredItem[];
  masalah_daerah_structured?: ProblemStructuredItem[];
  solusi_pusat_list?: string[];
  solusi_daerah_list?: string[];
}

export interface InventarisBangdaItem {
  id: number;
  timestamp: string;
  urusan_konkuren: string;
  bidang_urusan: string;
  sub_urusan: string;
  permasalahan_pusat: string;
  kewenangan_pusat: string;
  nspk_pusat: string;
  anggaran_pusat: string;
  permasalahan_daerah: string;
  kewenangan_daerah: string;
  nspk_daerah: string;
  solusi_pusat: string;
  solusi_daerah: string;
  tindak_lanjut_pusat: string;
  tindak_lanjut_daerah: string;
  detail_structured?: DetailStructured;
}

export interface BatangTubuhItem {
  id: string;
  bab_nomor: string;
  bab_judul: string;
  pasal_nomor: number;
  pasal_label: string;
  kluster_isu: string;
  teks_eksisting: string;
  penjelasan_resmi?: string;
  has_usulan?: boolean;
  status_perubahan?: 'TERDAMPAK_USULAN' | 'STATUS_QUO_TETAP' | string;
  total_usulan_kl?: number;
  total_usulan_daerah?: number;
  structured_blocks?: Array<{
    type: string;
    prefix: string;
    teks: string;
    indent_level: number;
  }>;
  usulan_kl_mk: Array<{
    id?: string;
    instansi: string;
    kategori?: string;
    pilar_dim?: string;
    pilar_label?: string;
    substansi: string;
    masalah?: string;
    uraian: string;
    status_norma?: string;
    status_inventarisasi?: string;
    nomor_surat?: string;
    gdrive_url?: string;
    dim_link?: string;
    source_url?: string;
    source_metadata?: {
      instansi?: string;
      filename?: string;
      source_url?: string;
      source_type?: string;
      nomor_putusan?: string;
      deskripsi_sumber?: string;
      gdrive_view_url?: string;
      nomor_surat?: string;
    };
  }>;
  usulan_daerah: Array<{
    id_dim?: string;
    daerah: string;
    tipe_daerah?: string;
    tingkat_wilayah?: string;
    instansi?: string;
    nomor_surat?: string;
    tanggal_surat?: string;
    penandatangan?: string;
    substansi?: string;
    pokok_substansi?: string;
    permasalahan?: string;
    rekomendasi?: string;
    usulan_perubahan?: string;
    status_norma?: string;
    status_rekomendasi?: string;
    disposisi_kode?: string;
    is_usulan_baru_bold?: boolean;
    format_visual?: {
      has_bold?: boolean;
      has_italic?: boolean;
      has_strikethrough?: boolean;
      is_usulan_baru?: boolean;
    };
    pilar_dim?: string;
    taksonomi_7_pilar?: Record<string, string>;
    gdrive_url?: string;
    filename?: string;
    source_metadata?: {
      daerah?: string;
      filename?: string;
      file_id?: string;
      gdrive_view_url?: string;
    };
    sumber_kutipan?: Array<{
      tipe: string;
      nama_dokumen?: string;
      instansi?: string;
      nomor_surat?: string;
      penandatangan?: string;
      gdrive_url?: string;
      gdrive_download_url?: string;
    }>;
  }>;
}

export interface NaskahAsliPasal {
  nomor: number;
  label: string;
  isi: string;
  teks_lengkap?: string;
  penjelasan?: string;
}

export interface NaskahAsliBab {
  nomor: string;
  judul: string;
  deskripsi: string;
  pasal_range: string;
  pasal_list: NaskahAsliPasal[];
}

export interface NaskahAsliResponse {
  metadata: {
    judul_resmi: string;
    nomor_tahun: string;
    tanggal_pengundangan: string;
    total_pasal: number;
    total_bab: number;
    total_bidang_lampiran: number;
  };
  bab_list: NaskahAsliBab[];
}

export const getSubditMapping = (bidang: string) => {
  const b = (bidang || '').toLowerCase();
  
  // DIREKTORAT SUPD I (Perekonomian & SDA)
  if (b.includes('pertanian')) {
    return {
      direktorat: 'Direktorat SUPD I',
      subdit: 'Subdit Pertanian',
      klp: 'Perekonomian & SDA',
      badgeColor: 'bg-emerald-50 text-emerald-800 border-emerald-200'
    };
  }
  if (b.includes('kehutanan')) {
    return {
      direktorat: 'Direktorat SUPD I',
      subdit: 'Subdit Kehutanan dan Lingkungan Hidup',
      klp: 'Perekonomian & SDA',
      badgeColor: 'bg-emerald-50 text-emerald-800 border-emerald-200'
    };
  }
  if (b.includes('esdm') || b.includes('energi') || b.includes('mineral')) {
    return {
      direktorat: 'Direktorat SUPD I',
      subdit: 'Subdit Energi dan Sumber Daya Mineral',
      klp: 'Perekonomian & SDA',
      badgeColor: 'bg-emerald-50 text-emerald-800 border-emerald-200'
    };
  }
  if (b.includes('pariwisata')) {
    return {
      direktorat: 'Direktorat SUPD I',
      subdit: 'Subdit Pariwisata',
      klp: 'Perekonomian & SDA',
      badgeColor: 'bg-emerald-50 text-emerald-800 border-emerald-200'
    };
  }
  if (b.includes('perdagangan') || b.includes('perindustrian')) {
    return {
      direktorat: 'Direktorat SUPD I',
      subdit: 'Subdit Perdagangan dan Perindustrian',
      klp: 'Perekonomian & SDA',
      badgeColor: 'bg-emerald-50 text-emerald-800 border-emerald-200'
    };
  }
  if (b.includes('koperasi') || b.includes('usaha kecil') || b.includes('penanaman modal')) {
    return {
      direktorat: 'Direktorat SUPD I',
      subdit: 'Subdit KUKM dan Penanaman Modal',
      klp: 'Perekonomian & SDA',
      badgeColor: 'bg-emerald-50 text-emerald-800 border-emerald-200'
    };
  }
  if (b.includes('tenaga kerja') || b.includes('transmigrasi')) {
    return {
      direktorat: 'Direktorat SUPD I',
      subdit: 'Subdit Tenaga Kerja dan Transmigrasi',
      klp: 'Perekonomian & SDA',
      badgeColor: 'bg-emerald-50 text-emerald-800 border-emerald-200'
    };
  }

  // DIREKTORAT SUPD II (Sarana Prasarana & Infrastruktur)
  if (b.includes('pekerjaan umum') || b.includes('penataan ruang')) {
    return {
      direktorat: 'Direktorat SUPD II',
      subdit: 'Subdit Pekerjaan Umum dan Penataan Ruang',
      klp: 'Sarana Prasarana & Infrastruktur',
      badgeColor: 'bg-blue-50 text-blue-800 border-blue-200'
    };
  }
  if (b.includes('perumahan') || b.includes('permukiman') || b.includes('pertanahan')) {
    return {
      direktorat: 'Direktorat SUPD II',
      subdit: 'Subdit Perumahan dan Kawasan Permukiman',
      klp: 'Sarana Prasarana & Infrastruktur',
      badgeColor: 'bg-blue-50 text-blue-800 border-blue-200'
    };
  }
  if (b.includes('perhubungan')) {
    return {
      direktorat: 'Direktorat SUPD II',
      subdit: 'Subdit Perhubungan',
      klp: 'Sarana Prasarana & Infrastruktur',
      badgeColor: 'bg-blue-50 text-blue-800 border-blue-200'
    };
  }
  if (b.includes('kelautan') || b.includes('perikanan')) {
    return {
      direktorat: 'Direktorat SUPD II',
      subdit: 'Subdit Kelautan dan Perikanan',
      klp: 'Sarana Prasarana & Infrastruktur',
      badgeColor: 'bg-blue-50 text-blue-800 border-blue-200'
    };
  }
  if (b.includes('komunikasi') || b.includes('informatika') || b.includes('statistik') || b.includes('persandian')) {
    return {
      direktorat: 'Direktorat SUPD II',
      subdit: 'Subdit Komunikasi, Informatika, Statistik, dan Persandian',
      klp: 'Sarana Prasarana & Infrastruktur',
      badgeColor: 'bg-blue-50 text-blue-800 border-blue-200'
    };
  }
  if (b.includes('lingkungan hidup')) {
    return {
      direktorat: 'Direktorat SUPD II',
      subdit: 'Subdit Lingkungan Hidup',
      klp: 'Sarana Prasarana & Infrastruktur',
      badgeColor: 'bg-blue-50 text-blue-800 border-blue-200'
    };
  }

  // DIREKTORAT SUPD III (Pembangunan Manusia & Kesejahteraan)
  if (b.includes('kesehatan')) {
    return {
      direktorat: 'Direktorat SUPD III',
      subdit: 'Subdit Kesehatan',
      klp: 'Pembangunan Manusia & Kesra',
      badgeColor: 'bg-purple-50 text-purple-800 border-purple-200'
    };
  }
  if (b.includes('sosial')) {
    return {
      direktorat: 'Direktorat SUPD III',
      subdit: 'Subdit Sosial',
      klp: 'Pembangunan Manusia & Kesra',
      badgeColor: 'bg-purple-50 text-purple-800 border-purple-200'
    };
  }
  if (b.includes('pangan')) {
    return {
      direktorat: 'Direktorat SUPD III',
      subdit: 'Subdit Pangan',
      klp: 'Pembangunan Manusia & Kesra',
      badgeColor: 'bg-purple-50 text-purple-800 border-purple-200'
    };
  }
  if (b.includes('budaya') || b.includes('kebudayaan')) {
    return {
      direktorat: 'Direktorat SUPD III',
      subdit: 'Subdit Kebudayaan',
      klp: 'Pembangunan Manusia & Kesra',
      badgeColor: 'bg-purple-50 text-purple-800 border-purple-200'
    };
  }
  if (b.includes('perempuan') || b.includes('anak')) {
    return {
      direktorat: 'Direktorat SUPD III',
      subdit: 'Subdit Pemberdayaan Perempuan dan Perlindungan Anak',
      klp: 'Pembangunan Manusia & Kesra',
      badgeColor: 'bg-purple-50 text-purple-800 border-purple-200'
    };
  }
  if (b.includes('keluarga berencana') || b.includes('penduduk')) {
    return {
      direktorat: 'Direktorat SUPD III',
      subdit: 'Subdit Pengendalian Penduduk dan KB',
      klp: 'Pembangunan Manusia & Kesra',
      badgeColor: 'bg-purple-50 text-purple-800 border-purple-200'
    };
  }

  // DIREKTORAT SUPD IV (Pemerintahan & Tata Kelola)
  if (b.includes('pendidikan')) {
    return {
      direktorat: 'Direktorat SUPD IV',
      subdit: 'Subdit Pendidikan',
      klp: 'Pemerintahan & Tata Kelola',
      badgeColor: 'bg-amber-50 text-amber-800 border-amber-200'
    };
  }
  if (b.includes('ketenteraman') || b.includes('ketertiban') || b.includes('linmas') || b.includes('kebakaran') || b.includes('bencana')) {
    return {
      direktorat: 'Direktorat SUPD IV',
      subdit: 'Subdit Trantibumlinmas',
      klp: 'Pemerintahan & Tata Kelola',
      badgeColor: 'bg-amber-50 text-amber-800 border-amber-200'
    };
  }
  if (b.includes('desa') || b.includes('pemberdayaan masyarakat')) {
    return {
      direktorat: 'Direktorat SUPD IV',
      subdit: 'Subdit Pemberdayaan Masyarakat dan Desa',
      klp: 'Pemerintahan & Tata Kelola',
      badgeColor: 'bg-amber-50 text-amber-800 border-amber-200'
    };
  }
  if (b.includes('kependudukan') || b.includes('pencatatan sipil') || b.includes('adminduk')) {
    return {
      direktorat: 'Direktorat SUPD IV',
      subdit: 'Subdit Administrasi Kependudukan dan Pencatatan Sipil',
      klp: 'Pemerintahan & Tata Kelola',
      badgeColor: 'bg-amber-50 text-amber-800 border-amber-200'
    };
  }
  if (b.includes('pemuda') || b.includes('olahraga')) {
    return {
      direktorat: 'Direktorat SUPD IV',
      subdit: 'Subdit Kepemudaan dan Olahraga',
      klp: 'Pemerintahan & Tata Kelola',
      badgeColor: 'bg-amber-50 text-amber-800 border-amber-200'
    };
  }
  if (b.includes('perpustakaan') || b.includes('kearsipan')) {
    return {
      direktorat: 'Direktorat SUPD IV',
      subdit: 'Subdit Perpustakaan dan Kearsipan',
      klp: 'Pemerintahan & Tata Kelola',
      badgeColor: 'bg-amber-50 text-amber-800 border-amber-200'
    };
  }

  return {
    direktorat: 'Ditjen Bina Bangda',
    subdit: 'Subdit Teknis Terkait',
    klp: 'Lintas Sektor',
    badgeColor: 'bg-slate-50 text-slate-700 border-slate-200'
  };
};

export interface SubditMasterItem {
  id: string;
  nama: string;
  singkatan: string;
  tupoksi_singkat: string;
  bidang_urusan: Array<{
    kode_lampiran: string;
    nama_bidang: string;
    kategori: 'WAJIB_PELAYANAN_DASAR' | 'WAJIB_NON_PELAYANAN_DASAR' | 'PILIHAN' | 'PENUNJANG';
    kategori_label: string;
    sub_count_estimasi: number;
    isu_fokus: string[];
  }>;
}

export interface DirektoratMasterItem {
  id: string;
  nama: string;
  singkatan: string;
  eselon: string;
  kluster: string;
  deskripsi: string;
  badge: {
    bg: string;
    text: string;
    border: string;
    pill: string;
    gradient: string;
  };
  subdit_list: SubditMasterItem[];
}

export const SOTK_BANGDA_MASTER: DirektoratMasterItem[] = [
  {
    id: 'SUPD_I',
    nama: 'Direktorat Sinkronisasi Urusan Pemerintahan Daerah I',
    singkatan: 'Direktorat SUPD I',
    eselon: 'Eselon II.a',
    kluster: 'Perekonomian & Sumber Daya Alam',
    deskripsi: 'Sinkronisasi dan perumusan kebijakan fasilitasi urusan pertanian, kehutanan, ESDM, pariwisata, kelautan & perikanan, perdagangan, perindustrian, koperasi UKM, penanaman modal, serta ketenagakerjaan dan transmigrasi.',
    badge: {
      bg: 'bg-emerald-50/80',
      text: 'text-emerald-900',
      border: 'border-emerald-200',
      pill: 'bg-emerald-100 text-emerald-800 border-emerald-300',
      gradient: 'from-emerald-600 to-teal-700'
    },
    subdit_list: [
      {
        id: 'subdit_pertanian',
        nama: 'Subdirektorat Pertanian',
        singkatan: 'Subdit Pertanian',
        tupoksi_singkat: 'Sinkronisasi kebijakan sarana prasarana pertanian, komoditas tanaman pangan, hortikultura, perkebunan, peternakan, dan kesehatan hewan.',
        bidang_urusan: [
          {
            kode_lampiran: 'X',
            nama_bidang: 'Pertanian',
            kategori: 'PILIHAN',
            kategori_label: 'Urusan Pilihan',
            sub_count_estimasi: 5,
            isu_fokus: ['Sarana Pertanian', 'Prasarana Pertanian', 'Kesehatan Hewan & Kesmavet', 'Penyuluhan Pertanian']
          }
        ]
      },
      {
        id: 'subdit_kehutanan_lh',
        nama: 'Subdirektorat Kehutanan dan Lingkungan Hidup',
        singkatan: 'Subdit Kehutanan & LH',
        tupoksi_singkat: 'Koordinasi urusan tata kelola kawasan hutan lindung & produksi, rehabilitasi DAS, perhutanan sosial, dan konservasi alam.',
        bidang_urusan: [
          {
            kode_lampiran: 'Y',
            nama_bidang: 'Kehutanan',
            kategori: 'PILIHAN',
            kategori_label: 'Urusan Pilihan',
            sub_count_estimasi: 5,
            isu_fokus: ['Planologi Kehutanan', 'Hutan Lindung & Produksi', 'Rehabilitasi & Reklamasi Hutan', 'Perhutanan Sosial']
          }
        ]
      },
      {
        id: 'subdit_esdm',
        nama: 'Subdirektorat Energi dan Sumber Daya Mineral',
        singkatan: 'Subdit ESDM',
        tupoksi_singkat: 'Harmonisasi urusan ketenagalistrikan, energi baru terbarukan (EBT), mineral bukan logam dan batuan pasca perubahan UU Minerba.',
        bidang_urusan: [
          {
            kode_lampiran: 'Z',
            nama_bidang: 'Energi dan Sumber Daya Mineral',
            kategori: 'PILIHAN',
            kategori_label: 'Urusan Pilihan',
            sub_count_estimasi: 5,
            isu_fokus: ['Ketenagalistrikan', 'Energi Baru Terbarukan (EBT)', 'Mineral Bukan Logam & Batuan', 'Geologi & Air Tanah']
          }
        ]
      },
      {
        id: 'subdit_pariwisata',
        nama: 'Subdirektorat Pariwisata',
        singkatan: 'Subdit Pariwisata',
        tupoksi_singkat: 'Sinkronisasi destinasi pariwisata prioritas, promosi/pemasaran pariwisata daerah, industri kreatif, serta SDM kepariwisataan.',
        bidang_urusan: [
          {
            kode_lampiran: 'AA',
            nama_bidang: 'Pariwisata',
            kategori: 'PILIHAN',
            kategori_label: 'Urusan Pilihan',
            sub_count_estimasi: 4,
            isu_fokus: ['Destinasi Pariwisata', 'Pemasaran Pariwisata', 'Industri Pariwisata', 'Kelembagaan & Ekraf']
          }
        ]
      },
      {
        id: 'subdit_kelautan_perikanan',
        nama: 'Subdirektorat Kelautan dan Perikanan',
        singkatan: 'Subdit Kelautan & Perikanan',
        tupoksi_singkat: 'Sinkronisasi tata ruang laut 0-12 mil, pengawasan SDKP, perikanan tangkap, budidaya air tawar/payau/laut, dan mutu hasil perikanan.',
        bidang_urusan: [
          {
            kode_lampiran: 'BB',
            nama_bidang: 'Kelautan dan Perikanan',
            kategori: 'PILIHAN',
            kategori_label: 'Urusan Pilihan',
            sub_count_estimasi: 6,
            isu_fokus: ['Ruang Laut 0-12 Mil', 'Perikanan Tangkap', 'Perikanan Budidaya', 'Pengawasan SDKP', 'Pengolahan & Pemasaran']
          }
        ]
      },
      {
        id: 'subdit_perdagangan_perindustrian',
        nama: 'Subdirektorat Perdagangan dan Perindustrian',
        singkatan: 'Subdit Dag & Industri',
        tupoksi_singkat: 'Harmonisasi stabilisasi pasokan & harga pangan, standarisasi pasar rakyat, ekspor daerah, serta pengembangan kawasan industri & IKM.',
        bidang_urusan: [
          {
            kode_lampiran: 'CC',
            nama_bidang: 'Perdagangan',
            kategori: 'PILIHAN',
            kategori_label: 'Urusan Pilihan',
            sub_count_estimasi: 6,
            isu_fokus: ['Perdagangan Dalam Negeri', 'Stabilisasi Pasokan & Harga', 'Perdagangan Luar Negeri / Ekspor', 'Metrologi Legal']
          },
          {
            kode_lampiran: 'DD',
            nama_bidang: 'Perindustrian',
            kategori: 'PILIHAN',
            kategori_label: 'Urusan Pilihan',
            sub_count_estimasi: 4,
            isu_fokus: ['Rencana Induk Industri (RPIP/RPIK)', 'Kawasan Industri', 'Industri Kecil & Menengah (IKM)']
          }
        ]
      },
      {
        id: 'subdit_kukm_penanaman_modal',
        nama: 'Subdirektorat KUKM dan Penanaman Modal',
        singkatan: 'Subdit KUKM & PM',
        tupoksi_singkat: 'Sinkronisasi kemudahan berusaha, pelayanan OSS-RBA di DPMPTSP, fasilitasi pembiayaan UMKM, dan pengawasan koperasi lintas daerah.',
        bidang_urusan: [
          {
            kode_lampiran: 'K',
            nama_bidang: 'Koperasi, Usaha Kecil, dan Menengah',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 4,
            isu_fokus: ['Kelembagaan Koperasi', 'Pemberdayaan Usaha Mikro & Kecil', 'Pembiayaan UMKM', 'Pemeriksaan Koperasi']
          },
          {
            kode_lampiran: 'P',
            nama_bidang: 'Penanaman Modal',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 5,
            isu_fokus: ['Pelayanan Terpadu DPMPTSP', 'Sistem OSS-RBA', 'Promosi Penanaman Modal', 'Pengendalian Pelaksanaan PM']
          }
        ]
      },
      {
        id: 'subdit_tenaga_kerja_transmigrasi',
        nama: 'Subdirektorat Tenaga Kerja dan Transmigrasi',
        singkatan: 'Subdit Naker & Transmigrasi',
        tupoksi_singkat: 'Koordinasi pelatihan vokasi BLK, penempatan naker, hubungan industrial & upah minimum, serta revitalisasi kawasan transmigrasi.',
        bidang_urusan: [
          {
            kode_lampiran: 'H',
            nama_bidang: 'Tenaga Kerja',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 5,
            isu_fokus: ['Pelatihan Kerja & Vokasi', 'Penempatan Tenaga Kerja (AKAD/AKAL)', 'Hubungan Industrial & Upah Minimum', 'Pengawasan Naker']
          },
          {
            kode_lampiran: 'EE',
            nama_bidang: 'Transmigrasi',
            kategori: 'PILIHAN',
            kategori_label: 'Urusan Pilihan',
            sub_count_estimasi: 4,
            isu_fokus: ['Perencanaan Kawasan Transmigrasi', 'Pembangunan Permukiman Transmigrasi', 'Pengembangan Satuan Permukiman']
          }
        ]
      }
    ]
  },
  {
    id: 'SUPD_II',
    nama: 'Direktorat Sinkronisasi Urusan Pemerintahan Daerah II',
    singkatan: 'Direktorat SUPD II',
    eselon: 'Eselon II.a',
    kluster: 'Sarana Prasarana & Infrastruktur',
    deskripsi: 'Sinkronisasi dan perumusan kebijakan teknis urusan pekerjaan umum dan penataan ruang, perumahan rakyat & kawasan permukiman, pertanahan, perhubungan, lingkungan hidup, serta komunikasi, informatika, statistik dan persandian.',
    badge: {
      bg: 'bg-blue-50/80',
      text: 'text-blue-900',
      border: 'border-blue-200',
      pill: 'bg-blue-100 text-blue-800 border-blue-300',
      gradient: 'from-blue-600 to-indigo-700'
    },
    subdit_list: [
      {
        id: 'subdit_pu_pr',
        nama: 'Subdirektorat Pekerjaan Umum dan Penataan Ruang',
        singkatan: 'Subdit PU & Penataan Ruang',
        tupoksi_singkat: 'Sinkronisasi infrastruktur jalan/jembatan daerah, sumber daya air (irigasi/bendung), air minum (SPAM), sanitasi, jasa konstruksi, serta kesesuaian RTRW/RDTR.',
        bidang_urusan: [
          {
            kode_lampiran: 'C',
            nama_bidang: 'Pekerjaan Umum dan Penataan Ruang',
            kategori: 'WAJIB_PELAYANAN_DASAR',
            kategori_label: 'Wajib Pelayanan Dasar',
            sub_count_estimasi: 6,
            isu_fokus: ['Sumber Daya Air & Irigasi', 'Bina Marga / Jalan Daerah', 'Cipta Karya & SPAM', 'Jasa Konstruksi', 'Penataan Ruang (RTRW/RDTR/KKPR)']
          }
        ]
      },
      {
        id: 'subdit_perumahan_pertanahan',
        nama: 'Subdirektorat Perumahan dan Kawasan Permukiman',
        singkatan: 'Subdit Perumahan & Pertanahan',
        tupoksi_singkat: 'Harmonisasi penyediaan rumah layak huni (RTLH), penanganan kawasan permukiman kumuh, PSU perumahan, serta fasilitasi redistribusi tanah & izin lokasi/KKPR.',
        bidang_urusan: [
          {
            kode_lampiran: 'D',
            nama_bidang: 'Perumahan Rakyat dan Kawasan Permukiman',
            kategori: 'WAJIB_PELAYANAN_DASAR',
            kategori_label: 'Wajib Pelayanan Dasar',
            sub_count_estimasi: 5,
            isu_fokus: ['Penyediaan Rumah Layak Huni (RTLH)', 'Pencegahan & Peningkatan Kualitas Permukiman Kumuh', 'Prasarana, Sarana, dan Utilitas (PSU)']
          },
          {
            kode_lampiran: 'N',
            nama_bidang: 'Pertanahan',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 4,
            isu_fokus: ['Izin Lokasi / KKPR Pertanahan', 'Pengadaan Tanah Kepentingan Umum', 'Penyelesaian Sengketa Tanah Garapan', 'Ganti Kerugian Tanah']
          }
        ]
      },
      {
        id: 'subdit_perhubungan',
        nama: 'Subdirektorat Perhubungan',
        singkatan: 'Subdit Perhubungan',
        tupoksi_singkat: 'Sinkronisasi manajemen lalu lintas jalan, angkutan umum daerah, terminal tipe B/C, pelabuhan penyeberangan pengumpan lokal, dan keselamatan transportasi.',
        bidang_urusan: [
          {
            kode_lampiran: 'O',
            nama_bidang: 'Perhubungan',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 6,
            isu_fokus: ['Lalu Lintas & Angkutan Jalan (LLAJ)', 'Terminal Tipe B & C', 'Pelabuhan Pengumpan & Sungai/Danau/Penyeberangan', 'Pengujian Kendaraan Bermotor (KIR)']
          }
        ]
      },
      {
        id: 'subdit_lingkungan_hidup',
        nama: 'Subdirektorat Lingkungan Hidup',
        singkatan: 'Subdit Lingkungan Hidup',
        tupoksi_singkat: 'Koordinasi pengelolaan sampah & TPA regional, persetujuan lingkungan (AMDAL/UKL-UPL), perlindungan keanekaragaman hayati, dan pengawasan limbah B3.',
        bidang_urusan: [
          {
            kode_lampiran: 'M',
            nama_bidang: 'Lingkungan Hidup',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 6,
            isu_fokus: ['Pengelolaan Sampah & TPA Regional', 'Persetujuan Lingkungan (AMDAL)', 'Pencemaran Air & Udara', 'Limbah B3', 'Keanekaragaman Hayati']
          }
        ]
      },
      {
        id: 'subdit_kominfo_statistik_persandian',
        nama: 'Subdirektorat Komunikasi, Informatika, Statistik, dan Persandian',
        singkatan: 'Subdit Kominfo, Stat & Sandi',
        tupoksi_singkat: 'Harmonisasi Sistem Pemerintahan Berbasis Elektronik (SPBE), integrasi Satu Data Indonesia daerah, keamanan informasi persandian, dan infrastruktur internet pedesaan.',
        bidang_urusan: [
          {
            kode_lampiran: 'Q',
            nama_bidang: 'Komunikasi dan Informatika',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 4,
            isu_fokus: ['Infrastruktur TIK & Broadband', 'Penyelenggaraan SPBE Daerah', 'Pengelolaan Informasi & Komunikasi Publik']
          },
          {
            kode_lampiran: 'R',
            nama_bidang: 'Statistik',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 3,
            isu_fokus: ['Statistik Sektoral Daerah', 'Satu Data Indonesia (SDI) Daerah', 'Metadata Statistik']
          },
          {
            kode_lampiran: 'S',
            nama_bidang: 'Persandian',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 3,
            isu_fokus: ['Pengamanan Informasi Pemda', 'Sertifikat Elektronik & CSIRT Daerah', 'Tata Kelola Persandian']
          }
        ]
      }
    ]
  },
  {
    id: 'SUPD_III',
    nama: 'Direktorat Sinkronisasi Urusan Pemerintahan Daerah III',
    singkatan: 'Direktorat SUPD III',
    eselon: 'Eselon II.a',
    kluster: 'Pembangunan Manusia & Kesejahteraan Rakyat (PMK)',
    deskripsi: 'Sinkronisasi dan perumusan kebijakan urusan kesehatan, sosial, ketahanan pangan, kebudayaan, pemberdayaan perempuan dan perlindungan anak, serta pengendalian penduduk dan keluarga berencana.',
    badge: {
      bg: 'bg-purple-50/80',
      text: 'text-purple-900',
      border: 'border-purple-200',
      pill: 'bg-purple-100 text-purple-800 border-purple-300',
      gradient: 'from-blue-800 to-slate-900'
    },
    subdit_list: [
      {
        id: 'subdit_kesehatan',
        nama: 'Subdirektorat Kesehatan',
        singkatan: 'Subdit Kesehatan',
        tupoksi_singkat: 'Harmonisasi SPM Kesehatan 100%, transformasi layanan rujukan RSUD & Puskesmas, redistribusi dokter spesialis, penurunan stunting, dan integrasi BPJS PBI.',
        bidang_urusan: [
          {
            kode_lampiran: 'B',
            nama_bidang: 'Kesehatan',
            kategori: 'WAJIB_PELAYANAN_DASAR',
            kategori_label: 'Wajib Pelayanan Dasar',
            sub_count_estimasi: 5,
            isu_fokus: ['SPM Kesehatan 12 Indikator', 'Layanan Kesehatan Primer (Puskesmas/Pustu)', 'RSUD Rujukan Daerah', 'Farmasi & Alkes', 'SDM Dokter Spesialis']
          }
        ]
      },
      {
        id: 'subdit_sosial',
        nama: 'Subdirektorat Sosial',
        singkatan: 'Subdit Sosial',
        tupoksi_singkat: 'Sinkronisasi SPM Sosial, penanganan Pemerlu Pelayanan Kesejahteraan Sosial (PPKS), standar panti sosial, dan penanganan kemiskinan ekstrem.',
        bidang_urusan: [
          {
            kode_lampiran: 'F',
            nama_bidang: 'Sosial',
            kategori: 'WAJIB_PELAYANAN_DASAR',
            kategori_label: 'Wajib Pelayanan Dasar',
            sub_count_estimasi: 5,
            isu_fokus: ['SPM Sosial (Panti & Non-Panti)', 'Rehabilitasi Sosial PPKS', 'Perlindungan & Jaminan Sosial Bencana', 'Pemberdayaan Sosial Fakir Miskin']
          }
        ]
      },
      {
        id: 'subdit_pangan',
        nama: 'Subdirektorat Pangan',
        singkatan: 'Subdit Pangan',
        tupoksi_singkat: 'Koordinasi cadangan pangan pemerintah daerah (CPPD), sistem kewaspadaan pangan dan gizi (SKPG), logistik distribusi, dan keamanan pangan segar (PSAT).',
        bidang_urusan: [
          {
            kode_lampiran: 'L',
            nama_bidang: 'Pangan',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 4,
            isu_fokus: ['Cadangan Pangan Pemerintah Daerah (CPPD)', 'Peta Kerawanan Pangan (FSVA)', 'Distribusi & Stabilisasi Pasokan', 'Pengawasan Keamanan Pangan Segar']
          }
        ]
      },
      {
        id: 'subdit_kebudayaan',
        nama: 'Subdirektorat Kebudayaan',
        singkatan: 'Subdit Kebudayaan',
        tupoksi_singkat: 'Sinkronisasi pelestarian dan penetapan cagar budaya provinsi/kab/kota, pengelolaan museum daerah, dan pembinaan 10 objek pemajuan kebudayaan (OPK).',
        bidang_urusan: [
          {
            kode_lampiran: 'T',
            nama_bidang: 'Kebudayaan',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 4,
            isu_fokus: ['Pelestarian Cagar Budaya', 'Pengelolaan Museum Daerah', 'Pokok Pikiran Kebudayaan Daerah (PPKD)', 'Kesenian Tradisional']
          }
        ]
      },
      {
        id: 'subdit_pppa',
        nama: 'Subdirektorat Pemberdayaan Perempuan dan Perlindungan Anak',
        singkatan: 'Subdit PPPA',
        tupoksi_singkat: 'Harmonisasi kelembagaan UPTD PPA daerah, respon penanganan kekerasan perempuan/anak, Kabupaten/Kota Layak Anak (KLA), dan PPRG.',
        bidang_urusan: [
          {
            kode_lampiran: 'I',
            nama_bidang: 'Pemberdayaan Perempuan dan Perlindungan Anak',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 5,
            isu_fokus: ['Pengarusutamaan Gender (PUG/PPRG)', 'Layanan UPTD PPA', 'Perlindungan Khusus Anak', 'Kabupaten/Kota Layak Anak (KLA)']
          }
        ]
      },
      {
        id: 'subdit_pengendalian_penduduk_kb',
        nama: 'Subdirektorat Pengendalian Penduduk dan Keluarga Berencana',
        singkatan: 'Subdit Dalduk & KB',
        tupoksi_singkat: 'Sinkronisasi grand design pembangunan kependudukan (GDPK), pemenuhan sarana faskes KB daerah, dan pembinaan tenaga lapangan KB.',
        bidang_urusan: [
          {
            kode_lampiran: 'J',
            nama_bidang: 'Pengendalian Penduduk dan Keluarga Berencana',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 4,
            isu_fokus: ['Grand Design Kependudukan (GDPK)', 'Pelayanan KB Pasca Persalinan', 'Advokasi & KIE Kependudukan', 'Kader Penggerak KB']
          }
        ]
      }
    ]
  },
  {
    id: 'SUPD_IV',
    nama: 'Direktorat Sinkronisasi Urusan Pemerintahan Daerah IV',
    singkatan: 'Direktorat SUPD IV',
    eselon: 'Eselon II.a',
    kluster: 'Politik, Pemerintahan, Trantibum & Pemberdayaan Desa',
    deskripsi: 'Sinkronisasi dan perumusan kebijakan urusan pendidikan, ketenteraman & ketertiban umum serta linmas, pemberdayaan masyarakat & desa, administrasi kependudukan dan pencatatan sipil, kepemudaan & olahraga, serta perpustakaan dan kearsipan.',
    badge: {
      bg: 'bg-amber-50/80',
      text: 'text-amber-900',
      border: 'border-amber-200',
      pill: 'bg-amber-100 text-amber-800 border-amber-300',
      gradient: 'from-amber-600 to-orange-700'
    },
    subdit_list: [
      {
        id: 'subdit_pendidikan',
        nama: 'Subdirektorat Pendidikan',
        singkatan: 'Subdit Pendidikan',
        tupoksi_singkat: 'Sinkronisasi SPM Pendidikan, pembagian wewenang SMA/SMK (Provinsi) dan SD/SMP (Kab/Kota), distribusi guru PPPK daerah, serta sarpras sekolah.',
        bidang_urusan: [
          {
            kode_lampiran: 'A',
            nama_bidang: 'Pendidikan',
            kategori: 'WAJIB_PELAYANAN_DASAR',
            kategori_label: 'Wajib Pelayanan Dasar',
            sub_count_estimasi: 5,
            isu_fokus: ['SPM Pendidikan PAUD/SD/SMP/SMA', 'Kewenangan SMA/SMK/SLB (Provinsi)', 'Kewenangan SD/SMP/PAUD/PNF (Kab/Kota)', 'Pendidik & Tenaga Kependidikan', 'Kurikulum Muatan Lokal']
          }
        ]
      },
      {
        id: 'subdit_trantibumlinmas',
        nama: 'Subdirektorat Ketenteraman, Ketertiban Umum, dan Perlindungan Masyarakat',
        singkatan: 'Subdit Trantibumlinmas',
        tupoksi_singkat: 'Harmonisasi SPM Trantibumlinmas, penguatan Satpol PP dalam penegakan Perda/Perkada, pemadam kebakaran & penyelamatan, serta kesiapsiagaan BPBD.',
        bidang_urusan: [
          {
            kode_lampiran: 'E',
            nama_bidang: 'Ketenteraman, Ketertiban Umum, dan Perlindungan Masyarakat',
            kategori: 'WAJIB_PELAYANAN_DASAR',
            kategori_label: 'Wajib Pelayanan Dasar',
            sub_count_estimasi: 5,
            isu_fokus: ['SPM Trantibum Satpol PP', 'SPM Pemadam Kebakaran & Penyelamatan', 'SPM Penanggulangan Bencana (BPBD)', 'Penegakan Perda & Perkada', 'Satlinmas Desa/Kelurahan']
          }
        ]
      },
      {
        id: 'subdit_pmd',
        nama: 'Subdirektorat Pemberdayaan Masyarakat dan Desa',
        singkatan: 'Subdit PMD',
        tupoksi_singkat: 'Sinkronisasi pembinaan penataan desa, lembaga kemasyarakatan desa (RT/RW/LPM/PKK), BUMDesa, dan sinergi pendampingan pembangunan perdesaan.',
        bidang_urusan: [
          {
            kode_lampiran: 'G',
            nama_bidang: 'Pemberdayaan Masyarakat dan Desa',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 4,
            isu_fokus: ['Penataan Desa & Kawasan Perdesaan', 'Lembaga Kemasyarakatan Desa (LKD/LAD)', 'Pemberdayaan Ekonomi Desa & BUMDesa', 'Pemanfaatan Teknologi Tepat Guna']
          }
        ]
      },
      {
        id: 'subdit_admindukcapil',
        nama: 'Subdirektorat Administrasi Kependudukan dan Pencatatan Sipil',
        singkatan: 'Subdit Admindukcapil',
        tupoksi_singkat: 'Koordinasi pemanfaatan data NIK lintas sektor daerah, pelayanan jemput bola administrasi kependudukan, aktivasi IKD, dan SIAK Terpusat.',
        bidang_urusan: [
          {
            kode_lampiran: 'U',
            nama_bidang: 'Administrasi Kependudukan dan Pencatatan Sipil',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 4,
            isu_fokus: ['Pencatatan Biodata & Perekaman KTP-el / IKD', 'Penerbitan Akta Pencatatan Sipil', 'Pemanfaatan Data Kependudukan Sektoral', 'SIAK Terpusat']
          }
        ]
      },
      {
        id: 'subdit_pemuda_olahraga',
        nama: 'Subdirektorat Kepemudaan dan Olahraga',
        singkatan: 'Subdit Pemuda & Olahraga',
        tupoksi_singkat: 'Harmonisasi pembinaan kepemudaan daerah, Desain Olahraga Daerah (DOD), sarpras gelanggang olahraga (GOR/Stadion), dan pembinaan atlet daerah.',
        bidang_urusan: [
          {
            kode_lampiran: 'V',
            nama_bidang: 'Kepemudaan dan Olahraga',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 4,
            isu_fokus: ['Penyadaran & Pemberdayaan Pemuda', 'Pembinaan Olahraga Prestasi (KONI/NPC)', 'Olahraga Pendidikan & Olahraga Masyarakat (KORMI)', 'Sarana Prasarana Olahraga']
          }
        ]
      },
      {
        id: 'subdit_perpustakaan_kearsipan',
        nama: 'Subdirektorat Perpustakaan dan Kearsipan',
        singkatan: 'Subdit Perpus & Kearsipan',
        tupoksi_singkat: 'Sinkronisasi standarisasi perpustakaan daerah, indeks literasi masyarakat, pengelolaan arsip dinamis/statis, dan implementasi aplikasi SRIKANDI.',
        bidang_urusan: [
          {
            kode_lampiran: 'W',
            nama_bidang: 'Perpustakaan',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 3,
            isu_fokus: ['Pembinaan Perpustakaan Umum & Sekolah', 'Koleksi Naskah Kuno Daerah', 'Tingkat Kegemaran Membaca (TGM)']
          },
          {
            kode_lampiran: 'FF',
            nama_bidang: 'Kearsipan',
            kategori: 'WAJIB_NON_PELAYANAN_DASAR',
            kategori_label: 'Wajib Non-Pelayanan Dasar',
            sub_count_estimasi: 3,
            isu_fokus: ['Pengelolaan Arsip Dinamis & Aplikasi SRIKANDI', 'Penyelamatan Arsip Statis', 'Pengawasan Kearsipan Eksternal Pemda']
          }
        ]
      }
    ]
  },
  {
    id: 'PEIPD',
    nama: 'Direktorat Perencanaan, Evaluasi dan Informasi Pembangunan Daerah',
    singkatan: 'Direktorat PEIPD',
    eselon: 'Eselon II.a',
    kluster: 'Koordinasi Perencanaan, Evaluasi Makro & Sistem Informasi (SIPD)',
    deskripsi: 'Koordinasi perumusan kebijakan perencanaan pembangunan daerah (RPJPD, RPJMD, RKPD), evaluasi rancangan Perda perencanaan daerah, penyelarasan target RKP-RKPD, serta pengelolaan Sistem Informasi Pemerintahan Daerah (SIPD RI).',
    badge: {
      bg: 'bg-cyan-50/80',
      text: 'text-cyan-900',
      border: 'border-cyan-200',
      pill: 'bg-cyan-100 text-cyan-800 border-cyan-300',
      gradient: 'from-cyan-600 to-blue-700'
    },
    subdit_list: [
      {
        id: 'subdit_wilayah_1',
        nama: 'Subdirektorat Perencanaan dan Evaluasi Wilayah I',
        singkatan: 'Subdit PE Wilayah I',
        tupoksi_singkat: 'Fasilitasi, evaluasi, dan sinkronisasi dokumen perencanaan pembangunan daerah (RPJPD/RPJMD/RKPD) wilayah Sumatera dan Jawa.',
        bidang_urusan: [
          {
            kode_lampiran: 'PENUNJANG_1',
            nama_bidang: 'Perencanaan Pembangunan Wilayah I (Sumatera & Jawa)',
            kategori: 'PENUNJANG',
            kategori_label: 'Fungsi Penunjang & Koordinasi Wilayah',
            sub_count_estimasi: 4,
            isu_fokus: ['Evaluasi Ranperda RPJPD/RPJMD', 'Fasilitasi RKPD Tahunan', 'Konsistensi Program Prioritas RKP']
          }
        ]
      },
      {
        id: 'subdit_wilayah_2',
        nama: 'Subdirektorat Perencanaan dan Evaluasi Wilayah II',
        singkatan: 'Subdit PE Wilayah II',
        tupoksi_singkat: 'Fasilitasi, evaluasi, dan sinkronisasi dokumen perencanaan pembangunan daerah (RPJPD/RPJMD/RKPD) wilayah Bali, Nusa Tenggara, dan Kalimantan.',
        bidang_urusan: [
          {
            kode_lampiran: 'PENUNJANG_2',
            nama_bidang: 'Perencanaan Pembangunan Wilayah II (Bali, Nusra, Kalimantan)',
            kategori: 'PENUNJANG',
            kategori_label: 'Fungsi Penunjang & Koordinasi Wilayah',
            sub_count_estimasi: 4,
            isu_fokus: ['Evaluasi Ranperda RPJMD Wilayah II', 'Sinergi Mitra IKN Kalimantan', 'Sinkronisasi Target Makro Ekonomi Daerah']
          }
        ]
      },
      {
        id: 'subdit_wilayah_3',
        nama: 'Subdirektorat Perencanaan dan Evaluasi Wilayah III',
        singkatan: 'Subdit PE Wilayah III',
        tupoksi_singkat: 'Fasilitasi, evaluasi, dan sinkronisasi dokumen perencanaan pembangunan daerah wilayah Sulawesi, Maluku, dan Papua (Termasuk Otsus Papua).',
        bidang_urusan: [
          {
            kode_lampiran: 'PENUNJANG_3',
            nama_bidang: 'Perencanaan Pembangunan Wilayah III (Sulawesi, Maluku, Papua)',
            kategori: 'PENUNJANG',
            kategori_label: 'Fungsi Penunjang & Koordinasi Wilayah',
            sub_count_estimasi: 4,
            isu_fokus: ['Evaluasi RPJMD Wilayah III', 'Rencana Induk Pembangunan Papua (RIPPP)', 'Evaluasi DOB Papua']
          }
        ]
      },
      {
        id: 'subdit_sipd',
        nama: 'Subdirektorat Pengelolaan Data dan Informasi Pembangunan Daerah',
        singkatan: 'Subdit Data & SIPD',
        tupoksi_singkat: 'Pengembangan, pemeliharaan, dan integrasi Sistem Informasi Pemerintahan Daerah (SIPD RI Modul e-Database & e-Planning Pembangunan Daerah).',
        bidang_urusan: [
          {
            kode_lampiran: 'PENUNJANG_DATA',
            nama_bidang: 'Sistem Informasi Pemerintahan Daerah (SIPD RI)',
            kategori: 'PENUNJANG',
            kategori_label: 'Sistem Informasi & Satu Data',
            sub_count_estimasi: 4,
            isu_fokus: ['Integrasi SIPD Modul Perencanaan', 'e-Database Pembangunan Daerah (8 Kelompok)', 'Interoperabilitas SIPD - Krisna - SPBE']
          }
        ]
      }
    ]
  },
  {
    id: 'SEKRETARIAT',
    nama: 'Sekretariat Direktorat Jenderal Bina Pembangunan Daerah',
    singkatan: 'Sekretariat Ditjen',
    eselon: 'Eselon II.a',
    kluster: 'Dukungan Manajemen, Regulasi PUU & Tata Usaha Internal',
    deskripsi: 'Koordinasi pelaksanaan tugas, pembinaan, dan pemberian dukungan administrasi ke seluruh unit organisasi di lingkungan Ditjen Bina Pembangunan Daerah, termasuk perumusan rancangan PUU revisi evaluasi UU 23/2014.',
    badge: {
      bg: 'bg-slate-50/80',
      text: 'text-slate-900',
      border: 'border-slate-200',
      pill: 'bg-slate-200 text-slate-800 border-slate-300',
      gradient: 'from-slate-700 to-slate-900'
    },
    subdit_list: [
      {
        id: 'bagian_puu',
        nama: 'Bagian Substansi Perundang-undangan',
        singkatan: 'Bagian PUU',
        tupoksi_singkat: 'Harmonisasi naskah akademik, perumusan regulasi perundang-undangan, evaluasi UU 23/2014, fasilitasi advokasi hukum, dan telaah regulasi sektoral.',
        bidang_urusan: [
          {
            kode_lampiran: 'PUU_EVALUASI',
            nama_bidang: 'Harmonisasi Regulasi & Evaluasi 10 Tahun UU 23/2014',
            kategori: 'PENUNJANG',
            kategori_label: 'Koordinator Regulasi & Naskah Akademik',
            sub_count_estimasi: 5,
            isu_fokus: ['Evaluasi Pembagian Urusan Konkuren', 'Kompilasi 849 NSPK K/L', 'Inventarisasi Masalah Ditjen Bangda', 'Penyusunan RUU Revisi Pemda']
          }
        ]
      },
      {
        id: 'bagian_perencanaan',
        nama: 'Bagian Perencanaan',
        singkatan: 'Bagian Perencanaan',
        tupoksi_singkat: 'Penyusunan rencana kerja, koordinasi DIPA Ditjen Bangda, monitoring evaluasi program, dan penyusunan LAKIP Ditjen.',
        bidang_urusan: [
          {
            kode_lampiran: 'RENJA_BANGDA',
            nama_bidang: 'Perencanaan Program & Anggaran Ditjen Bangda',
            kategori: 'PENUNJANG',
            kategori_label: 'Dukungan Manajemen',
            sub_count_estimasi: 3,
            isu_fokus: ['Renstra Ditjen Bangda', 'Penyusunan RKA-K/L & DIPA', 'Laporan Akuntabilitas Kinerja (LAKIP)']
          }
        ]
      },
      {
        id: 'bagian_keuangan_bmn',
        nama: 'Bagian Keuangan dan Pengelolaan BMN',
        singkatan: 'Bagian Keuangan & BMN',
        tupoksi_singkat: 'Pelaksanaan perbendaharaan, verifikasi pertanggungjawaban anggaran, akuntansi SAIBA/SAKTI, dan pengelolaan BMN Ditjen Bangda.',
        bidang_urusan: [
          {
            kode_lampiran: 'KEU_BMN',
            nama_bidang: 'Pengelolaan Keuangan & Barang Milik Negara',
            kategori: 'PENUNJANG',
            kategori_label: 'Dukungan Manajemen',
            sub_count_estimasi: 3,
            isu_fokus: ['Penatausahaan Keuangan & LPJ', 'Pengelolaan BMN Ditjen Bangda', 'Tindak Lanjut Pemeriksaan BPK/Itjen']
          }
        ]
      },
      {
        id: 'bagian_tu_kepegawaian',
        nama: 'Bagian Tata Usaha dan Kepegawaian',
        singkatan: 'Bagian TU & SDM',
        tupoksi_singkat: 'Tata naskah dinas persuratan, protokol pimpinan, pengelolaan kepegawaian, jabatan fungsional, dan tata kelola rumah tangga internal.',
        bidang_urusan: [
          {
            kode_lampiran: 'TU_SDM',
            nama_bidang: 'Tata Usaha, Naskah Dinas & Kepegawaian',
            kategori: 'PENUNJANG',
            kategori_label: 'Dukungan Manajemen',
            sub_count_estimasi: 3,
            isu_fokus: ['Tata Naskah Dinas Elektronik', 'Pengembangan Karir & SDM Bangda', 'Protokoler & Rumah Tangga']
          }
        ]
      }
    ]
  }
];

export const formatTextWithBold = (text: string): React.ReactNode => {
  if (!text) return text;
  const parts = text.split(/(\*\*.*?\*\*)/g);
  return React.createElement(
    React.Fragment,
    null,
    parts.map((part, index) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        const boldText = part.slice(2, -2);
        return React.createElement(
          'strong',
          { key: index, className: 'font-extrabold text-amber-950 bg-amber-100/90 px-1 py-0.5 rounded shadow-2xs' },
          boldText
        );
      }
      return React.createElement('span', { key: index }, part);
    })
  );
};

export interface PdfTocBab {
  nomor: string;
  judul: string;
  page: number;
}

export interface PdfTocPasal {
  nomor: number;
  label: string;
  page: number;
  bab?: string;
}

export interface PdfTocLampiran {
  title: string;
  page: number;
}

export interface PdfTocMap {
  metadata: {
    title: string;
    total_pages: number;
    segments: {
      batang_tubuh: { start_page: number; end_page: number; total_pasal: number; total_bab: number };
      penjelasan: { start_page: number; end_page: number; penjelasan_umum_page: number; penjelasan_pdp_page: number };
      lampiran: { start_page: number; end_page: number; total_bidang: number };
    };
  };
  bab_list: PdfTocBab[];
  pasal_list: PdfTocPasal[];
  penjelasan_umum: { label: string; page: number };
  penjelasan_list: PdfTocPasal[];
  lampiran_list: PdfTocLampiran[];
}

export interface KonsideranMenimbangItem {
  huruf: string;
  kategori: string;
  kategori_badge: string;
  esensi: string;
  teks: string;
  fokus: string;
}

export interface KonsideranUudItem {
  pasal: string;
  substansi: string;
  implikasi: string;
}

export interface KonsideranData {
  metadata: {
    judul_resmi: string;
    lembaran_negara: string;
    tambahan_lembaran_negara: string;
    tanggal_pengesahan: string;
    tanggal_pengundangan: string;
    pejabat_mengesahkan: string;
    pejabat_mengundangkan: string;
    sumber_dokumen: string;
    total_halaman_pdf: number;
    total_bab: number;
    total_pasal: number;
    total_bidang_lampiran: number;
    status_verifikasi: string;
    last_updated: string;
  };
  menimbang: KonsideranMenimbangItem[];
  mengingat: {
    teks_asli: string;
    daftar_rujukan_uud: KonsideranUudItem[];
    klausa_persetujuan: string;
  };
  penjelasan_umum: {
    teks_lengkap: string;
    total_karakter: number;
  };
}

export interface KonsideranResponse {
  status: string;
  data: KonsideranData;
}



