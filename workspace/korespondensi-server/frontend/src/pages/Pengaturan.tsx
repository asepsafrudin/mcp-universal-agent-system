import React, { useState } from 'react';
import { Database, Users, Briefcase, Building, BookOpen } from 'lucide-react';
import TabDatabase from './pengaturan/TabDatabase';
import TabMasterIstilah from './pengaturan/TabMasterIstilah';
import TabUsers from './pengaturan/TabUsers';
import TabPegawai from './pengaturan/TabPegawai';
import TabStruktur from './pengaturan/TabStruktur';

type TabId = 'database' | 'users' | 'pegawai' | 'struktur' | 'master_istilah';

export default function Pengaturan() {
  const [activeTab, setActiveTab] = useState<TabId>('database');

  const currentUser = (() => {
    try { return JSON.parse(localStorage.getItem('dashtu_user') || '{}').user || {}; }
    catch { return {}; }
  })();
  const isAdmin = currentUser.role === 'admin';

  const tabs = [
    { id: 'database', label: 'Sinkronisasi Database', icon: Database },
    { id: 'master_istilah', label: 'Master Istilah', icon: BookOpen },
    ...(isAdmin ? [
      { id: 'users', label: 'Manajemen Akun', icon: Users },
      { id: 'pegawai', label: 'Data Pegawai', icon: Briefcase },
      { id: 'struktur', label: 'Struktur & Jabatan', icon: Building },
    ] : []),
  ] as const;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold tracking-tight text-slate-100">Pengaturan Sistem</h1>
        <p className="text-slate-400 mt-1">Kelola konfigurasi dan pemeliharaan aplikasi</p>
      </div>

      {/* Tab Selector */}
      <div className="flex gap-1 p-1 bg-slate-900/50 border border-slate-800/60 rounded-xl w-fit">
        {tabs.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setActiveTab(id as TabId)}
            className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
              activeTab === id
                ? 'bg-indigo-600 text-white shadow'
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
            }`}
          >
            <Icon size={16} />
            {label}
          </button>
        ))}
      </div>

      {/* Tab: Sinkronisasi Database */}
      {activeTab === 'database' && <TabDatabase />}

      {/* Tab: Master Istilah */}
      {activeTab === 'master_istilah' && <TabMasterIstilah />}

      {/* Tab: Manajemen Akun (admin only) */}
      {activeTab === 'users' && isAdmin && <TabUsers />}

      {/* Tab: Manajemen Pegawai (admin only) */}
      {activeTab === 'pegawai' && isAdmin && <TabPegawai />}

      {/* Tab: Manajemen Struktur & Jabatan (admin only) */}
      {activeTab === 'struktur' && isAdmin && <TabStruktur />}

    </div>
  );
}
