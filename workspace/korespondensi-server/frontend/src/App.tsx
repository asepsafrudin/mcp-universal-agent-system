import React, { Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClientProvider } from './providers/QueryClientProvider';
import { ToastProvider } from './providers/ToastProvider';
import DashboardLayout from './layouts/DashboardLayout';
import TableSkeleton from './components/TableSkeleton';

const Dashboard = React.lazy(() => import('./pages/Dashboard'));
const SuratInternal = React.lazy(() => import('./pages/SuratInternal'));
const SuratEksternal = React.lazy(() => import('./pages/SuratEksternal'));
const LembarDisposisi = React.lazy(() => import('./pages/LembarDisposisi'));
const Vault = React.lazy(() => import('./pages/Vault'));
const Arsip = React.lazy(() => import('./pages/Arsip'));
const SrikandiReport = React.lazy(() => import('./pages/SrikandiReport'));
const Pengaturan = React.lazy(() => import('./pages/Pengaturan'));

export default function App() {
  return (
    <QueryClientProvider>
      <BrowserRouter>
        <ToastProvider />
        <Suspense fallback={<div className="p-8"><TableSkeleton rows={8} cols={6} /></div>}>
          <Routes>
            <Route path="/login" element={<Navigate to="/" replace />} />
            <Route path="/" element={<DashboardLayout />}>
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="dashboard" element={<Dashboard />} />
              <Route path="surat-eksternal" element={<SuratEksternal />} />
              <Route path="disposisi" element={<LembarDisposisi />} />
              <Route path="internal" element={<SuratInternal />} />
              <Route path="surat-keluar-puu" element={<Vault />} />
              <Route path="vault" element={<Navigate to="/surat-keluar-puu" replace />} />
              <Route path="arsip" element={<Arsip />} />
              <Route path="srikandi" element={<SrikandiReport />} />
              <Route path="admin" element={<Pengaturan />} />
              <Route path="settings" element={<Navigate to="/admin" replace />} />
            </Route>

            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
