import React, { useState, useEffect } from 'react';
import api from '../../lib/api';
import {
  RefreshCw,
  AlertTriangle,
  X,
  Save
} from 'lucide-react';
import type { Jabatan, JabatanModalProps } from '../../types/pengaturan';

export default function JabatanModal({ onClose, onSaved, editJabatan }: JabatanModalProps) {
  const isEdit = !!editJabatan;
  const [form, setForm] = useState({
    kode: editJabatan?.kode || '',
    nama: editJabatan?.nama || '',
    level: editJabatan ? editJabatan.level : 3,
    aktif: editJabatan ? editJabatan.aktif : 1,
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.kode.trim() || !form.nama.trim()) {
      setError('Mohon isi Kode dan Nama!');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const url = isEdit ? `/api/master/jabatan/${editJabatan.id}` : '/api/master/jabatan';
      const method = isEdit ? 'PUT' : 'POST';
      const res = await api.request({ url: url.replace('/api',''), method: method, data: form })
      onSaved();
      onClose();
    } catch (err: any) {
      setError((err as any)?.response?.data?.detail || (err as any).message);
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full bg-slate-900 border border-slate-700/80 rounded-xl py-2 px-3 text-sm text-slate-200 focus:outline-none focus:border-indigo-500 transition-all placeholder:text-slate-600 disabled:opacity-50";

  return (
    <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4 z-50">
      <div className="bg-slate-900/90 border border-slate-800/80 rounded-2xl w-full max-w-md p-6 relative shadow-2xl">
        <button onClick={onClose} className="absolute right-4 top-4 p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-slate-800 transition-colors">
          <X size={18} />
        </button>
        <h2 className="text-xl font-semibold text-slate-100 mb-5">
          {isEdit ? 'Ubah Data Jabatan' : 'Tambah Jabatan Baru'}
        </h2>
        
        {error && (
          <div className="mb-4 p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-300 text-xs flex items-center gap-2">
            <AlertTriangle size={15} /> {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-xs font-medium text-slate-400 mb-1 block">Kode Jabatan *</label>
            <input required className={inputCls} value={form.kode} onChange={e => setForm(f => ({...f, kode: e.target.value}))} placeholder="KASUBDIT / KETUA_TIM" />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-400 mb-1 block">Nama Jabatan *</label>
            <input required className={inputCls} value={form.nama} onChange={e => setForm(f => ({...f, nama: e.target.value}))} placeholder="Kepala Subdirektorat Pekerjaan Umum" />
          </div>
          <div>
            <label className="text-xs font-medium text-slate-400 mb-1 block">Level Hierarki</label>
            <select className={inputCls} value={form.level} onChange={e => setForm(f => ({...f, level: parseInt(e.target.value)}))}>
              <option value={1}>1 - Direktur / Pimpinan Tinggi</option>
              <option value={2}>2 - Kepala Subdit / Kasubag</option>
              <option value={3}>3 - Ketua Tim Kerja</option>
              <option value={4}>4 - Anggota / Pelaksana</option>
            </select>
          </div>
          {isEdit && (
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Status</label>
              <select className={inputCls} value={form.aktif} onChange={e => setForm(f => ({...f, aktif: parseInt(e.target.value)}))}>
                <option value={1}>Aktif</option>
                <option value={0}>Nonaktif</option>
              </select>
            </div>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose}
              className="px-4 py-2 text-sm rounded-xl border border-slate-700 text-slate-300 hover:border-slate-500 hover:text-white transition-colors">
              Batal
            </button>
            <button type="submit" disabled={saving}
              className="px-5 py-2 text-sm rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-medium flex items-center gap-2 transition-colors">
              {saving ? <RefreshCw size={15} className="animate-spin" /> : <Save size={15} />}
              {saving ? 'Menyimpan...' : 'Simpan'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}