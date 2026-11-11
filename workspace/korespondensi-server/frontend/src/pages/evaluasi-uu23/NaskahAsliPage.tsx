import React, { useState, useEffect } from 'react';
import { useOutletContext } from 'react-router-dom';
import axios from 'axios';
import { 
  BookOpen, Search, ExternalLink, Copy, Check, Filter, 
  Sparkles, FileText, ChevronDown, Tag, Info, Layers, X,
  PanelLeftClose, PanelLeftOpen
} from 'lucide-react';
import { cn } from '../../lib/utils';
import { NaskahAsliResponse, NaskahAsliBab, NaskahAsliPasal, PdfTocMap } from './types';
import { PdfInteractiveViewer } from '../../components/pdf/PdfInteractiveViewer';

export default function NaskahAsliPage() {
  const [tocMap, setTocMap] = useState<PdfTocMap | null>(null);
  const [naskahData, setNaskahData] = useState<NaskahAsliResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [showAuxiliary, setShowAuxiliary] = useState<boolean>(false);
  const [selectedBab, setSelectedBab] = useState<string>('ALL');
  const [searchKeyword, setSearchKeyword] = useState<string>('');
  const [copiedLabel, setCopiedLabel] = useState<string | null>(null);

  const { isSidebarCollapsed, toggleSidebar } = useOutletContext<{
    isSidebarCollapsed?: boolean;
    toggleSidebar?: () => void;
  }>() || {};

  const fetchMetadataAndToc = async () => {
    try {
      setLoading(true);
      const [tocRes, naskahRes] = await Promise.all([
        axios.get('/api/uu23/pdf/toc-map'),
        axios.get('/api/uu23/naskah-asli')
      ]);

      if (tocRes.data) {
        setTocMap(tocRes.data);
      }
      if (naskahRes.data && naskahRes.data.data) {
        setNaskahData(naskahRes.data.data);
      }
    } catch (err) {
      console.error("Gagal memuat metadata & TOC naskah otentik UU 23/2014:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMetadataAndToc();
  }, []);

  const handleCopyPasal = (pasal: NaskahAsliPasal) => {
    const text = `${pasal.label} UU No. 23 Tahun 2014 tentang Pemerintahan Daerah:\n\n${pasal.isi || pasal.teks_lengkap}`;
    navigator.clipboard.writeText(text);
    setCopiedLabel(pasal.label);
    setTimeout(() => setCopiedLabel(null), 2000);
  };

  const filteredBabList = (naskahData?.bab_list || []).filter(bab => {
    const matchBab = selectedBab === 'ALL' || bab.nomor === selectedBab;
    const q = searchKeyword.toLowerCase();
    const matchSearch = !q ||
      bab.nomor.toLowerCase().includes(q) ||
      bab.judul.toLowerCase().includes(q) ||
      bab.deskripsi.toLowerCase().includes(q) ||
      bab.pasal_list.some(p => 
        p.label.toLowerCase().includes(q) ||
        p.isi.toLowerCase().includes(q) ||
        String(p.nomor).includes(q)
      );

    return matchBab && matchSearch;
  });

  return (
    <div className="space-y-3 animate-fadeIn">
      {/* HEADER BANNER */}
      <div className="bg-gradient-to-br from-slate-900 via-blue-950 to-slate-900 text-white p-4 sm:p-5 rounded-3xl border border-blue-500/30 shadow-lg flex flex-col md:flex-row justify-between items-start md:items-center gap-3">
        <div className="space-y-1">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="px-2.5 py-0.5 bg-blue-500/20 text-blue-300 border border-blue-400/30 text-[10px] font-bold rounded-md uppercase tracking-wider">
              Single Source of Truth • Naskah Otentik
            </span>
            <span className="px-2.5 py-0.5 bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-[10px] font-bold rounded-md">
              LN 2014 No. 244 • TLN No. 5587 (BPK RI)
            </span>
            <span className="px-2.5 py-0.5 bg-amber-500/20 text-amber-300 border border-amber-500/30 text-[10px] font-bold rounded-md flex items-center gap-1">
              <Sparkles size={11} /> Format Lanskap: 32 Urusan (Hal 314–460)
            </span>
          </div>
          <h2 className="text-base sm:text-lg font-black tracking-tight text-white flex items-center gap-2">
            <BookOpen className="text-blue-400 shrink-0" size={20} />
            UU Nomor 23 Tahun 2014 tentang Pemerintahan Daerah
          </h2>
          <p className="text-xs text-slate-300">
            Naskah Asli 460 Halaman (Batang Tubuh 411 Pasal, Penjelasan Resmi PDP, & Lampiran 32 Bidang Urusan Konkuren Lanskap)
          </p>
        </div>

        <div className="flex items-center gap-2 shrink-0 flex-wrap">
          {toggleSidebar && (
            <button
              onClick={toggleSidebar}
              className={cn(
                "px-3 py-1.5 rounded-xl text-xs font-bold transition-all shadow-sm flex items-center gap-1.5 border",
                isSidebarCollapsed
                  ? "bg-indigo-600/30 text-indigo-300 border-indigo-500/40 hover:bg-indigo-600/50"
                  : "bg-slate-800 hover:bg-slate-700 text-slate-200 border-slate-700"
              )}
              title={isSidebarCollapsed ? "Perluas Sidebar Utama Dashboard" : "Sembunyikan Sidebar Utama Dashboard (Dapatkan Space Lebih Lega)"}
            >
              {isSidebarCollapsed ? <PanelLeftOpen size={14} /> : <PanelLeftClose size={14} />}
              <span>{isSidebarCollapsed ? "Buka Sidebar" : "Tutup Sidebar"}</span>
            </button>
          )}

          <button
            onClick={() => setShowAuxiliary(!showAuxiliary)}
            className={cn(
              "px-3 py-1.5 rounded-xl text-xs font-bold transition-all shadow-sm flex items-center gap-1.5 border",
              showAuxiliary
                ? "bg-purple-600 text-white border-purple-400"
                : "bg-slate-800 hover:bg-slate-700 text-slate-200 border-slate-700"
            )}
          >
            <Layers size={14} />
            <span>{showAuxiliary ? "Tutup Data" : "Lapisan Data"}</span>
          </button>

          <a
            href="https://peraturan.bpk.go.id/Details/38685/uu-no-23-tahun-2014"
            target="_blank"
            rel="noreferrer"
            className="px-3 py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold transition-all shadow-sm flex items-center gap-1.5"
          >
            <ExternalLink size={14} />
            <span>JDIH BPK RI</span>
          </a>
        </div>
      </div>

      {/* PRIMARY VIEW: CONTROLLED INTERACTIVE PDF CANVAS */}
      <PdfInteractiveViewer
        pdfUrl="/api/uu23/pdf/stream"
        tocMap={tocMap}
        showAuxiliary={showAuxiliary}
        onToggleAuxiliary={() => setShowAuxiliary(!showAuxiliary)}
        isAppSidebarCollapsed={isSidebarCollapsed}
        onToggleAppSidebar={toggleSidebar}
      />

      {/* AUXILIARY DEEP LAYER (STRUCTURED JSON / SQL ARTICLES) */}
      {showAuxiliary && (
        <div className="bg-slate-950 text-white p-6 rounded-3xl border border-purple-500/40 shadow-2xl space-y-6 mt-6 animate-fadeIn">
          <div className="flex items-center justify-between pb-4 border-b border-slate-800">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="px-2 py-0.5 bg-purple-500/20 text-purple-300 border border-purple-400/30 text-[10px] font-bold rounded uppercase">
                  Auxiliary Data Layer
                </span>
                <h3 className="text-base font-bold text-white flex items-center gap-2">
                  <Layers size={18} className="text-purple-400" />
                  Inspeksi Data Terstruktur (411 Pasal & 27 BAB)
                </h3>
              </div>
              <p className="text-xs text-slate-400">
                Representasi terstruktur JSON/PostgreSQL untuk keperluan ekspor data, analitik NLP, dan sinkronisasi matriks komparasi.
              </p>
            </div>
            <button
              onClick={() => setShowAuxiliary(false)}
              className="p-1.5 bg-slate-900 hover:bg-slate-800 text-slate-400 hover:text-white rounded-xl border border-slate-800"
            >
              <X size={18} />
            </button>
          </div>

          {/* FILTER & SEARCH BAR */}
          <div className="bg-slate-900 p-4 rounded-2xl border border-slate-800 flex flex-col md:flex-row gap-3 justify-between items-center">
            <div className="relative flex-1 w-full">
              <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Filter nomor pasal, nama BAB, atau kata kunci norma JSON..."
                value={searchKeyword}
                onChange={(e) => setSearchKeyword(e.target.value)}
                className="w-full pl-10 pr-4 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-blue-500"
              />
            </div>

            <div className="w-full sm:w-72">
              <select
                value={selectedBab}
                onChange={(e) => setSelectedBab(e.target.value)}
                className="w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs font-semibold text-slate-300 focus:outline-blue-500"
              >
                <option value="ALL">Semua BAB ({(naskahData?.bab_list || []).length} Bagian)</option>
                {(naskahData?.bab_list || []).map((b) => (
                  <option key={b.nomor} value={b.nomor}>
                    {b.nomor}: {b.judul} ({b.pasal_range})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* ARTICLES IN JSON FORMAT */}
          <div className="space-y-4 max-h-[600px] overflow-y-auto pr-2 scrollbar-thin scrollbar-thumb-slate-800">
            {filteredBabList.map((bab, bIdx) => (
              <div key={bIdx} className="bg-slate-900 rounded-2xl border border-slate-800 overflow-hidden">
                <div className="p-3.5 bg-slate-800/80 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 bg-blue-500/30 text-blue-300 font-mono font-bold text-[11px] rounded">
                      {bab.nomor}
                    </span>
                    <span className="font-bold text-xs text-slate-200">{bab.judul}</span>
                  </div>
                  <span className="text-[11px] font-mono text-slate-400">{bab.pasal_range}</span>
                </div>

                <div className="p-4 space-y-4 divide-y divide-slate-800/60">
                  {bab.pasal_list.map((pasal, pIdx) => (
                    <div key={pIdx} className={pIdx > 0 ? "pt-4 space-y-2" : "space-y-2"}>
                      <div className="flex items-center justify-between">
                        <span className="px-2.5 py-0.5 bg-blue-900/60 text-blue-300 border border-blue-700/50 text-[11px] font-bold rounded-lg font-mono">
                          {pasal.label}
                        </span>
                        <button
                          onClick={() => handleCopyPasal(pasal)}
                          className="px-2 py-1 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-lg text-[11px] font-semibold flex items-center gap-1 transition-all"
                        >
                          {copiedLabel === pasal.label ? (
                            <>
                              <Check size={12} className="text-emerald-400" />
                              <span className="text-emerald-400 font-bold">Tersalin!</span>
                            </>
                          ) : (
                            <>
                              <Copy size={12} />
                              <span>Salin</span>
                            </>
                          )}
                        </button>
                      </div>

                      <div className="text-xs text-slate-300 font-mono whitespace-pre-line bg-slate-950 p-3.5 rounded-xl border border-slate-800/80 leading-relaxed">
                        {pasal.isi || pasal.teks_lengkap}
                      </div>

                      {pasal.penjelasan && (
                        <div className="text-[11px] text-emerald-400/90 bg-emerald-950/40 p-2.5 rounded-xl border border-emerald-800/30">
                          <span className="font-bold">Penjelasan Resmi: </span>
                          {pasal.penjelasan}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
