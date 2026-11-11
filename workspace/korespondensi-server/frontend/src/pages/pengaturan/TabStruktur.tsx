import React, { useState, useEffect } from 'react';
import api from '../../lib/api';
import {
  RefreshCw,
  CheckCircle,
  Plus,
  Edit2,
  Trash2,
  Search
} from 'lucide-react';
import type { Entitas, Jabatan } from '../../types/pengaturan';
import EntitasModal from './EntitasModal';
import JabatanModal from './JabatanModal';

export default function TabStruktur() {
  const [subTab, setSubTab] = useState<'entitas' | 'jabatan'>('entitas');
  const [entitases, setEntitases] = useState<Entitas[]>([]);
  const [jabatans, setJabatans] = useState<Jabatan[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [isEntitasModalOpen, setIsEntitasModalOpen] = useState(false);
  const [isJabatanModalOpen, setIsJabatanModalOpen] = useState(false);
  const [editEntitas, setEditEntitas] = useState<Entitas | null>(null);
  const [editJabatan, setEditJabatan] = useState<Jabatan | null>(null);
  const [actionMsg, setActionMsg] = useState('');

  const fetchEntitases = () => {
    setLoading(true);
    api.get('/master/entitas')
      .then(r => r.data)
      .then(data => setEntitases(Array.isArray(data) ? data : []))
      .catch(() => setEntitases([]))
      .finally(() => setLoading(false));
  };

  const fetchJabatans = () => {
    setLoading(true);
    api.get('/master/jabatan')
      .then(r => r.data)
      .then(data => setJabatans(Array.isArray(data) ? data : []))
      .catch(() => setJabatans([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (subTab === 'entitas') fetchEntitases();
    else fetchJabatans();
  }, [subTab]);

  const handleDeleteEntitas = async (e: Entitas) => {
    if (!confirm(`Nonaktifkan struktur "${e.nama}"?`)) return;
    const res = await api.delete(`/master/entitas/${e.id}`)
    const data = res.data;
    setActionMsg(data.message || 'Struktur dinonaktifkan');
    fetchEntitases();
    setTimeout(() => setActionMsg(''), 3000);
  };

  const handleDeleteJabatan = async (j: Jabatan) => {
    if (!confirm(`Nonaktifkan jabatan "${j.nama}"?`)) return;
    const res = await api.delete(`/master/jabatan/${j.id}`)
    const data = res.data;
    setActionMsg(data.message || 'Jabatan dinonaktifkan');
    fetchJabatans();
    setTimeout(() => setActionMsg(''), 3000);
  };

  const filteredEntitas = entitases.filter(e =>
    e.nama.toLowerCase().includes(search.toLowerCase()) ||
    (e.kode || '').toLowerCase().includes(search.toLowerCase()) ||
    (e.nama_lengkap || '').toLowerCase().includes(search.toLowerCase())
  );

  const filteredJabatan = jabatans.filter(j =>
    j.nama.toLowerCase().includes(search.toLowerCase()) ||
    (j.kode || '').toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-4">
      {isEntitasModalOpen && (
        <EntitasModal
          onClose={() => { setIsEntitasModalOpen(false); setEditEntitas(null); }}
          onSaved={fetchEntitases}
          editEntitas={editEntitas}
          entitases={entitases}
        />
      )}

      {isJabatanModalOpen && (
        <JabatanModal
          onClose={() => { setIsJabatanModalOpen(false); setEditJabatan(null); }}
          onSaved={fetchJabatans}
          editJabatan={editJabatan}
        />
      )}

      {/* Subtab Selector */}
      <div className="flex gap-4 border-b border-slate-800 pb-2">
        <button
          onClick={() => { setSubTab('entitas'); setSearch(''); }}
          className={`pb-2 text-sm font-semibold border-b-2 transition-all ${
            subTab === 'entitas' ? 'border-indigo-500 text-indigo-400' : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Struktur Organisasi (Entitas)
        </button>
        <button
          onClick={() => { setSubTab('jabatan'); setSearch(''); }}
          className={`pb-2 text-sm font-semibold border-b-2 transition-all ${
            subTab === 'jabatan' ? 'border-indigo-500 text-indigo-400' : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Daftar Jabatan
        </button>
      </div>

      <div className="flex flex-col sm:flex-row gap-3 items-start sm:items-center justify-between">
        <div className="relative">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            className="bg-slate-900/60 border border-slate-700/80 rounded-xl py-2 pl-9 pr-4 text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition-all text-sm w-64"
            placeholder="Cari kode, nama..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
        {subTab === 'entitas' ? (
          <button
            onClick={() => { setEditEntitas(null); setIsEntitasModalOpen(true); }}
            className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-xl transition-colors"
          >
            <Plus size={16} /> Tambah Struktur
          </button>
        ) : (
          <button
            onClick={() => { setEditJabatan(null); setIsJabatanModalOpen(true); }}
            className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-xl transition-colors"
          >
            <Plus size={16} /> Tambah Jabatan
          </button>
        )}
      </div>

      {actionMsg && (
        <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 text-sm flex items-center gap-2">
          <CheckCircle size={15} /> {actionMsg}
        </div>
      )}

      <div className="bg-slate-900/40 border border-slate-800/60 rounded-2xl overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center py-16 text-slate-500 text-sm gap-2">
            <RefreshCw size={16} className="animate-spin" /> Memuat data...
          </div>
        ) : subTab === 'entitas' ? (
          filteredEntitas.length === 0 ? (
            <div className="text-center py-16 text-slate-500 text-sm">
              Tidak ada data struktur organisasi ditemukan
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 text-left bg-slate-900/20">
                    <th className="py-3 px-4 font-semibold">Kode</th>
                    <th className="py-3 px-4 font-semibold">Nama Singkat / Lengkap</th>
                    <th className="py-3 px-4 font-semibold">Tipe</th>
                    <th className="py-3 px-4 font-semibold">Parent / Atasan</th>
                    <th className="py-3 px-4 font-semibold">Status</th>
                    <th className="py-3 px-4 font-semibold text-center">Aksi</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {filteredEntitas.map((e) => (
                    <tr key={e.id} className="text-slate-300 hover:bg-slate-800/20 transition-colors">
                      <td className="py-3 px-4 font-mono font-semibold text-slate-200">{e.kode}</td>
                      <td className="py-3 px-4">
                        <div className="font-medium text-slate-200">{e.nama}</div>
                        <div className="text-xs text-slate-500 mt-0.5">{e.nama_lengkap || '-'}</div>
                      </td>
                      <td className="py-3 px-4 capitalize">{e.tipe}</td>
                      <td className="py-3 px-4 text-slate-400">{e.nama_parent || '-'}</td>
                      <td className="py-3 px-4">
                        <span className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                          e.aktif === 1
                            ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                            : 'bg-slate-800 text-slate-500 border border-slate-700'
                        }`}>
                          {e.aktif === 1 ? 'Aktif' : 'Nonaktif'}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center justify-center gap-1">
                          <button
                            onClick={() => { setEditEntitas(e); setIsEntitasModalOpen(true); }}
                            title="Ubah"
                            className="p-1.5 rounded-lg text-slate-500 hover:text-white hover:bg-slate-800 transition-colors"
                          >
                            <Edit2 size={14} />
                          </button>
                          {e.aktif === 1 && (
                            <button
                              onClick={() => handleDeleteEntitas(e)}
                              title="Nonaktifkan"
                              className="p-1.5 rounded-lg text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                            >
                              <Trash2 size={14} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        ) : (
          filteredJabatan.length === 0 ? (
            <div className="text-center py-16 text-slate-500 text-sm">
              Tidak ada data jabatan ditemukan
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 text-left bg-slate-900/20">
                    <th className="py-3 px-4 font-semibold">Kode</th>
                    <th className="py-3 px-4 font-semibold">Nama Jabatan</th>
                    <th className="py-3 px-4 font-semibold">Level Hierarki</th>
                    <th className="py-3 px-4 font-semibold">Status</th>
                    <th className="py-3 px-4 font-semibold text-center">Aksi</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {filteredJabatan.map((j) => (
                    <tr key={j.id} className="text-slate-300 hover:bg-slate-800/20 transition-colors">
                      <td className="py-3 px-4 font-mono font-semibold text-slate-200">{j.kode}</td>
                      <td className="py-3 px-4 text-slate-200 font-medium">{j.nama}</td>
                      <td className="py-3 px-4">Level {j.level}</td>
                      <td className="py-3 px-4">
                        <span className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                          j.aktif === 1
                            ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                            : 'bg-slate-800 text-slate-500 border border-slate-700'
                        }`}>
                          {j.aktif === 1 ? 'Aktif' : 'Nonaktif'}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center justify-center gap-1">
                          <button
                            onClick={() => { setEditJabatan(j); setIsJabatanModalOpen(true); }}
                            title="Ubah"
                            className="p-1.5 rounded-lg text-slate-500 hover:text-white hover:bg-slate-800 transition-colors"
                          >
                            <Edit2 size={14} />
                          </button>
                          {j.aktif === 1 && (
                            <button
                              onClick={() => handleDeleteJabatan(j)}
                              title="Nonaktifkan"
                              className="p-1.5 rounded-lg text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                            >
                              <Trash2 size={14} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        )}
      </div>

      <p className="text-xs text-slate-600 text-right">
        {subTab === 'entitas' 
          ? `${filteredEntitas.length} dari ${entitases.length} entitas ditampilkan`
          : `${filteredJabatan.length} dari ${jabatans.length} jabatan ditampilkan`}
      </p>
    </div>
  );
}