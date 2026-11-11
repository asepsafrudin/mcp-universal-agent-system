import React, { useState, useEffect } from 'react';
import api from '../../lib/api';
import {
  RefreshCw,
  AlertTriangle,
  X,
  Save
} from 'lucide-react';
import type { Pegawai, Jabatan, Entitas, PegawaiModalProps } from '../../types/pengaturan';

export default function PegawaiModal({ onClose, onSaved, editPegawai }: PegawaiModalProps) {
  const isEdit = !!editPegawai;
  const [form, setForm] = useState({
    nip: editPegawai?.nip || '',
    nama: editPegawai?.nama || '',
    pangkat_golongan: editPegawai?.pangkat_golongan || '',
    jabatan_id: editPegawai?.jabatan_id || '',
    entitas_id: editPegawai?.entitas_id || '',
    peran_tim: editPegawai?.peran_tim || '',
    aktif: editPegawai ? editPegawai.aktif : 1,
  });
  const [jabatans, setJabatans] = useState<Jabatan[]>([]);
  const [entitases, setEntitases] = useState<Entitas[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    api.get('/master/jabatan')
      .then(r => r.data)
      .then(data => setJabatans(data))
      .catch(err => console.error(err));

    api.get('/master/entitas')
      .then(r => r.data)
      .then(data => setEntitases(data))
      .catch(err => console.error(err));
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.nip.trim() || !form.nama.trim()) {
      setError('Mohon isi NIP dan Nama!');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const url = isEdit ? `/api/master/pegawai/${editPegawai.id}` : '/api/master/pegawai';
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
    <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4 z-50 overflow-y-auto">
      <div className="bg-slate-900/90 border border-slate-800/80 rounded-2xl w-full max-w-lg p-6 relative shadow-2xl">
        <button onClick={onClose} className="absolute right-4 top-4 p-1.5 text-slate-400 hover:text-white rounded-lg hover:bg-slate-800 transition-colors">
          <X size={18} />
        </button>
        <h2 className="text-xl font-semibold text-slate-100 mb-5">
          {isEdit ? 'Ubah Data Pegawai' : 'Tambah Pegawai Baru'}
        </h2>
        
        {error && (
          <div className="mb-4 p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-300 text-xs flex items-center gap-2">
            <AlertTriangle size={15} /> {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">NIP *</label>
              <input required className={inputCls} value={form.nip} onChange={e => setForm(f => ({...f, nip: e.target.value}))} placeholder="199xxxxxxxxxxxxx" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Nama Lengkap *</label>
              <input required className={inputCls} value={form.nama} onChange={e => setForm(f => ({...f, nama: e.target.value}))} placeholder="Nama Lengkap dengan Gelar" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Pangkat / Golongan</label>
              <input className={inputCls} value={form.pangkat_golongan} onChange={e => setForm(f => ({...f, pangkat_golongan: e.target.value}))} placeholder="Penata Muda (III/a)" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Peran dalam Tim</label>
              <select className={inputCls} value={form.peran_tim} onChange={e => setForm(f => ({...f, peran_tim: e.target.value}))}>
                <option value="">-- Pilih Peran --</option>
                <option value="penanggung_jawab">Penanggung Jawab (Kasubdit)</option>
                <option value="ketua_tim">Ketua Tim</option>
                <option value="anggota">Anggota</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Jabatan Struktur/Fungsional</label>
              <select className={inputCls} value={form.jabatan_id} onChange={e => setForm(f => ({...f, jabatan_id: e.target.value}))}>
                <option value="">-- Pilih Jabatan --</option>
                {jabatans.map(j => (
                  <option key={j.id} value={j.id}>{j.nama} ({j.kode})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Unit Kerja / Entitas</label>
              <select className={inputCls} value={form.entitas_id} onChange={e => setForm(f => ({...f, entitas_id: e.target.value}))}>
                <option value="">-- Pilih Unit Kerja --</option>
                {entitases.map(e => (
                  <option key={e.id} value={e.id}>{e.nama} ({e.kode})</option>
                ))}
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
          </div>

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