import React, { useState, useEffect } from 'react';
import { Outlet, useLocation, useOutletContext } from 'react-router-dom';
import axios from 'axios';
import { Scale, RefreshCw, Sparkles, ChevronUp, ChevronDown } from 'lucide-react';
import { cn } from '../../lib/utils';
import { SummaryData } from './types';

export default function EvaluasiLayout() {
  const [summary, setSummary] = useState<SummaryData | null>(null);
  const [loading, setLoading] = useState(false);
  const location = useLocation();
  const isNaskahAsli = location.pathname.includes('/naskah-asli');
  const [showBanner, setShowBanner] = useState(!isNaskahAsli);

  const dashboardContext = useOutletContext<{
    isSidebarCollapsed?: boolean;
    toggleSidebar?: () => void;
    setIsSidebarCollapsed?: React.Dispatch<React.SetStateAction<boolean>>;
  }>() || {};

  const fetchSummary = async () => {
    try {
      setLoading(true);
      const res = await axios.get('/api/uu23/summary');
      if (res.data && res.data.data) {
        setSummary(res.data.data);
      }
    } catch (err) {
      console.error("Gagal memuat summary evaluasi:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  return (
    <div className="space-y-4">
      {/* EXECUTIVE HEADER BANNER TOGGLE FOR MORE SPACE */}
      {showBanner ? (
        <div className="bg-gradient-to-r from-slate-900 via-indigo-950 to-blue-900 text-white p-5 sm:p-6 rounded-3xl border border-indigo-500/20 shadow-xl relative overflow-hidden transition-all animate-fadeIn">
          <div className="absolute right-0 top-0 w-96 h-96 bg-blue-500/10 rounded-full blur-3xl pointer-events-none" />
          
          <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-5 relative z-10">
            <div className="space-y-1.5 max-w-3xl">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="px-2.5 py-0.5 bg-blue-500/20 text-blue-300 border border-blue-400/30 text-[10px] font-bold rounded-md uppercase tracking-wider flex items-center gap-1">
                  <Sparkles size={11} /> Sistem Evaluasi UU No. 23 Tahun 2014
                </span>
                <span className="px-2 py-0.5 bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-[10px] font-semibold rounded-md">
                  Ditjen Bina Pembangunan Daerah
                </span>
              </div>
              <h1 className="text-xl sm:text-2xl font-black tracking-tight text-white flex items-center gap-2.5">
                <Scale className="text-blue-400 shrink-0" size={24} />
                Portal Konsultasi & Intelijen Evaluasi UU 23/2014
              </h1>
              <p className="text-xs text-slate-300 leading-relaxed">
                Arsitektur terintegrasi pembagian urusan konkuren, naskah batang tubuh eksisting vs usulan reformulasi K/L, putusan MK, serta masukan Pemerintah Daerah se-Indonesia.
              </p>
            </div>

            <div className="flex items-center gap-2 self-start lg:self-center">
              <button
                onClick={fetchSummary}
                disabled={loading}
                className="p-2 bg-white/10 hover:bg-white/20 text-white rounded-xl text-xs font-semibold transition-all border border-white/10 flex items-center gap-1.5"
                title="Perbarui Statistik"
              >
                <RefreshCw size={13} className={cn(loading && "animate-spin")} />
                <span className="hidden sm:inline">Refresh Data</span>
              </button>
              
              <button
                onClick={() => setShowBanner(false)}
                className="p-2 bg-white/10 hover:bg-white/20 text-indigo-200 hover:text-white rounded-xl text-xs font-semibold transition-all border border-white/10 flex items-center gap-1"
                title="Sembunyikan Banner untuk Space Lebih Luas"
              >
                <ChevronUp size={14} />
                <span className="hidden sm:inline">Sembunyikan Banner</span>
              </button>
            </div>
          </div>

          {/* SUMMARY STATS GRID */}
          {summary && (
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 mt-5 pt-4 border-t border-white/10 text-xs">
              <div className="bg-slate-800/60 backdrop-blur p-2.5 rounded-xl border border-slate-700/50">
                <span className="text-[10px] text-slate-400 font-medium">Urusan Lampiran</span>
                <div className="text-lg font-bold text-white mt-0.5">{summary.total_bidang_lampiran} Bidang</div>
                <span className="text-[10px] text-blue-300">{summary.total_sub_urusan} Sub-Urusan</span>
              </div>
              <div className="bg-slate-800/60 backdrop-blur p-2.5 rounded-xl border border-slate-700/50">
                <span className="text-[10px] text-slate-400 font-medium">Kewenangan Norma</span>
                <div className="text-lg font-bold text-emerald-400 mt-0.5">{summary.total_butir_kewenangan_eksisting} Butir</div>
                <span className="text-[10px] text-emerald-300">Pusat - Prov - Kab/Kota</span>
              </div>
              <div className="bg-slate-800/60 backdrop-blur p-2.5 rounded-xl border border-slate-700/50">
                <span className="text-[10px] text-slate-400 font-medium">Usulan K/L & MK</span>
                <div className="text-lg font-bold text-indigo-300 mt-0.5">{summary.total_usulan_kl} Poin</div>
                <span className="text-[10px] text-indigo-200">K/L Teknis & Putusan MK</span>
              </div>
              <div className="bg-slate-800/60 backdrop-blur p-2.5 rounded-xl border border-slate-700/50">
                <span className="text-[10px] text-slate-400 font-medium">Usulan Pemda</span>
                <div className="text-lg font-bold text-amber-400 mt-0.5">{summary.total_usulan_daerah} Poin</div>
                <span className="text-[10px] text-amber-300">Provinsi & Kab/Kota</span>
              </div>
              <div className="bg-slate-800/60 backdrop-blur p-2.5 rounded-xl border border-slate-700/50">
                <span className="text-[10px] text-slate-400 font-medium">Regulasi NSPK</span>
                <div className="text-lg font-bold text-purple-400 mt-0.5">{summary.total_regulasi_nspk} Aturan</div>
                <span className="text-[10px] text-purple-300">UU, PP, Perpres, Permen</span>
              </div>
              <div className="bg-slate-800/60 backdrop-blur p-2.5 rounded-xl border border-slate-700/50">
                <span className="text-[10px] text-slate-400 font-medium">Status Kurasi</span>
                <div className="text-lg font-bold text-rose-400 mt-0.5">{summary.client_submissions_pending} Pending</div>
                <span className="text-[10px] text-emerald-300">{summary.client_submissions_approved} Disetujui</span>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="bg-slate-900/90 text-white px-4 py-2 rounded-2xl border border-indigo-500/20 shadow-md flex items-center justify-between text-xs animate-fadeIn">
          <div className="flex items-center gap-2">
            <Scale size={15} className="text-blue-400" />
            <span className="font-bold text-white">Portal Evaluasi UU 23/2014</span>
            <span className="text-slate-500">•</span>
            <span className="text-slate-300 text-[11px]">Naskah Asli & Pembagian 32 Urusan Konkuren</span>
          </div>
          <button
            onClick={() => setShowBanner(true)}
            className="text-xs text-indigo-300 hover:text-white flex items-center gap-1 font-semibold py-1 px-2.5 rounded-lg bg-indigo-950/60 hover:bg-indigo-900/80 border border-indigo-500/30 transition-all"
            title="Tampilkan Kembali Banner Ringkasan"
          >
            <ChevronDown size={13} />
            <span>Tampilkan Ringkasan</span>
          </button>
        </div>
      )}

      {/* RENDER ACTIVE SUB-MODULE */}
      <main className="min-h-[500px]">
        <Outlet context={{ summary, onRefreshSummary: fetchSummary, ...dashboardContext }} />
      </main>
    </div>
  );
}

