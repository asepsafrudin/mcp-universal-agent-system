export const ROLE_LABELS: Record<string, { label: string; color: string; desc: string }> = {
  admin:        { label: 'Admin',            color: 'text-rose-400 bg-rose-500/10 border-rose-500/30',      desc: 'Akses administratif penuh terhadap seluruh fitur sistem, konfigurasi data, dan manajemen akun.' },
  op_pimpinan:  { label: 'Asisten Pimpinan', color: 'text-amber-400 bg-amber-500/10 border-amber-500/30',  desc: 'Akses khusus Asisten/ADC Pimpinan untuk mengelola agenda, disposisi, dan surat atas nama Direktur.' },
  op_surat:     { label: 'Operator Surat',   color: 'text-indigo-400 bg-indigo-500/10 border-indigo-500/30', desc: 'Registrasi dan penyaluran surat masuk/keluar secara lintas subdirektorat tanpa batasan wilayah.' },
  op_subdit:    { label: 'Operator Subdit',  color: 'text-teal-400 bg-teal-500/10 border-teal-500/30',     desc: 'Operator staf subdirektorat terbatas pada wilayah subdit yang ditentukan (SD.I–SD.VI / TU).' },
  op1:          { label: 'Operator 1',       color: 'text-sky-400 bg-sky-500/10 border-sky-500/30',         desc: 'Operator khusus Subdirektorat Pekerjaan Umum (SD.I) — Mengelola surat, kegiatan, dan pelaporan PU.' },
  op2:          { label: 'Operator 2',       color: 'text-sky-400 bg-sky-500/10 border-sky-500/30',         desc: 'Operator khusus Subdirektorat Perumahan dan Kawasan Permukiman (SD.II) — Mengelola surat, kegiatan, dan pelaporan Perkim.' },
  op3:          { label: 'Operator 3',       color: 'text-sky-400 bg-sky-500/10 border-sky-500/30',         desc: 'Operator khusus Subdirektorat Kelautan dan Perikanan (SD.III) — Mengelola surat, kegiatan, dan pelaporan KP.' },
  viewer:       { label: 'Viewer',           color: 'text-slate-400 bg-slate-500/10 border-slate-500/30',   desc: 'Hak akses baca-saja (read-only) untuk memantau data dashboard, agenda, dan arsip tanpa izin memodifikasi data.' },
};

export default function RoleBadge({ role }: { role: string }) {
  const meta = ROLE_LABELS[role] || { label: role, color: 'text-slate-400 bg-slate-800 border-slate-700', desc: '' };
  return (
    <span className={`text-xs px-2 py-0.5 rounded-full border font-medium ${meta.color}`}>
      {meta.label}
    </span>
  );
}
