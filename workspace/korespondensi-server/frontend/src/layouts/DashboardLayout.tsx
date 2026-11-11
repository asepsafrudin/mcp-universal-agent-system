import React, { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import Sidebar from '../components/Sidebar';
import TopNav from '../components/TopNav';
import { cn } from '../lib/utils';

export default function DashboardLayout() {
  const location = useLocation();
  const isWidePage = location.pathname.includes('/evaluasi-uu23/naskah-asli');

  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem('sidebar_collapsed') === 'true';
    } catch {
      return false;
    }
  });

  const toggleSidebar = () => {
    setIsSidebarCollapsed(prev => {
      const next = !prev;
      try {
        localStorage.setItem('sidebar_collapsed', String(next));
      } catch (e) {
        console.error(e);
      }
      return next;
    });
  };

  return (
    <div className="flex h-screen bg-slate-50 text-slate-900 overflow-hidden relative font-sans">
      <Sidebar isCollapsed={isSidebarCollapsed} onToggle={toggleSidebar} />
      <main className="flex-1 flex flex-col min-w-0 relative z-10 transition-all duration-300">
        <TopNav isSidebarCollapsed={isSidebarCollapsed} onToggleSidebar={toggleSidebar} />
        <div className={cn(
          "flex-1 overflow-auto scroll-smooth transition-all",
          isWidePage ? "p-2 sm:p-4 lg:p-5" : "p-4 sm:p-6 lg:p-8"
        )}>
          <div className={cn(
            "transition-all duration-300",
            isWidePage ? "w-full max-w-none" : "max-w-7xl mx-auto"
          )}>
            <Outlet context={{ isSidebarCollapsed, toggleSidebar, setIsSidebarCollapsed }} />
          </div>
        </div>
      </main>
    </div>
  );
}

