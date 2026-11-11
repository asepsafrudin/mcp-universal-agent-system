export interface User {
  id: string;
  nama: string;
  email: string;
  role: string;
  nip?: string;
  jabatan?: string;
  unit_kerja?: string;
  email_personal?: string;
  no_hp?: string;
  is_active: number;
  created_at?: string;
}

export interface Pegawai {
  id: string;
  nama: string;
  nip: string;
  pangkat_golongan?: string;
  jabatan_id?: string;
  entitas_id?: string;
  peran_tim?: string;
  aktif: number;
  nama_jabatan?: string;
  nama_entitas?: string;
  kode_entitas?: string;
  jabatan_nama?: string;
  unit_kerja?: string;
}

export interface Jabatan {
  id: string;
  kode: string;
  nama: string;
  level: number;
  aktif: number;
}

export interface Entitas {
  id: string;
  kode: string;
  nama: string;
  nama_lengkap?: string;
  tipe: string;
  parent_id?: string;
  urutan: number;
  aktif: number;
  nama_parent?: string;
  uraian_tugas?: string;
}

export interface Istilah {
  id: number;
  kategori: string;
  kode: string;
  label: string;
  aktif: boolean;
}

export interface RoleMeta {
  label: string;
  color: string;
  desc: string;
}

export interface UserModalProps {
  onClose: () => void;
  onSaved: () => void;
  editUser?: User | null;
}

export interface PegawaiModalProps {
  onClose: () => void;
  onSaved: () => void;
  editPegawai?: Pegawai | null;
}

export interface EntitasModalProps {
  onClose: () => void;
  onSaved: () => void;
  editEntitas?: Entitas | null;
  entitases: Entitas[];
}

export interface JabatanModalProps {
  onClose: () => void;
  onSaved: () => void;
  editJabatan?: Jabatan | null;
}
