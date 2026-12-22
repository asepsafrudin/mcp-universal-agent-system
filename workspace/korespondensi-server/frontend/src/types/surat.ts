export interface SuratInternalData {
  id: number;
  unique_id: string;
  nomor_nd: string;
  dari: string;
  dari_full?: string;
  hal: string;
  tanggal_surat?: string;
  no_agenda_dispo?: string;
  agenda_puu?: string;
  is_puu?: boolean;
  tanggal_diterima_puu?: string;
  tanggal_disposisi_puu?: string;
  pic_name?: string;
  pic_kontak?: string;
  ketua_tim?: string[];
  anggota_tim?: string[];
  status_pengiriman?: string;
  status_disposisi?: string;
  catatan?: string;
  catatan_pic?: string;
  drive_file_url?: string;
  posisi?: string;
  diteruskan_kepada?: string;
  created_at?: string;
  updated_at?: string;
}

export interface SuratEksternalData {
  id: number;
  nomor_surat: string;
  surat_dari: string;
  perihal: string;
  tanggal_surat: string;
  no_agenda_dispo?: string;
  agenda_puu?: string;
  tgl_diterima_ula: string;
  tgl_disposisi_ses: string;
  tgl_diterima_puu: string;
  tgl_disposisi_puu?: string;
  is_verified_puu: boolean;
  verified_at: string;
  diteruskan_kepada: string;
  drive_file_url: string;
  ai_summary_points?: string;
}
