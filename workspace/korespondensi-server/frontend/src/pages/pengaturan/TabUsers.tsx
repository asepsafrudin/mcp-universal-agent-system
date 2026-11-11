import React, { useState, useEffect } from 'react';
import api from '../../lib/api';
import {
  RefreshCw,
  CheckCircle,
  Plus,
  Edit2,
  Trash2,
  Power,
  Phone,
  Mail,
  Search
} from 'lucide-react';
import type { User } from '../../types/pengaturan';
import RoleBadge, { ROLE_LABELS } from '../../components/RoleBadge';
import UserModal from './UserModal';

export default function TabUsers() {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editUser, setEditUser] = useState<User | null>(null);
  const [actionMsg, setActionMsg] = useState('');

  const fetchUsers = () => {
    setLoading(true);
    api.get('/users')
      .then(r => r.data)
      .then(data => setUsers(Array.isArray(data) ? data : []))
      .catch(() => setUsers([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchUsers(); }, []);

  const handleToggleActive = async (u: User) => {
    const label = u.is_active ? 'nonaktifkan' : 'aktifkan';
    if (!confirm(`${label.charAt(0).toUpperCase() + label.slice(1)} akun "${u.nama}"?`)) return;
    const res = await api.patch(`/users/${u.id}/toggle-active`)
    const data = res.data;
    setActionMsg(data.message || 'Status akun diperbarui');
    fetchUsers();
    setTimeout(() => setActionMsg(''), 3000);
  };

  const handleDelete = async (u: User) => {
    if (!confirm(`Hapus permanen akun "${u.nama}"?\nTindakan ini tidak dapat dibatalkan.`)) return;
    const res = await api.delete(`/users/${u.id}`)
    const data = res.data;
    setActionMsg(data.message || 'Akun dihapus');
    fetchUsers();
    setTimeout(() => setActionMsg(''), 3000);
  };

  const filtered = users.filter(u =>
    u.nama.toLowerCase().includes(search.toLowerCase()) ||
    (u.email || '').toLowerCase().includes(search.toLowerCase()) ||
    (u.nip || '').includes(search) ||
    (u.role || '').includes(search)
  );

  return (
    <div className="space-y-4">
      {isModalOpen && (
        <UserModal
          onClose={() => { setIsModalOpen(false); setEditUser(null); }}
          onSaved={fetchUsers}
          editUser={editUser}
        />
      )}

      {/* Toolbar */}
      <div className="flex flex-col sm:flex-row gap-3 items-start sm:items-center justify-between">
        <div className="relative">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            className="bg-slate-900/60 border border-slate-700/80 rounded-xl py-2 pl-9 pr-4 text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 transition-all text-sm w-64"
            placeholder="Cari nama, email, NIP..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>
        <button
          onClick={() => { setEditUser(null); setIsModalOpen(true); }}
          className="flex items-center gap-2 px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium rounded-xl transition-colors"
        >
          <Plus size={16} /> Tambah Pengguna
        </button>
      </div>

      {actionMsg && (
        <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 text-sm flex items-center gap-2">
          <CheckCircle size={15} /> {actionMsg}
        </div>
      )}

      {/* Tabel */}
      <div className="bg-slate-900/40 border border-slate-800/60 rounded-2xl overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center py-16 text-slate-500 text-sm gap-2">
            <RefreshCw size={16} className="animate-spin" /> Memuat data pengguna...
          </div>
        ) : filtered.length === 0 ? (
          <div className="text-center py-16 text-slate-500 text-sm">
            {search ? 'Tidak ada pengguna yang cocok dengan pencarian.' : 'Belum ada pengguna terdaftar.'}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-800/60 text-left">
                  <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase tracking-wider">Nama / Email</th>
                  <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase tracking-wider">NIP</th>
                  <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase tracking-wider">Peran</th>
                  <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase tracking-wider">Kontak</th>
                  <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase tracking-wider">Status</th>
                  <th className="px-4 py-3 text-xs font-medium text-slate-500 uppercase tracking-wider">Aksi</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/40">
                {filtered.map(u => (
                  <tr key={u.id} className={`hover:bg-slate-800/20 transition-colors ${!u.is_active ? 'opacity-50' : ''}`}>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-200">{u.nama}</div>
                      <div className="text-xs text-slate-500">{u.email}</div>
                      {u.jabatan && <div className="text-xs text-slate-600">{u.jabatan}</div>}
                    </td>
                    <td className="px-4 py-3 text-slate-400 font-mono text-xs">{u.nip || '—'}</td>
                    <td className="px-4 py-3"><RoleBadge role={u.role} /></td>
                    <td className="px-4 py-3">
                      <div className="space-y-0.5">
                        {u.no_hp && (
                          <div className="flex items-center gap-1 text-xs text-slate-500">
                            <Phone size={11} /> {u.no_hp}
                          </div>
                        )}
                        {u.email_personal && (
                          <div className="flex items-center gap-1 text-xs text-slate-500">
                            <Mail size={11} /> {u.email_personal}
                          </div>
                        )}
                        {!u.no_hp && !u.email_personal && <span className="text-xs text-slate-700">—</span>}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`text-xs px-2 py-0.5 rounded-full border font-medium ${
                        u.is_active
                          ? 'text-emerald-400 bg-emerald-500/10 border-emerald-500/30'
                          : 'text-slate-500 bg-slate-800/40 border-slate-700/40'
                      }`}>
                        {u.is_active ? 'Aktif' : 'Nonaktif'}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-1">
                        <button
                          onClick={() => { setEditUser(u); setIsModalOpen(true); }}
                          title="Edit"
                          className="p-1.5 rounded-lg text-slate-500 hover:text-indigo-400 hover:bg-indigo-500/10 transition-colors"
                        >
                          <Edit2 size={14} />
                        </button>
                        <button
                          onClick={() => handleToggleActive(u)}
                          title={u.is_active ? 'Nonaktifkan' : 'Aktifkan'}
                          className={`p-1.5 rounded-lg transition-colors ${
                            u.is_active
                              ? 'text-slate-500 hover:text-amber-400 hover:bg-amber-500/10'
                              : 'text-slate-500 hover:text-emerald-400 hover:bg-emerald-500/10'
                          }`}
                        >
                          <Power size={14} />
                        </button>
                        <button
                          onClick={() => handleDelete(u)}
                          title="Hapus"
                          className="p-1.5 rounded-lg text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
                        >
                          <Trash2 size={14} />
                        </button>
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
        {filtered.length} dari {users.length} pengguna ditampilkan
      </p>
    </div>
  );
}