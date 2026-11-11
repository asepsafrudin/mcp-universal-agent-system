import React, { useState, useEffect } from 'react';
import api from '../../lib/api';
import {
  RefreshCw,
  AlertTriangle,
  X,
  Save
} from 'lucide-react';
import type { Entitas, EntitasModalProps } from '../../types/pengaturan';

export default function EntitasModal({ onClose, onSaved, editEntitas, entitases }: EntitasModalProps) {
  const isEdit = !!editEntitas;
  const [form, setForm] = useState({
    kode: editEntitas?.kode || '',
    nama: editEntitas?.nama || '',
    nama_lengkap: editEntitas?.nama_lengkap || '',
    tipe: editEntitas?.tipe || 'subdit',
    parent_id: editEntitas?.parent_id || '',
    urutan: editEntitas ? editEntitas.urutan : 0,
    uraian_tugas: editEntitas?.uraian_tugas || '',
    aktif: editEntitas ? editEntitas.aktif : 1,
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
      const url = isEdit ? `/api/master/entitas/${editEntitas.id}` : '/api/master/entitas';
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
          {isEdit ? 'Ubah Data Struktur Organisasi' : 'Tambah Struktur Baru'}
        </h2>
        
        {error && (
          <div className="mb-4 p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-300 text-xs flex items-center gap-2">
            <AlertTriangle size={15} /> {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Kode Struktur *</label>
              <input required className={inputCls} value={form.kode} onChange={e => setForm(f => ({...f, kode: e.target.value}))} placeholder="SD.I / TU" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Nama Singkat *</label>
              <input required className={inputCls} value={form.nama} onChange={e => setForm(f => ({...f, nama: e.target.value}))} placeholder="Pekerjaan Umum / Tata Usaha" />
            </div>
            <div className="sm:col-span-2">
              <label className="text-xs font-medium text-slate-400 mb-1 block">Nama Lengkap</label>
              <input className={inputCls} value={form.nama_lengkap} onChange={e => setForm(f => ({...f, nama_lengkap: e.target.value}))} placeholder="Subdirektorat Pekerjaan Umum" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Tipe Struktur</label>
              <select className={inputCls} value={form.tipe} onChange={e => setForm(f => ({...f, tipe: e.target.value}))}>
                <option value="subdit">Subdirektorat (Subdit)</option>
                <option value="tata_usaha">Tata Usaha (TU)</option>
                <option value="direktorat">Direktorat</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Atasan (Parent)</label>
              <select className={inputCls} value={form.parent_id} onChange={e => setForm(f => ({...f, parent_id: e.target.value}))}>
                <option value="">-- Tanpa Atasan --</option>
                {entitases.filter(ent => ent.id !== editEntitas?.id).map(ent => (
                  <option key={ent.id} value={ent.id}>{ent.nama} ({ent.kode})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Urutan Tampilan</label>
              <input type="number" className={inputCls} value={form.urutan} onChange={e => setForm(f => ({...f, urutan: parseInt(e.target.value) || 0}))} />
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
            <div className="sm:col-span-2">
              <label className="text-xs font-medium text-slate-400 mb-1 block">Uraian Tugas / Deskripsi</label>
              <textarea rows={3} className={`${inputCls} resize-none`} value={form.uraian_tugas} onChange={e => setForm(f => ({...f, uraian_tugas: e.target.value}))} placeholder="Deskripsi tugas pokok tim..." />
            </div>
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