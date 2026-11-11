import React, { Suspense } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClientProvider } from './providers/QueryClientProvider';
import { ToastProvider } from './providers/ToastProvider';
import DashboardLayout from './layouts/DashboardLayout';
import Login from './pages/Login';
import TableSkeleton from './components/TableSkeleton';

const Dashboard = React.lazy(() => import('./pages/Dashboard'));
const SuratInternal = React.lazy(() => import('./pages/SuratInternal'));
const SuratEksternal = React.lazy(() => import('./pages/SuratEksternal'));
const LembarDisposisi = React.lazy(() => import('./pages/LembarDisposisi'));
const Vault = React.lazy(() => import('./pages/Vault'));
const Arsip = React.lazy(() => import('./pages/Arsip'));
const SrikandiReport = React.lazy(() => import('./pages/SrikandiReport'));
const Pengaturan = React.lazy(() => import('./pages/Pengaturan'));

// Modul Evaluasi UU 23
const EvaluasiLayout = React.lazy(() => import('./pages/evaluasi-uu23/EvaluasiLayout'));
const BatangTubuhPage = React.lazy(() => import('./pages/evaluasi-uu23/BatangTubuhPage'));
const LampiranPage = React.lazy(() => import('./pages/evaluasi-uu23/LampiranPage'));
const BangdaSotkPage = React.lazy(() => import('./pages/evaluasi-uu23/BangdaSotkPage'));
const NaskahAsliPage = React.lazy(() => import('./pages/evaluasi-uu23/NaskahAsliPage'));
const NspkPage = React.lazy(() => import('./pages/evaluasi-uu23/NspkPage'));
const KorespondensiPage = React.lazy(() => import('./pages/evaluasi-uu23/KorespondensiPage'));
const MejaKurasiPage = React.lazy(() => import('./pages/evaluasi-uu23/MejaKurasiPage'));
const MatriksDimKlPage = React.lazy(() => import('./pages/evaluasi-uu23/MatriksDimKlPage'));
const KonsideranPage = React.lazy(() => import('./pages/evaluasi-uu23/KonsideranPage'));
const DimSubditBangdaPage = React.lazy(() => import('./pages/evaluasi-uu23/DimSubditBangdaPage'));
const DimDaerahPage = React.lazy(() => import('./pages/evaluasi-uu23/DimDaerahPage'));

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
            <Route path="evaluasi-uu23" element={<EvaluasiLayout />}>
              <Route index element={<Navigate to="konsideran" replace />} />
              <Route path="konsideran" element={<KonsideranPage />} />
              <Route path="batang-tubuh" element={<BatangTubuhPage />} />
              <Route path="lampiran" element={<LampiranPage />} />
              <Route path="dim-kl" element={<MatriksDimKlPage />} />
              <Route path="dim-daerah" element={<DimDaerahPage />} />
              <Route path="dim-subdit" element={<DimSubditBangdaPage />} />
              <Route path="korespondensi" element={<KorespondensiPage />} />
              <Route path="meja-kurasi" element={<MejaKurasiPage />} />
              <Route path="bangda-sotk" element={<BangdaSotkPage />} />
              <Route path="naskah-asli" element={<NaskahAsliPage />} />
              <Route path="nspk" element={<NspkPage />} />
            </Route>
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
