import React, { useState } from 'react';
import { Bell, Search, User, ChevronDown, LogOut, Menu, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { useNavigate } from 'react-router-dom';

interface TopNavProps {
  isSidebarCollapsed?: boolean;
  onToggleSidebar?: () => void;
}

export default function TopNav({ isSidebarCollapsed, onToggleSidebar }: TopNavProps) {
  const navigate = useNavigate();
  const [showDropdown, setShowDropdown] = useState(false);
  const userObj = JSON.parse(localStorage.getItem('dashtu_user') || '{}');
  const user = userObj.user || userObj; // Dukung struktur {user, access_token} atau {nama, role}

  const handleLogout = () => {
    localStorage.removeItem('dashtu_user');
    navigate('/login');
  };

  return (
    <header className="h-16 flex items-center justify-between px-4 sm:px-8 border-b border-slate-200 bg-white sticky top-0 z-10">
      <div className="flex items-center gap-3 flex-1 max-w-md">
        {onToggleSidebar && (
          <button
            onClick={onToggleSidebar}
            className="p-2 rounded-xl text-slate-500 hover:text-slate-800 hover:bg-slate-100 transition-all shrink-0 cursor-pointer"
            title={isSidebarCollapsed ? "Buka Panel Samping (Expand)" : "Sembunyikan Panel Samping (Collapse)"}
            aria-label="Toggle Sidebar"
          >
            {isSidebarCollapsed ? <PanelLeftOpen size={19} /> : <PanelLeftClose size={19} />}
          </button>
        )}
        <div className="relative flex-1 group">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500 w-4 h-4 group-focus-within:text-blue-500 transition-colors" />
          <input 
            type="text" 
            placeholder="Cari surat, kegiatan, atau disposisi..." 
            className="w-full bg-slate-50 border border-slate-200 rounded-full py-2 pl-10 pr-4 text-sm text-slate-800 focus:outline-none focus:border-blue-500/50 focus:ring-1 focus:ring-blue-500/50 transition-all placeholder:text-slate-500"
          />
        </div>
      </div>

      <div className="flex items-center gap-6">
        <button 
          className="relative p-2 text-slate-500 hover:text-slate-800 transition-colors rounded-full hover:bg-slate-100 cursor-pointer"
          aria-label="Pemberitahuan notifikasi"
          title="Notifikasi"
        >
          <Bell className="w-5 h-5" />
          <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-rose-500 rounded-full border border-white"></span>
        </button>
        
        {/* User Profile dengan Dropdown Menu */}
        <div className="relative">
          <button 
            onClick={() => setShowDropdown(s => !s)}
            className="flex items-center gap-3 pl-6 border-l border-slate-200 focus:outline-none group cursor-pointer"
            aria-expanded={showDropdown}
            aria-haspopup="true"
            aria-label="Menu profil pengguna"
          >
            <div className="w-8 h-8 rounded-full bg-slate-200 p-[2px]">
              <div className="w-full h-full rounded-full bg-slate-100 flex items-center justify-center overflow-hidden">
                <User className="w-4 h-4 text-slate-500" />
              </div>
            </div>
            <div className="flex flex-col text-left">
              <span className="text-sm font-medium text-slate-800 leading-tight group-hover:text-slate-900 transition-colors">{user.nama || 'Administrator'}</span>
              <span className="text-[10px] text-slate-500 font-semibold uppercase tracking-wider">{user.role || 'Admin'}</span>
            </div>
            <ChevronDown className={`w-3.5 h-3.5 text-slate-500 group-hover:text-slate-600 transition-transform duration-200 ${showDropdown ? 'rotate-180' : ''}`} />
          </button>

          {showDropdown && (
            <>
              {/* Overlay klik-luar untuk menutup dropdown */}
              <div className="fixed inset-0 z-10" onClick={() => setShowDropdown(false)} />
              
              {/* Menu Dropdown */}
              <div className="absolute right-0 mt-2.5 w-48 bg-white border border-slate-200 rounded-xl shadow-lg py-1.5 z-20 animate-in fade-in slide-in-from-top-2 duration-150">
                <div className="px-4 py-2 border-b border-slate-100 mb-1.5">
                  <div className="text-xs text-slate-500">Masuk sebagai:</div>
                  <div className="text-xs font-semibold text-slate-800 truncate">{user.email || 'admin@supd2.net'}</div>
                </div>
                
                <button
                  onClick={handleLogout}
                  className="w-full flex items-center gap-2.5 px-4 py-2.5 text-xs font-medium text-rose-600 hover:bg-rose-50 hover:text-rose-700 transition-all text-left"
                >
                  <LogOut size={14} />
                  Keluar Sistem
                </button>
              </div>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
