import React, { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { 
  LayoutDashboard, 
  Mail, 
  FileText, 
  CheckSquare, 
  Settings, 
  Archive, 
  FileCheck2, 
  Scale, 
  ShieldCheck, 
  PanelLeftClose,
  PanelLeftOpen,
  BookOpenCheck
} from 'lucide-react';
import { cn } from '../lib/utils';
import ProdukHukumModal from './ProdukHukumModal';

export interface SidebarProps {
  isCollapsed?: boolean;
  onToggle?: () => void;
}

export default function Sidebar({ isCollapsed = false, onToggle }: SidebarProps) {
  const [showProdukHukum, setShowProdukHukum] = useState(false);

  const administrasiItems = [
    { icon: Mail, label: 'Surat Masuk (ULA)', path: '/surat-eksternal', hint: 'Penerimaan' },
    { icon: FileCheck2, label: 'Lembar Disposisi', path: '/disposisi', hint: 'Instruksi' },
    { icon: FileText, label: 'Surat Internal PUU', path: '/internal', hint: 'Nota Dinas' },
    { icon: CheckSquare, label: 'Surat Keluar PUU', path: '/surat-keluar-puu', hint: 'Naskah Final' },
    { icon: Archive, label: 'Arsip Digital', path: '/arsip', hint: 'Repositori' },
    { icon: ShieldCheck, label: 'Laporan SRIKANDI', path: '/srikandi', hint: 'Persuratan Resmi' },
  ];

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

      {/* SECTION: TOOLS REFERENSI */}
      <div className={cn("pb-2", isCollapsed ? "px-2" : "px-3")}>
        <div className="pt-2 border-t border-slate-800/70 space-y-1">
          {!isCollapsed && (
            <div className="px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-500">
              Tools & Referensi
            </div>
          )}
          <button
            type="button"
            onClick={() => setShowProdukHukum(true)}
            title={isCollapsed ? "Produk Hukum Bangda (OCR & Verifikasi)" : undefined}
            className={cn(
              "w-full flex items-center rounded-xl text-xs font-medium transition-all group text-slate-300 hover:text-white hover:bg-slate-800/70 cursor-pointer",
              isCollapsed ? "justify-center p-2" : "justify-between px-3 py-2"
            )}
          >
            <div className="flex items-center gap-2.5">
              <BookOpenCheck size={15} className="text-blue-400 group-hover:scale-110 transition-transform shrink-0" />
              {!isCollapsed && <span className="text-[12px]">Produk Hukum Bangda</span>}
            </div>
            {!isCollapsed && (
              <span className="text-[10px] text-slate-500 group-hover:text-slate-300">OCR</span>
            )}
          </button>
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
      <ProdukHukumModal
        isOpen={showProdukHukum}
        onClose={() => setShowProdukHukum(false)}
      />
    </aside>
  );
}
