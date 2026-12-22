import { useEffect, useRef, useState } from 'react';
import { Download, Printer, RefreshCw, X } from 'lucide-react';
import { toast } from 'sonner';

interface DisposisiPrintModalProps {
  previewUrl: string | null;
  downloadUrl?: string;
  subtitle?: string;
  onClose: () => void;
}

/**
 * Reusable modal pratinjau cetak Lembar Disposisi (A5 PDF inline) yang memicu
 * dialog cetak browser ke printer tersimpan user.
 */
export function DisposisiPrintModal({
  previewUrl,
  downloadUrl,
  subtitle,
  onClose,
}: DisposisiPrintModalProps) {
  const [loading, setLoading] = useState(true);
  const iframeRef = useRef<HTMLIFrameElement | null>(null);

  useEffect(() => {
    if (previewUrl) {
      setLoading(true);
    }
  }, [previewUrl]);

  if (!previewUrl) return null;

  const triggerBrowserPrint = () => {
    try {
      iframeRef.current?.contentWindow?.focus();
      iframeRef.current?.contentWindow?.print();
    } catch (err) {
      console.error('Gagal memicu dialog cetak browser:', err);
      toast.error('Silakan klik tombol Print pada toolbar PDF (Ctrl+P).');
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/70 backdrop-blur-xs flex items-center justify-center p-4 animate-fadeIn">
      <div className="bg-white rounded-3xl shadow-2xl border border-slate-200 w-full max-w-4xl h-[90vh] overflow-hidden flex flex-col">
        <div className="px-6 py-4 bg-gradient-to-r from-slate-900 to-slate-800 text-white flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white shadow">
              <Printer size={20} />
            </div>
            <div>
              <h3 className="font-bold text-base">Pratinjau Cetak Lembar Disposisi (A5)</h3>
              {subtitle && <p className="text-xs text-slate-300 font-mono">{subtitle}</p>}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 hover:bg-white/10 rounded-xl text-slate-300 hover:text-white transition-colors"
          >
            <X size={20} />
          </button>
        </div>

        <div className="relative flex-1 bg-slate-100">
          {loading && (
            <div className="absolute inset-0 z-10 flex flex-col items-center justify-center gap-2 bg-slate-100/90 text-slate-600">
              <RefreshCw size={24} className="animate-spin text-blue-600" />
              <p className="text-xs font-semibold">Menyiapkan layout cetak A5...</p>
            </div>
          )}
          <iframe
            ref={iframeRef}
            title="Pratinjau Cetak Lembar Disposisi"
            src={previewUrl}
            onLoad={() => {
              setLoading(false);
              setTimeout(triggerBrowserPrint, 250);
            }}
            className="w-full h-full border-0"
          />
        </div>

        <div className="px-6 py-3.5 bg-slate-50 border-t border-slate-200 flex items-center justify-between gap-3">
          {downloadUrl ? (
            <a
              href={downloadUrl}
              className="px-3.5 py-2 bg-white hover:bg-slate-100 text-slate-700 border border-slate-200 rounded-xl text-xs font-medium flex items-center gap-1.5 transition-colors"
            >
              <Download size={14} /> Unduh .docx
            </a>
          ) : (
            <span />
          )}
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-xl text-xs font-semibold transition-colors"
            >
              Tutup
            </button>
            <button
              type="button"
              onClick={triggerBrowserPrint}
              disabled={loading}
              className="px-5 py-2 bg-blue-600 hover:bg-blue-700 disabled:bg-slate-300 text-white rounded-xl text-xs font-bold flex items-center gap-2 transition-all shadow-md"
            >
              <Printer size={14} /> Cetak ke Printer
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
