import React, { useState } from 'react';
import { Activity, Database, ShieldCheck, Layers, FileText, CheckCircle2 } from 'lucide-react';

export default function App() {
  const [activeTab, setActiveTab] = useState<'ringkasan' | 'data' | 'log'>('ringkasan');

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Header */}
      <header className="border-b border-slate-800/80 bg-slate-900/60 backdrop-blur-md sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">
              <Layers className="w-5 h-5" />
            </div>
            <div>
              <h1 className="font-bold text-slate-100 text-base leading-tight">{{PROJECT_TITLE}}</h1>
              <p className="text-xs text-slate-400">Ditjen Bina Pembangunan Daerah Kemendagri</p>
            </div>
          </div>
          <div className="flex items-center gap-3 text-xs">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
              Sistem Aktif
            </span>
            <span className="text-slate-500 font-mono text-xs">Port: {{PORT}}</span>
          </div>
        </div>
      </header>

      {/* Main Container */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        {/* Metric Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur-sm">
            <div className="flex items-center justify-between text-slate-400 mb-2">
              <span className="text-xs font-medium uppercase tracking-wider">Integritas Data</span>
              <Database className="w-4 h-4 text-emerald-400" />
            </div>
            <div className="text-2xl font-bold text-slate-100 font-mono">100%</div>
            <p className="text-xs text-slate-500 mt-1">Terhubung ke Shared Storage</p>
          </div>

          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur-sm">
            <div className="flex items-center justify-between text-slate-400 mb-2">
              <span className="text-xs font-medium uppercase tracking-wider">Protokol Keamanan</span>
              <ShieldCheck className="w-4 h-4 text-sky-400" />
            </div>
            <div className="text-2xl font-bold text-slate-100 font-mono">Terverifikasi</div>
            <p className="text-xs text-slate-500 mt-1">Hak akses strictly zero-leakage</p>
          </div>

          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur-sm">
            <div className="flex items-center justify-between text-slate-400 mb-2">
              <span className="text-xs font-medium uppercase tracking-wider">Status Layanan</span>
              <Activity className="w-4 h-4 text-indigo-400" />
            </div>
            <div className="text-2xl font-bold text-slate-100 font-mono">Normal</div>
            <p className="text-xs text-slate-500 mt-1">Latensi respon stabil</p>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="flex items-center gap-2 border-b border-slate-800 pb-2">
          <button
            onClick={() => setActiveTab('ringkasan')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
              activeTab === 'ringkasan'
                ? 'bg-slate-800 text-slate-100 border border-slate-700'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Ringkasan Eksekutif
          </button>
          <button
            onClick={() => setActiveTab('data')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
              activeTab === 'data'
                ? 'bg-slate-800 text-slate-100 border border-slate-700'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Dataset & Catatan
          </button>
          <button
            onClick={() => setActiveTab('log')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
              activeTab === 'log'
                ? 'bg-slate-800 text-slate-100 border border-slate-700'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Log Audit
          </button>
        </div>

        {/* Tab Content */}
        <div className="p-6 rounded-xl border border-slate-800 bg-slate-900/30">
          {activeTab === 'ringkasan' && (
            <div className="space-y-4">
              <h2 className="text-sm font-semibold text-slate-200 uppercase tracking-wide">
                Informasi Modul
              </h2>
              <p className="text-sm text-slate-300 leading-relaxed">
                Modul ini diproduksi secara terstandarisasi oleh <strong>The Factory Architecture</strong> di lingkungan MCP Unified Hub. Modul ini terisolasi pada direktori lokal dan terhubung secara transparan ke layanan penyimpanan data bersama (shared storage).
              </p>
              <div className="p-4 rounded-lg bg-slate-950/60 border border-slate-800/80 font-mono text-xs text-slate-400 space-y-1">
                <div>Proyek       : {{PROJECT_NAME}}</div>
                <div>Arketipe     : dashboard-react-ts (Vite 6 + React 19)</div>
                <div>Port Alokasi : {{PORT}}</div>
                <div>Data Source  : ./storage -&gt; ../storage</div>
              </div>
            </div>
          )}

          {activeTab === 'data' && (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
                <FileText className="w-4 h-4 text-emerald-400" />
                <span>Dokumen &amp; Dataset Aktif</span>
              </div>
              <p className="text-xs text-slate-400">
                Data ditarik secara otomatis dari master storage tanpa duplikasi penyimpanan.
              </p>
              <div className="border border-slate-800 rounded-lg overflow-hidden">
                <table className="min-w-full divide-y divide-slate-800 text-xs">
                  <thead className="bg-slate-900/60 text-slate-400 font-medium">
                    <tr>
                      <th className="px-4 py-2.5 text-left">Nama Sumber</th>
                      <th className="px-4 py-2.5 text-left">Format</th>
                      <th className="px-4 py-2.5 text-left">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 text-slate-300">
                    <tr>
                      <td className="px-4 py-2.5 font-medium">Master Records Storage</td>
                      <td className="px-4 py-2.5 font-mono text-slate-400">Symlink Directory</td>
                      <td className="px-4 py-2.5 text-emerald-400">Sinkron</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {activeTab === 'log' && (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-200">
                <CheckCircle2 className="w-4 h-4 text-sky-400" />
                <span>Audit Trail &amp; Keamanan</span>
              </div>
              <div className="space-y-2 text-xs font-mono text-slate-400">
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800/80 flex items-center justify-between">
                  <span>[INIT] Scaffolding diselesaikan oleh The Factory</span>
                  <span className="text-slate-500">Tier 1 Gate</span>
                </div>
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800/80 flex items-center justify-between">
                  <span>[AUDIT] Visual layout lolos gate frontend_detect (Impeccable rules)</span>
                  <span className="text-emerald-500">Pass</span>
                </div>
              </div>
            </div>
          )}
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-800/80 py-4 text-center text-xs text-slate-500">
        &copy; 2026 Ditjen Bina Pembangunan Daerah &bull; The Factory Scaffolder Engine
      </footer>
    </div>
  );
}
