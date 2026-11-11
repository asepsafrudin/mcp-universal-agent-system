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
import type { Pegawai } from '../../types/pengaturan';
import PegawaiModal from './PegawaiModal';

export default function TabPegawai() {
  const [pegawai, setPegawai] = useState<Pegawai[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editPegawai, setEditPegawai] = useState<Pegawai | null>(null);
  const [actionMsg, setActionMsg] = useState('');

  const fetchPegawai = () => {
    setLoading(true);
    api.get('/master/pegawai')
      .then(r => r.data)
      .then(data => setPegawai(Array.isArray(data) ? data : []))
      .catch(() => setPegawai([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchPegawai(); }, []);

  const handleDelete = async (p: Pegawai) => {
    if (!confirm(`Nonaktifkan pegawai "${p.nama}"?\nTindakan ini tidak akan menghapus riwayat disposisi yang bersangkutan.`)) return;
    const res = await api.delete(`/master/pegawai/${p.id}`)
    const data = res.data;
    setActionMsg(data.message || 'Pegawai dinonaktifkan');
    fetchPegawai();
    setTimeout(() => setActionMsg(''), 3000);
  };

  const filtered = pegawai.filter(p =>
    p.nama.toLowerCase().includes(search.toLowerCase()) ||
    (p.nip || '').includes(search) ||
    (p.nama_jabatan || '').toLowerCase().includes(search.toLowerCase()) ||
    (p.nama_entitas || '').toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-4">
      {isModalOpen && (
        <PegawaiModal
          onClose={() => { setIsModalOpen(false); setEditPegawai(null); }}
          onSaved={fetchPegawai}
          editPegawai={editPegawai}
        />
      )}

      <div className="flex flex-col sm:flex-row gap-3 items-start sm:items-center justify-between">
        <div className="relative">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            className="bg-slate-900/60 border border-slate-700/80 rounded-xl py-2 pl-9 pr-4 text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition-all text-sm w-64"
            placeholder="Cari nama, NIP, jabatan..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
        <button
          onClick={() => { setEditPegawai(null); setIsModalOpen(true); }}
          className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-xl transition-colors"
        >
          <Plus size={16} /> Tambah Pegawai
        </button>
      </div>

      {actionMsg && (
        <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 text-sm flex items-center gap-2">
          <CheckCircle size={15} /> {actionMsg}
        </div>
      )}

      <div className="bg-slate-900/40 border border-slate-800/60 rounded-2xl overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center py-16 text-slate-500 text-sm gap-2">
            <RefreshCw size={16} className="animate-spin" /> Memuat data pegawai...
          </div>
        ) : filtered.length === 0 ? (
          <div className="text-center py-16 text-slate-500 text-sm">
            Tidak ada data pegawai ditemukan
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 text-left bg-slate-900/20">
                  <th className="py-3 px-4 font-semibold">Nama / NIP</th>
                  <th className="py-3 px-4 font-semibold">Pangkat / Peran</th>
                  <th className="py-3 px-4 font-semibold">Jabatan</th>
                  <th className="py-3 px-4 font-semibold">Unit Kerja</th>
                  <th className="py-3 px-4 font-semibold">Status</th>
                  <th className="py-3 px-4 font-semibold text-center">Aksi</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {filtered.map((p) => (
                  <tr key={p.id} className="text-slate-300 hover:bg-slate-800/20 transition-colors">
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-200">{p.nama}</div>
                      <div className="text-xs text-slate-500 mt-0.5">{p.nip}</div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="text-slate-300">{p.pangkat_golongan || '-'}</div>
                      <div className="text-xs text-slate-500 mt-0.5 capitalize">{p.peran_tim ? p.peran_tim.replace('_', ' ') : '-'}</div>
                    </td>
                    <td className="py-3 px-4 text-slate-300">{p.nama_jabatan || '-'}</td>
                    <td className="py-3 px-4 text-slate-300">{p.nama_entitas || '-'}</td>
                    <td className="py-3 px-4">
                      <span className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                        p.aktif === 1
                          ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20'
                          : 'bg-slate-800 text-slate-500 border border-slate-700'
                      }`}>
                        {p.aktif === 1 ? 'Aktif' : 'Nonaktif'}
                      </span>
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center justify-center gap-1">
                        <button
                          onClick={() => { setEditPegawai(p); setIsModalOpen(true); }}
                          title="Ubah"
                          className="p-1.5 rounded-lg text-slate-500 hover:text-white hover:bg-slate-800 transition-colors"
                        >
                          <Edit2 size={14} />
                        </button>
                        {p.aktif === 1 && (
                          <button
                            onClick={() => handleDelete(p)}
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
        )}
      </div>

      <p className="text-xs text-slate-600 text-right">
        {filtered.length} dari {pegawai.length} pegawai ditampilkan
      </p>
    </div>
  );
}