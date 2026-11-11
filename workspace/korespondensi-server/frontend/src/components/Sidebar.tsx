import React from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { 
  LayoutDashboard, 
  Mail, 
  FileText, 
  CheckSquare, 
  Settings, 
  BookOpen, 
  Archive, 
  FileCheck2, 
  Scale, 
  Building2, 
  Layers, 
  ShieldCheck, 
  ChevronDown,
  Landmark,
  FileSpreadsheet,
  Compass,
  PanelLeftClose,
  PanelLeftOpen
} from 'lucide-react';
import { cn } from '../lib/utils';

export interface SidebarProps {
  isCollapsed?: boolean;
  onToggle?: () => void;
}

export default function Sidebar({ isCollapsed = false, onToggle }: SidebarProps) {
  const [evaluasiOpen, setEvaluasiOpen] = React.useState(true);
  const location = useLocation();

  // Kelompok Evaluasi UU 23 terstruktur berdasarkan arahan klaster baru
  const evaluasiClusters = [
    {
      clusterName: 'I. Sumber Norma & Regulasi',
      items: [
        { label: '1. Konsideran UU 23', path: '/evaluasi-uu23/konsideran', icon: Landmark, count: 'Pondasi' },
        { label: '2. Naskah Otentik UU 23', path: '/evaluasi-uu23/naskah-asli', icon: BookOpen, count: '411' },
        { label: '3. Inventaris 849 NSPK', path: '/evaluasi-uu23/nspk', icon: Layers, count: '849' },
      ]
    },
    {
      clusterName: 'II. Matrix Daftar Inventaris Masalah',
      items: [
        { label: '4. Matriks Batang Tubuh', path: '/evaluasi-uu23/batang-tubuh', icon: Scale, count: 'Dual-Lens' },
        { label: '5. Lampiran 32 Urusan', path: '/evaluasi-uu23/lampiran', icon: Layers, count: '32 Bidang' },
        { label: '6. Matriks DIM K/L', path: '/evaluasi-uu23/dim-kl', icon: FileSpreadsheet, count: '7 Pilar' },
        { label: '7. DIM Kuesioner Subdit', path: '/evaluasi-uu23/dim-subdit', icon: Building2, count: '108 Subdit' },
        { label: '8. Matriks DIM Daerah', path: '/evaluasi-uu23/dim-daerah', icon: Scale, count: '201 Butir' },
      ]
    },
    {
      clusterName: 'III. Aspirasi Masukan & Kurasi',
      items: [
        { label: '9. Korespondensi Masukan', path: '/evaluasi-uu23/korespondensi', icon: Mail, count: '16 Pemda' },
        { label: '10. Meja Kurasi Usulan', path: '/evaluasi-uu23/meja-kurasi', icon: ShieldCheck, count: 'Kurasi' },
      ]
    },
    {
      clusterName: 'IV. Kelembagaan SOTK Bangda',
      items: [
        { label: '11. SOTK Ditjen Bangda', path: '/evaluasi-uu23/bangda-sotk', icon: Building2, count: 'ERD' },
      ]
    }
  ];

  const administrasiItems = [
    { icon: Mail, label: 'Surat Masuk (ULA)', path: '/surat-eksternal', hint: 'Penerimaan' },
    { icon: FileCheck2, label: 'Lembar Disposisi', path: '/disposisi', hint: 'Instruksi' },
    { icon: FileText, label: 'Surat Internal PUU', path: '/internal', hint: 'Nota Dinas' },
    { icon: CheckSquare, label: 'Surat Keluar PUU', path: '/surat-keluar-puu', hint: 'Naskah Final' },
    { icon: Archive, label: 'Arsip Digital', path: '/arsip', hint: 'Repositori' },
    { icon: ShieldCheck, label: 'Laporan SRIKANDI', path: '/srikandi', hint: 'Persuratan Resmi' },
  ];

  const allEvaluasiItems = evaluasiClusters.flatMap(c => c.items);

  return (
    <aside className={cn(
      "flex-shrink-0 bg-slate-900 border-r border-slate-800 flex flex-col transition-all duration-300 select-none",
      isCollapsed ? "w-18" : "w-64"
    )}>
      {/* BRAND HEADER */}
      <div className={cn(
        "h-16 flex items-center border-b border-slate-800 bg-slate-950/40 transition-all",
        isCollapsed ? "justify-center px-2" : "justify-between px-4"
      )}>
        <div className="flex items-center gap-3 overflow-hidden">
          <div 
            onClick={onToggle}
            className="w-9 h-9 rounded-xl bg-gradient-to-tr from-blue-700 to-indigo-600 flex items-center justify-center shadow-md shadow-blue-500/20 ring-1 ring-white/10 shrink-0 cursor-pointer hover:scale-105 transition-transform"
            title={isCollapsed ? "Klik untuk memperluas panel (Expand)" : "PUU KORESPONDENSI"}
          >
            <Scale size={18} className="text-white" />
          </div>
          {!isCollapsed && (
            <div className="truncate">
              <div className="text-white font-black text-xs tracking-tight leading-none truncate">
                PUU KORESPONDENSI
              </div>
              <div className="text-[10px] font-semibold text-slate-400 tracking-wider uppercase mt-1 truncate">
                Ditjen Bina Bangda
              </div>
            </div>
          )}
        </div>

        {!isCollapsed && onToggle && (
          <button
            onClick={onToggle}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-all cursor-pointer"
            title="Sembunyikan Panel (Collapse)"
            aria-label="Collapse Sidebar"
          >
            <PanelLeftClose size={16} />
          </button>
        )}
      </div>
      
      {/* SCROLLABLE NAV BODY */}
      <div className={cn("flex-1 overflow-y-auto py-3 space-y-3", isCollapsed ? "px-2" : "px-3")}>
        {/* DASHBOARD LINK */}
        <div>
          <NavLink
            to="/dashboard"
            title={isCollapsed ? "Dashboard Utama" : undefined}
            className={({ isActive }) => cn(
              "flex items-center rounded-xl text-xs font-semibold transition-all duration-200 group relative",
              isCollapsed ? "justify-center p-2.5" : "gap-3 px-3.5 py-2.5",
              isActive 
                ? "bg-blue-600 text-white shadow-md shadow-blue-600/20" 
                : "text-slate-300 hover:text-white hover:bg-slate-800/80"
            )}
          >
            <LayoutDashboard size={16} className="group-hover:scale-110 transition-transform shrink-0" />
            {!isCollapsed && <span>Dashboard Utama</span>}
          </NavLink>
        </div>

        {/* SECTION: EVALUASI UU 23/2014 */}
        <div className="space-y-1">
          {!isCollapsed ? (
            /* EXPANDED EVALUASI SECTION */
            <>
              <div 
                onClick={() => setEvaluasiOpen(!evaluasiOpen)}
                className={cn(
                  "flex items-center justify-between px-3 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer",
                  location.pathname.startsWith('/evaluasi-uu23')
                    ? "bg-indigo-950/70 text-indigo-300 border border-indigo-500/30"
                    : "text-slate-300 hover:text-white hover:bg-slate-800/70"
                )}
              >
                <div className="flex items-center gap-2.5">
                  <Compass size={16} className="text-indigo-400" />
                  <span>Evaluasi UU 23/2014</span>
                </div>
                <ChevronDown size={14} className={cn("transition-transform duration-200 text-slate-400", evaluasiOpen && "rotate-180")} />
              </div>

              {evaluasiOpen && (
                <div className="mt-1 ml-2 pl-2.5 border-l border-slate-800/80 space-y-3 py-1">
                  {evaluasiClusters.map((cluster, cIdx) => (
                    <div key={cIdx} className="space-y-0.5">
                      <div className="px-2 py-0.5 text-[9px] font-extrabold uppercase tracking-wider text-slate-500 flex items-center gap-1">
                        <span className="w-1 h-1 rounded-full bg-slate-600"></span>
                        {cluster.clusterName}
                      </div>
                      {cluster.items.map((sub) => {
                        const isSubActive = location.pathname.startsWith(sub.path);
                        return (
                          <NavLink
                            key={sub.path}
                            to={sub.path}
                            className={cn(
                              "flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs font-medium transition-all group",
                              isSubActive
                                ? "bg-indigo-600 text-white shadow-sm font-semibold"
                                : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
                            )}
                          >
                            <div className="flex items-center gap-2 truncate">
                              <sub.icon size={13} className={isSubActive ? "text-white" : "text-slate-400 group-hover:text-slate-200"} />
                              <span className="truncate text-[11.5px]">{sub.label}</span>
                            </div>
                            {sub.count && (
                              <span className={cn(
                                "px-1.5 py-0.2 rounded text-[9.5px] font-bold shrink-0",
                                isSubActive ? "bg-indigo-700 text-white" : "bg-slate-800/90 text-indigo-300"
                              )}>
                                {sub.count}
                              </span>
                            )}
                          </NavLink>
                        );
                      })}
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            /* COLLAPSED EVALUASI ICONS */
            <div className="space-y-1 pt-1">
              <div 
                className={cn(
                  "flex items-center justify-center p-2 rounded-xl text-xs font-bold transition-all relative",
                  location.pathname.startsWith('/evaluasi-uu23')
                    ? "bg-indigo-950 text-indigo-300 ring-1 ring-indigo-500/40"
                    : "text-slate-400"
                )}
                title="Sistem Evaluasi UU 23/2014 (10 Modul)"
              >
                <Compass size={16} className="text-indigo-400" />
              </div>

              <div className="space-y-0.5 pt-1 border-t border-slate-800/60">
                {allEvaluasiItems.map((sub) => {
                  const isSubActive = location.pathname.startsWith(sub.path);
                  return (
                    <NavLink
                      key={sub.path}
                      to={sub.path}
                      title={sub.label}
                      className={cn(
                        "flex items-center justify-center p-2 rounded-lg transition-all group relative",
                        isSubActive
                          ? "bg-indigo-600 text-white shadow-xs"
                          : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/60"
                      )}
                    >
                      <sub.icon size={15} className={isSubActive ? "text-white" : "text-slate-400 group-hover:text-white"} />
                    </NavLink>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* SECTION: TATA KELOLA KORESPONDENSI */}
        <div className="pt-2 border-t border-slate-800/70 space-y-1">
          {!isCollapsed ? (
            <>
              <div className="px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-500 flex items-center justify-between">
                <span>Tata Kelola Persuratan</span>
                <span className="text-[9px] text-slate-600">5 Alur</span>
              </div>
              {administrasiItems.map((item) => (
                <NavLink
                  key={item.path}
                  to={item.path}
                  className={({ isActive }) => cn(
                    "flex items-center justify-between px-3 py-2 rounded-xl text-xs font-medium transition-all group",
                    isActive 
                      ? "bg-blue-600 text-white shadow-sm font-semibold" 
                      : "text-slate-400 hover:text-white hover:bg-slate-800/70"
                  )}
                >
                  <div className="flex items-center gap-2.5">
                    <item.icon size={15} className="group-hover:scale-110 transition-transform text-slate-400 group-hover:text-white" />
                    <span className="text-[12px]">{item.label}</span>
                  </div>
                  <span className="text-[10px] text-slate-500 group-hover:text-slate-300">
                    {item.hint}
                  </span>
                </NavLink>
              ))}
            </>
          ) : (
            <div className="space-y-1">
              {administrasiItems.map((item) => (
                <NavLink
                  key={item.path}
                  to={item.path}
                  title={`${item.label} (${item.hint})`}
                  className={({ isActive }) => cn(
                    "flex items-center justify-center p-2 rounded-xl transition-all group",
                    isActive 
                      ? "bg-blue-600 text-white shadow-xs" 
                      : "text-slate-400 hover:text-white hover:bg-slate-800/70"
                  )}
                >
                  <item.icon size={15} className="group-hover:scale-110 transition-transform text-slate-400 group-hover:text-white" />
                </NavLink>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* FOOTER SETTINGS & TOGGLE */}
      <div className={cn(
        "p-2.5 border-t border-slate-800 bg-slate-950/40 flex items-center",
        isCollapsed ? "flex-col gap-2" : "justify-between"
      )}>
        <NavLink
          to="/admin"
          title={isCollapsed ? "Pengaturan Sistem" : undefined}
          className={({ isActive }) => cn(
            "flex items-center rounded-xl text-xs font-semibold transition-all group",
            isCollapsed ? "justify-center p-2" : "gap-2.5 px-3 py-2 flex-1",
            isActive
              ? "bg-slate-800 text-white"
              : "text-slate-400 hover:text-white hover:bg-slate-800/60"
          )}
        >
          <Settings size={15} className="group-hover:rotate-45 transition-transform shrink-0" />
          {!isCollapsed && <span>Pengaturan Sistem</span>}
        </NavLink>

        {onToggle && isCollapsed && (
          <button
            onClick={onToggle}
            className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition-all cursor-pointer"
            title="Buka Panel Navigasi (Expand)"
            aria-label="Expand Sidebar"
          >
            <PanelLeftOpen size={16} />
          </button>
        )}
      </div>
    </aside>
  );
}


