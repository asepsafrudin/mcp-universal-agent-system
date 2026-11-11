import React, { useState, useEffect } from 'react';
import api from '../../lib/api';
import {
  CheckCircle,
  Plus,
  Edit2,
  Trash2,
  Search
} from 'lucide-react';
import type { Istilah } from '../../types/pengaturan';

export default function TabMasterIstilah() {
  const [istilah, setIstilah] = useState<Istilah[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editData, setEditData] = useState<Istilah | null>(null);
  const [actionMsg, setActionMsg] = useState('');
  const [form, setForm] = useState({ kategori: 'UNIT', kode: '', label: '', aktif: true });
  const [saving, setSaving] = useState(false);

  const fetchData = () => {
    setLoading(true);
    api.get('/master/istilah')
      .then(r => r.data)
      .then(data => setIstilah(Array.isArray(data) ? data : []))
      .catch(() => setIstilah([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchData(); }, []);

  const handleDelete = async (id: number, kode: string) => {
    if (!confirm(`Hapus istilah ${kode}?`)) return;
    try {
      await api.delete(`/master/istilah/${id}`);
      setActionMsg('Istilah dihapus');
      fetchData();
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Gagal menghapus');
    }
  };

  const handleToggle = async (item: Istilah) => {
    try {
      await api.put(`/master/istilah/${item.id}`, { aktif: !item.aktif });
      setActionMsg('Status diperbarui');
      fetchData();
      setTimeout(() => setActionMsg(''), 3000);
    } catch {}
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (editData) {
        await api.put(`/master/istilah/${editData.id}`, form);
      } else {
        await api.post('/master/istilah', form);
      }
      setIsModalOpen(false);
      setEditData(null);
      fetchData();
      setActionMsg('Berhasil disimpan');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: any) {
      alert(err?.response?.data?.detail || 'Gagal menyimpan');
    }
    setSaving(false);
  };

  const openModal = (item: Istilah | null = null) => {
    if (item) {
      setEditData(item);
      setForm({ kategori: item.kategori, kode: item.kode, label: item.label, aktif: item.aktif });
    } else {
      setEditData(null);
      setForm({ kategori: 'UNIT', kode: '', label: '', aktif: true });
    }
    setIsModalOpen(true);
  };

  const filtered = istilah.filter(i => 
    i.kode.toLowerCase().includes(search.toLowerCase()) || 
    i.label.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row gap-3 items-start sm:items-center justify-between">
        <div className="relative">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            className="bg-slate-900/60 border border-slate-700/80 rounded-xl py-2 pl-9 pr-4 text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition-all text-sm w-64"
            placeholder="Cari kode atau label..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
        <button
          onClick={() => openModal()}
          className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-xl transition-colors"
        >
          <Plus size={16} /> Tambah Istilah
        </button>
      </div>

      {actionMsg && (
        <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 text-sm flex items-center gap-2">
          <CheckCircle size={15} /> {actionMsg}
        </div>
      )}

      <div className="bg-slate-900/40 border border-slate-800/60 rounded-2xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-800/60 text-left">
                <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase">Kategori</th>
                <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase">Kode</th>
                <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase">Label</th>
                <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase">Status</th>
                <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase">Aksi</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/40">
              {filtered.map(item => (
                <tr key={item.id} className="hover:bg-slate-800/20 transition-colors">
                  <td className="px-4 py-3">
                    <span className={`text-xs px-2 py-0.5 rounded-full border ${item.kategori === 'UNIT' ? 'bg-indigo-500/10 text-indigo-400 border-indigo-500/30' : 'bg-amber-500/10 text-amber-400 border-amber-500/30'}`}>{item.kategori}</span>
                  </td>
                  <td className="px-4 py-3 font-mono font-medium text-slate-200">{item.kode}</td>
                  <td className="px-4 py-3 text-slate-300">{item.label}</td>
                  <td className="px-4 py-3">
                    <button onClick={() => handleToggle(item)} className={`text-xs px-2 py-0.5 rounded-full border font-medium transition-colors ${item.aktif ? 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30' : 'text-slate-500 bg-slate-800/40 border-slate-700/40'}`}>{item.aktif ? 'Aktif' : 'Nonaktif'}</button>
                  </td>
                  <td className="px-4 py-3 flex gap-1">
                    <button onClick={() => openModal(item)} className="p-1.5 rounded-lg text-slate-500 hover:text-indigo-400 hover:bg-indigo-500/10"><Edit2 size={14}/></button>
                    <button onClick={() => handleDelete(item.id, item.kode)} className="p-1.5 rounded-lg text-slate-500 hover:text-rose-400 hover:bg-rose-500/10"><Trash2 size={14}/></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm">
          <div className="bg-slate-900 border border-slate-700/60 rounded-2xl p-6 w-full max-w-md">
            <h2 className="text-lg font-bold text-slate-100 mb-4">{editData ? 'Edit Istilah' : 'Tambah Istilah'}</h2>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="text-xs font-medium text-slate-400 mb-1 block">Kategori</label>
                <select className="w-full bg-slate-900 border border-slate-700/80 rounded-xl py-2 px-3 text-sm text-slate-200" value={form.kategori} onChange={e => setForm(f => ({...f, kategori: e.target.value}))}>
                  <option value="UNIT">Unit / Jabatan</option>
                  <option value="AKSI">Aksi / Status</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-medium text-slate-400 mb-1 block">Kode</label>
                <input required className="w-full bg-slate-900 border border-slate-700/80 rounded-xl py-2 px-3 text-sm text-slate-200 uppercase font-mono" value={form.kode} onChange={e => setForm(f => ({...f, kode: e.target.value.toUpperCase()}))} placeholder="Contoh: SES, TTD" />
              </div>
              <div>
                <label className="text-xs font-medium text-slate-400 mb-1 block">Label</label>
                <input required className="w-full bg-slate-900 border border-slate-700/80 rounded-xl py-2 px-3 text-sm text-slate-200" value={form.label} onChange={e => setForm(f => ({...f, label: e.target.value}))} placeholder="Contoh: Sekretaris Dirjen" />
              </div>
              <div className="flex justify-end gap-3 pt-2">
                <button type="button" onClick={() => setIsModalOpen(false)} className="px-4 py-2 text-sm rounded-xl border border-slate-700 text-slate-300">Batal</button>
                <button type="submit" disabled={saving} className="px-5 py-2 text-sm rounded-xl bg-indigo-600 text-white font-medium">{saving ? 'Menyimpan...' : 'Simpan'}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}