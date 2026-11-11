import React, { useState, useEffect } from 'react';
import api from '../../lib/api';
import {
  RefreshCw,
  AlertTriangle,
  X,
  Eye,
  EyeOff,
  Phone,
  Shield,
  Search,
  Save
} from 'lucide-react';
import type { User, Pegawai, UserModalProps } from '../../types/pengaturan';
import { ROLE_LABELS } from '../../components/RoleBadge';

export default function UserModal({ onClose, onSaved, editUser }: UserModalProps) {
  const isEdit = !!editUser;
  const [form, setForm] = useState({
    nama: editUser?.nama || '',
    email: editUser?.email || '',
    password: '',
    role: editUser?.role || 'viewer',
    nip: editUser?.nip || '',
    jabatan: editUser?.jabatan || '',
    unit_kerja: editUser?.unit_kerja || '',
    email_personal: editUser?.email_personal || '',
    no_hp: editUser?.no_hp || '',
    subdit_scope: (editUser as any)?.subdit_scope || '',
  });
  const [showPwd, setShowPwd] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [pegawaiList, setPegawaiList] = useState<Pegawai[]>([]);
  const [pegawaiSearch, setPegawaiSearch] = useState('');
  const [showPegawaiDrop, setShowPegawaiDrop] = useState(false);

  useEffect(() => {
    // Ambil daftar pegawai untuk lookup
    api.get('/pegawai')
      .then(r => r.data)
      .then(data => setPegawaiList(Array.isArray(data) ? data : []))
      .catch(() => {});
  }, []);

  const filteredPegawai = pegawaiList.filter(p =>
    p.nama.toLowerCase().includes(pegawaiSearch.toLowerCase()) ||
    (p.nip || '').includes(pegawaiSearch)
  ).slice(0, 8);

  const selectPegawai = (p: Pegawai) => {
    setForm(f => ({
      ...f,
      nama: p.nama,
      nip: p.nip || '',
      jabatan: p.jabatan_nama || '',
      unit_kerja: p.unit_kerja || p.kode_entitas || '',
    }));
    setPegawaiSearch(p.nama);
    setShowPegawaiDrop(false);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      const url = isEdit ? `/api/users/${editUser!.id}` : '/api/users';
      const method = isEdit ? 'PUT' : 'POST';
      const body: any = { ...form };
      if (isEdit && !body.password) delete body.password;
      const res = await api.request({ url: url.replace('/api',''), method: method, data: body });
      onSaved();
      onClose();
    } catch (err: any) {
      setError((err as any)?.response?.data?.detail || (err as any).message);
    } finally {
      setSaving(false);
    }
  };

  const inputCls = "w-full bg-slate-900/60 border border-slate-700/80 rounded-xl py-2.5 px-4 text-slate-200 placeholder-slate-500 focus:outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500/50 transition-all text-sm";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80 backdrop-blur-sm">
      <div className="bg-slate-900 border border-slate-700/60 rounded-2xl shadow-2xl w-full max-w-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between p-5 border-b border-slate-800/60">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-indigo-500/20 flex items-center justify-center border border-indigo-500/30">
              <Shield size={18} className="text-indigo-400" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-100">
                {isEdit ? 'Edit Akun Pengguna' : 'Tambah Pengguna Baru'}
              </h2>
              <p className="text-xs text-slate-500">
                {isEdit ? `Mengubah akun: ${editUser?.nama}` : 'Pre-registrasi akun oleh Administrator'}
              </p>
            </div>
          </div>
          <button onClick={onClose} className="text-slate-500 hover:text-slate-200 transition-colors">
            <X size={20} />
          </button>
        </div>

        {/* Body */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4 max-h-[75vh] overflow-y-auto">
          {error && (
            <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-300 text-sm flex items-center gap-2">
              <AlertTriangle size={16} /> {error}
            </div>
          )}

          {/* Lookup Pegawai (hanya saat tambah baru) */}
          {!isEdit && (
            <div className="relative">
              <label className="text-xs font-medium text-slate-400 mb-1 block">Cari Pegawai (Opsional)</label>
              <div className="relative">
                <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                <input
                  className={`${inputCls} pl-9`}
                  placeholder="Ketik nama atau NIP pegawai untuk isi otomatis..."
                  value={pegawaiSearch}
                  onChange={e => { setPegawaiSearch(e.target.value); setShowPegawaiDrop(true); }}
                  onFocus={() => setShowPegawaiDrop(true)}
                  onBlur={() => setTimeout(() => setShowPegawaiDrop(false), 200)}
                />
              </div>
              {showPegawaiDrop && filteredPegawai.length > 0 && (
                <div className="absolute top-full left-0 right-0 mt-1 bg-slate-800 border border-slate-700/60 rounded-xl shadow-xl z-10 overflow-hidden">
                  {filteredPegawai.map(p => (
                    <button type="button" key={p.id} onClick={() => selectPegawai(p)}
                      className="w-full text-left px-4 py-2.5 hover:bg-slate-700/60 transition-colors text-sm">
                      <div className="font-medium text-slate-200">{p.nama}</div>
                      <div className="text-xs text-slate-500">{p.nip} · {p.jabatan_nama || p.unit_kerja}</div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Grid 2 kolom */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Nama Lengkap *</label>
              <input required className={inputCls} value={form.nama} onChange={e => setForm(f => ({...f, nama: e.target.value}))} placeholder="Nama lengkap" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">NIP</label>
              <input className={inputCls} value={form.nip} onChange={e => setForm(f => ({...f, nip: e.target.value}))} placeholder="19xxxxxxxxxx" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Email Dinas *</label>
              <input required type="email" className={inputCls} value={form.email} onChange={e => setForm(f => ({...f, email: e.target.value}))} placeholder="nama@kemendagri.go.id" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Email Pribadi</label>
              <input type="email" className={inputCls} value={form.email_personal} onChange={e => setForm(f => ({...f, email_personal: e.target.value}))} placeholder="nama@gmail.com" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Nomor HP / WhatsApp</label>
              <div className="relative">
                <Phone size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                <input className={`${inputCls} pl-9`} value={form.no_hp} onChange={e => setForm(f => ({...f, no_hp: e.target.value}))} placeholder="628xxxxxxxxx" />
              </div>
            </div>
            {/* Subdit Scope — wajib jika role op_subdit */}
            {form.role === 'op_subdit' && (() => {
              const isMonitor = form.subdit_scope.endsWith("_MONITOR");
              const baseScope = form.subdit_scope.replace("_MONITOR", "");
              
              return (
                <div className="sm:col-span-2 space-y-3 bg-slate-800/20 p-4 rounded-xl border border-slate-800/60">
                  <div>
                    <label className="text-xs font-medium text-teal-400 mb-1 block">Scope Subdirektorat <span className="text-rose-400">*</span></label>
                    <select
                      required
                      className={`${inputCls} bg-slate-900/60`}
                      value={baseScope}
                      onChange={e => {
                        const val = e.target.value;
                        setForm(f => ({...f, subdit_scope: val ? (val + (isMonitor ? "_MONITOR" : "")) : ""}));
                      }}
                    >
                      <option value="">-- Pilih Subdirektorat --</option>
                      {['SD.I','SD.II','SD.III','SD.IV','SD.V','SD.VI','TU'].map(s => (
                        <option key={s} value={s}>{s}</option>
                      ))}
                    </select>
                  </div>
                  
                  {baseScope && (
                    <div className="flex items-center gap-2.5 pt-1">
                      <input
                        type="checkbox"
                        id="monitor_all"
                        checked={isMonitor}
                        onChange={e => {
                          const checked = e.target.checked;
                          setForm(f => ({...f, subdit_scope: baseScope + (checked ? "_MONITOR" : "")}));
                        }}
                        className="rounded border-slate-700 bg-slate-900 text-indigo-600 focus:ring-indigo-500 focus:ring-offset-slate-900 h-4 w-4"
                      />
                      <label htmlFor="monitor_all" className="text-xs text-slate-300 font-medium cursor-pointer select-none">
                        Aktifkan Hak Akses Monitoring (Super-Viewer seluruh Subdirektorat)
                      </label>
                    </div>
                  )}
                  <p className="text-xs text-slate-500 leading-relaxed">
                    {isMonitor 
                      ? "User dapat memantau seluruh data subdirektorat (read-only), namun hanya dapat menambah/mengubah data milik subdirektoratnya sendiri."
                      : "User hanya dapat melihat dan mengelola data di subdirektorat yang dipilih."}
                  </p>
                </div>
              );
            })()}
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Password {isEdit ? '(kosongkan jika tidak diubah)' : '*'}</label>
              <div className="relative">
                <input
                  type={showPwd ? 'text' : 'password'}
                  required={!isEdit}
                  className={`${inputCls} pr-10`}
                  value={form.password}
                  onChange={e => setForm(f => ({...f, password: e.target.value}))}
                  placeholder={isEdit ? '••••••••' : 'Min. 8 karakter'}
                />
                <button type="button" onClick={() => setShowPwd(s => !s)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300 transition-colors">
                  {showPwd ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Jabatan</label>
              <input className={inputCls} value={form.jabatan} onChange={e => setForm(f => ({...f, jabatan: e.target.value}))} placeholder="Jabatan fungsional" />
            </div>
            <div>
              <label className="text-xs font-medium text-slate-400 mb-1 block">Unit Kerja</label>
              <input className={inputCls} value={form.unit_kerja} onChange={e => setForm(f => ({...f, unit_kerja: e.target.value}))} placeholder="Subdirektorat / Bagian" />
            </div>
          </div>

          {/* Role Selector */}
          <div>
            <label className="text-xs font-medium text-slate-400 mb-2 block">Peran Sistem (Role) *</label>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {Object.entries(ROLE_LABELS)
                .filter(([roleKey]) => !['op1', 'op2', 'op3'].includes(roleKey))
                .map(([roleKey, meta]) => (
                  <button
                    type="button"
                    key={roleKey}
                    onClick={() => setForm(f => ({...f, role: roleKey}))}
                    className={`text-left p-3 rounded-xl border transition-all ${
                      form.role === roleKey
                        ? 'border-indigo-500/60 bg-indigo-500/10'
                        : 'border-slate-700/60 bg-slate-800/40 hover:border-slate-600'
                    }`}
                  >
                    <div className="flex items-center gap-2 mb-0.5">
                      <div className={`w-2 h-2 rounded-full ${form.role === roleKey ? 'bg-indigo-400' : 'bg-slate-600'}`} />
                      <span className="text-sm font-medium text-slate-200">{meta.label}</span>
                    </div>
                    <p className="text-xs text-slate-500 pl-4">{meta.desc}</p>
                  </button>
                ))}
            </div>
          </div>

          {/* Actions */}
          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose}
              className="px-4 py-2 text-sm rounded-xl border border-slate-700 text-slate-300 hover:border-slate-500 hover:text-white transition-colors">
              Batal
            </button>
            <button type="submit" disabled={saving}
              className="px-5 py-2 text-sm rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white font-medium flex items-center gap-2 transition-colors">
              {saving ? <RefreshCw size={15} className="animate-spin" /> : <Save size={15} />}
              {saving ? 'Menyimpan...' : (isEdit ? 'Simpan Perubahan' : 'Buat Akun')}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}