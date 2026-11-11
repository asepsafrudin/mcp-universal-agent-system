import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { 
  Scale, BookOpen, Search, Copy, Check, 
  Sparkles, FileText, ChevronDown, ChevronUp, 
  ShieldCheck, Landmark,
  Info, ArrowRight, FileCheck
} from 'lucide-react';
import { cn } from '../../lib/utils';
import { KonsideranResponse, KonsideranData } from './types';
import { PdfInteractiveViewer } from '../../components/pdf/PdfInteractiveViewer';

export default function KonsideranPage() {
  const [data, setData] = useState<KonsideranData | null>(null);
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'menimbang' | 'mengingat' | 'penjelasan' | 'pdf'>('menimbang');
  const [searchKeyword, setSearchKeyword] = useState<string>('');
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [expandedMenimbang, setExpandedMenimbang] = useState<{ [key: string]: boolean }>({
    'a': true, 'b': true, 'c': true, 'd': true, 'e': true
  });
  const [selectedUudPasal, setSelectedUudPasal] = useState<string | null>(null);

  const fetchKonsideran = async () => {
    try {
      setLoading(true);
      const res = await axios.get<KonsideranResponse>('/api/uu23/konsideran');
      if (res.data && res.data.data) {
        setData(res.data.data);
      }
    } catch (err) {
      console.error("Gagal memuat konsideran UU 23/2014:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchKonsideran();
  }, []);

  const handleCopyText = (text: string, id: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const handleCopyAllKonsideran = () => {
    if (!data) return;
    let fullText = `KONSIDERAN & DASAR HUKUM UU NOMOR 23 TAHUN 2014 TENTANG PEMERINTAHAN DAERAH\n`;
    fullText += `(Lembaran Negara RI Tahun 2014 No. 244, Tambahan Lembaran Negara RI No. 5587)\n\n`;
    fullText += `MENIMBANG:\n`;
    data.menimbang.forEach(item => {
      fullText += `${item.teks}\n\n`;
    });
    fullText += `MENGINGAT:\n${data.mengingat.teks_asli}\n\n`;
    fullText += `MEMUTUSKAN:\n${data.mengingat.klausa_persetujuan}`;
    handleCopyText(fullText, 'all_konsideran');
  };

  const toggleMenimbangExpand = (huruf: string) => {
    setExpandedMenimbang(prev => ({
      ...prev,
      [huruf]: !prev[huruf]
    }));
  };

  const filteredMenimbang = (data?.menimbang || []).filter(item => {
    if (!searchKeyword) return true;
    const q = searchKeyword.toLowerCase();
    return (
      item.huruf.toLowerCase().includes(q) ||
      item.kategori.toLowerCase().includes(q) ||
      item.esensi.toLowerCase().includes(q) ||
      item.teks.toLowerCase().includes(q) ||
      item.fokus.toLowerCase().includes(q)
    );
  });

  const filteredUud = (data?.mengingat?.daftar_rujukan_uud || []).filter(item => {
    if (!searchKeyword) return true;
    const q = searchKeyword.toLowerCase();
    return (
      item.pasal.toLowerCase().includes(q) ||
      item.substansi.toLowerCase().includes(q) ||
      item.implikasi.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* EXECUTIVE HEADER BANNER */}
      <div className="bg-gradient-to-br from-slate-900 via-indigo-950 to-slate-900 text-white p-6 sm:p-7 rounded-3xl border border-indigo-500/30 shadow-xl relative overflow-hidden">
        <div className="absolute -right-12 -top-12 w-80 h-80 bg-indigo-500/10 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute right-40 -bottom-12 w-64 h-64 bg-blue-500/10 rounded-full blur-3xl pointer-events-none" />

        <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-6 relative z-10">
          <div className="space-y-2 max-w-3xl">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="px-3 py-1 bg-indigo-500/20 text-indigo-300 border border-indigo-400/30 text-xs font-bold rounded-lg uppercase tracking-wider flex items-center gap-1.5">
                <Landmark size={14} className="text-indigo-400" />
                Pondasi Yuridis & Konstitusional
              </span>
              <span className="px-3 py-1 bg-emerald-500/20 text-emerald-300 border border-emerald-400/30 text-xs font-semibold rounded-lg">
                LN 2014 No. 244 • TLN No. 5587
              </span>
              <span className="px-3 py-1 bg-blue-500/20 text-blue-300 border border-blue-400/30 text-xs font-semibold rounded-lg">
                Disahkan: 30 September 2014
              </span>
            </div>
            <h1 className="text-xl sm:text-2xl font-black tracking-tight text-white flex items-center gap-2.5">
              <Scale className="text-indigo-400 shrink-0" size={26} />
              Materi Konsideran UU Nomor 23 Tahun 2014
            </h1>
            <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
              Analisis Komprehensif Landasan Filosofis, Sosiologis, Yuridis (<span className="text-indigo-300 font-semibold">Menimbang</span>) dan Dasar Hukum Konstitusional UUD NRI 1945 (<span className="text-indigo-300 font-semibold">Mengingat</span>) tentang Pemerintahan Daerah.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <button
              onClick={handleCopyAllKonsideran}
              className={cn(
                "px-4 py-2.5 rounded-xl text-xs font-bold transition-all shadow-md flex items-center gap-2 border",
                copiedId === 'all_konsideran'
                  ? "bg-emerald-600 text-white border-emerald-500"
                  : "bg-indigo-600 hover:bg-indigo-500 text-white border-indigo-500 hover:shadow-indigo-500/25"
              )}
            >
              {copiedId === 'all_konsideran' ? <Check size={16} /> : <Copy size={16} />}
              {copiedId === 'all_konsideran' ? "Tersalin ke Clipboard!" : "Salin Seluruh Konsideran"}
            </button>
          </div>
        </div>

        {/* METADATA STRIP */}
        <div className="mt-6 pt-5 border-t border-slate-800 grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
          <div>
            <span className="text-slate-400 block text-[11px]">Pejabat Pengesah:</span>
            <span className="font-semibold text-slate-200">DR. H. Susilo Bambang Yudhoyono</span>
            <span className="text-slate-400 block text-[10px]">Presiden Republik Indonesia</span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Pejabat Pengundang:</span>
            <span className="font-semibold text-slate-200">Amir Syamsudin</span>
            <span className="text-slate-400 block text-[10px]">Menteri Hukum dan HAM</span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Tanggal Pengundangan:</span>
            <span className="font-semibold text-slate-200">2 Oktober 2014</span>
            <span className="text-slate-400 block text-[10px]">Jakarta, Indonesia</span>
          </div>
          <div>
            <span className="text-slate-400 block text-[11px]">Total Rujukan UUD 1945:</span>
            <span className="font-semibold text-indigo-300">10 Pasal Konstitusi</span>
            <span className="text-slate-400 block text-[10px]">Pondasi Otonomi Daerah</span>
          </div>
        </div>
      </div>

      {/* NAVIGATION TABS & SEARCH BAR */}
      <div className="flex flex-col md:flex-row justify-between items-stretch md:items-center gap-4 bg-white p-3.5 rounded-2xl border border-slate-200 shadow-sm">
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1 md:pb-0">
          <button
            onClick={() => setActiveTab('menimbang')}
            className={cn(
              "px-4 py-2 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap",
              activeTab === 'menimbang'
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            )}
          >
            <Sparkles size={15} />
            1. Menimbang (5 Landasan)
            <span className={cn("px-2 py-0.5 rounded-full text-[10px]", activeTab === 'menimbang' ? "bg-indigo-800 text-indigo-100" : "bg-slate-200 text-slate-700")}>
              5 Butir
            </span>
          </button>

          <button
            onClick={() => setActiveTab('mengingat')}
            className={cn(
              "px-4 py-2 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap",
              activeTab === 'mengingat'
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            )}
          >
            <Landmark size={15} />
            2. Mengingat (Dasar UUD 1945)
            <span className={cn("px-2 py-0.5 rounded-full text-[10px]", activeTab === 'mengingat' ? "bg-indigo-800 text-indigo-100" : "bg-slate-200 text-slate-700")}>
              10 Pasal
            </span>
          </button>

          <button
            onClick={() => setActiveTab('penjelasan')}
            className={cn(
              "px-4 py-2 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap",
              activeTab === 'penjelasan'
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            )}
          >
            <BookOpen size={15} />
            3. Penjelasan Umum
            <span className={cn("px-2 py-0.5 rounded-full text-[10px]", activeTab === 'penjelasan' ? "bg-indigo-800 text-indigo-100" : "bg-slate-200 text-slate-700")}>
              Doktrin
            </span>
          </button>

          <button
            onClick={() => setActiveTab('pdf')}
            className={cn(
              "px-4 py-2 rounded-xl text-xs font-bold transition-all flex items-center gap-2 whitespace-nowrap",
              activeTab === 'pdf'
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            )}
          >
            <FileText size={15} />
            4. Naskah Asli PDF (Halaman 1)
          </button>
        </div>

        {/* SEARCH INPUT */}
        {activeTab !== 'pdf' && (
          <div className="relative w-full md:w-72">
            <Search className="absolute left-3 top-2.5 text-slate-400" size={16} />
            <input
              type="text"
              placeholder="Cari landasan, pasal UUD, teks..."
              value={searchKeyword}
              onChange={(e) => setSearchKeyword(e.target.value)}
              className="w-full pl-9 pr-4 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white transition-all"
            />
            {searchKeyword && (
              <button
                onClick={() => setSearchKeyword('')}
                className="absolute right-3 top-2.5 text-xs text-slate-400 hover:text-slate-600"
              >
                ✕
              </button>
            )}
          </div>
        )}
      </div>

      {/* CONTENT: TAB 1 - MENIMBANG */}
      {activeTab === 'menimbang' && (
        <div className="space-y-4">
          <div className="bg-amber-50 border border-amber-200 rounded-2xl p-4 text-xs text-amber-900 flex items-start gap-3">
            <Info size={18} className="text-amber-600 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <span className="font-bold block text-amber-950">
                Pentingnya Konsideran Menimbang dalam UU 23/2014
              </span>
              <p className="leading-relaxed">
                Konsideran Menimbang memuat landasan filosofis, sosiologis, dan yuridis pembentukan undang-undang. Pada UU 23/2014, konsideran ini menegaskan transisi paradigma dari UU 32/2004 menuju otonomi daerah yang berfokus pada daya saing nasional, kepastian hubungan pusat-daerah, efisiensi tata kelola, dan mandat Pasal 18 ayat (7) UUD 1945.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4">
            {filteredMenimbang.map((item) => {
              const isExpanded = expandedMenimbang[item.huruf] ?? true;
              return (
                <div
                  key={item.huruf}
                  className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden hover:border-indigo-300 transition-all"
                >
                  {/* CARD HEADER */}
                  <div className="p-4 sm:p-5 bg-slate-50/70 border-b border-slate-100 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3">
                    <div className="flex items-center gap-3">
                      <span className="w-9 h-9 rounded-xl bg-indigo-600 text-white font-black text-sm flex items-center justify-center shadow-sm">
                        {item.huruf}
                      </span>
                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className={cn("px-2.5 py-0.5 rounded-md text-[11px] font-bold border", item.kategori_badge)}>
                            {item.kategori}
                          </span>
                          <span className="text-[11px] text-slate-500 font-medium">
                            • {item.fokus}
                          </span>
                        </div>
                        <h3 className="text-xs font-semibold text-slate-800 mt-1">
                          {item.esensi}
                        </h3>
                      </div>
                    </div>

                    <div className="flex items-center gap-2 self-end sm:self-center">
                      <button
                        onClick={() => handleCopyText(item.teks, `menimbang_${item.huruf}`)}
                        className={cn(
                          "px-3 py-1.5 rounded-lg text-xs font-semibold border transition-all flex items-center gap-1.5",
                          copiedId === `menimbang_${item.huruf}`
                            ? "bg-emerald-50 text-emerald-700 border-emerald-300"
                            : "bg-white hover:bg-slate-100 text-slate-700 border-slate-200"
                        )}
                      >
                        {copiedId === `menimbang_${item.huruf}` ? <Check size={14} /> : <Copy size={14} />}
                        {copiedId === `menimbang_${item.huruf}` ? "Tersalin" : "Salin Teks"}
                      </button>

                      <button
                        onClick={() => toggleMenimbangExpand(item.huruf)}
                        className="p-1.5 rounded-lg bg-white hover:bg-slate-100 text-slate-600 border border-slate-200"
                        title={isExpanded ? "Lipat Teks" : "Buka Teks"}
                      >
                        {isExpanded ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                      </button>
                    </div>
                  </div>

                  {/* CARD BODY (VERBATIM TEXT) */}
                  {isExpanded && (
                    <div className="p-5 sm:p-6 bg-white space-y-3">
                      <div className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                        Naskah Asli Verbatim:
                      </div>
                      <div className="p-4 bg-slate-50 rounded-xl border border-slate-200 text-slate-800 font-serif text-sm sm:text-base leading-relaxed">
                        {item.teks}
                      </div>

                      <div className="flex items-center justify-between text-[11px] text-slate-500 pt-2 border-t border-slate-100">
                        <span>Status: <strong className="text-emerald-700 font-semibold">Otentik BPK RI</strong> (Lembaran Negara 2014 No. 244)</span>
                        <span>Huruf {item.huruf.toUpperCase()} Menimbang UU 23/2014</span>
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* CONTENT: TAB 2 - MENGINGAT */}
      {activeTab === 'mengingat' && (
        <div className="space-y-6">
          {/* VERBATIM TEKS MENGINGAT */}
          <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-4">
            <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 pb-4 border-b border-slate-100">
              <div className="flex items-center gap-3">
                <span className="p-2.5 bg-indigo-50 text-indigo-700 rounded-xl">
                  <Landmark size={22} />
                </span>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">
                    Naskah Otentik Konsideran Mengingat
                  </h3>
                  <p className="text-xs text-slate-500">
                    Klausul Yuridis Pembentukan & Penegasan Persetujuan Bersama DPR RI dan Presiden RI
                  </p>
                </div>
              </div>

              <button
                onClick={() => handleCopyText(data?.mengingat?.teks_asli || '', 'mengingat_raw')}
                className={cn(
                  "px-3.5 py-1.5 rounded-lg text-xs font-semibold border transition-all flex items-center gap-1.5",
                  copiedId === 'mengingat_raw'
                    ? "bg-emerald-50 text-emerald-700 border-emerald-300"
                    : "bg-white hover:bg-slate-100 text-slate-700 border-slate-200"
                )}
              >
                {copiedId === 'mengingat_raw' ? <Check size={14} /> : <Copy size={14} />}
                {copiedId === 'mengingat_raw' ? "Tersalin" : "Salin Teks Mengingat"}
              </button>
            </div>

            <div className="p-5 bg-slate-50 rounded-xl border border-slate-200 text-slate-800 font-serif text-sm sm:text-base leading-relaxed">
              <strong className="text-indigo-900">Mengingat: </strong>
              {data?.mengingat?.teks_asli}
            </div>

            {/* KLAUSA MEMUTUSKAN */}
            <div className="p-4 bg-indigo-50/60 rounded-xl border border-indigo-100 text-indigo-950 text-xs sm:text-sm leading-relaxed">
              <span className="font-bold block text-indigo-900 mb-1">
                Klausul Pengesahan & Penetapan (MEMUTUSKAN):
              </span>
              {data?.mengingat?.klausa_persetujuan}
            </div>
          </div>

          {/* GRID RUJUKAN 10 PASAL UUD 1945 */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <ShieldCheck size={18} className="text-indigo-600" />
                  Peta 10 Pasal Rujukan Konstitusi UUD NRI 1945
                </h3>
                <p className="text-xs text-slate-500">
                  Daftar pasal-pasal konstitusi yang menjadi batu uji dan sumber kewenangan UU Pemerintahan Daerah
                </p>
              </div>
              <span className="text-xs font-bold text-indigo-600 bg-indigo-50 px-3 py-1 rounded-full border border-indigo-200">
                10 Ketentuan Konstitusi
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {filteredUud.map((uud, idx) => (
                <div
                  key={idx}
                  onClick={() => setSelectedUudPasal(selectedUudPasal === uud.pasal ? null : uud.pasal)}
                  className={cn(
                    "p-4 rounded-2xl border transition-all cursor-pointer",
                    selectedUudPasal === uud.pasal
                      ? "bg-indigo-50/50 border-indigo-400 ring-2 ring-indigo-500/20 shadow-md"
                      : "bg-white border-slate-200 hover:border-indigo-300 shadow-sm"
                  )}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="w-7 h-7 rounded-lg bg-indigo-100 text-indigo-800 font-bold text-xs flex items-center justify-center">
                        {idx + 1}
                      </span>
                      <h4 className="text-xs font-bold text-slate-900">
                        {uud.pasal}
                      </h4>
                    </div>
                    <span className="text-[10px] text-slate-400 bg-slate-100 px-2 py-0.5 rounded">
                      UUD NRI 1945
                    </span>
                  </div>

                  <p className="mt-2.5 text-xs text-slate-700 font-medium leading-relaxed">
                    {uud.substansi}
                  </p>

                  <div className="mt-3 pt-2.5 border-t border-slate-100 text-[11px] text-slate-500 flex items-start gap-1.5">
                    <ArrowRight size={13} className="text-indigo-600 shrink-0 mt-0.5" />
                    <span><strong className="text-slate-700">Implikasi Yuridis:</strong> {uud.implikasi}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* CONTENT: TAB 3 - PENJELASAN UMUM */}
      {activeTab === 'penjelasan' && (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6 space-y-6">
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 pb-4 border-b border-slate-100">
            <div className="flex items-center gap-3">
              <span className="p-2.5 bg-blue-50 text-blue-700 rounded-xl">
                <BookOpen size={22} />
              </span>
              <div>
                <h3 className="text-sm font-bold text-slate-900">
                  Penjelasan Umum UU Nomor 23 Tahun 2014
                </h3>
                <p className="text-xs text-slate-500">
                  Doktrin Resmi Penyelenggaraan Pemerintahan Daerah & Pembagian Kewenangan Konkuren
                </p>
              </div>
            </div>

            <button
              onClick={() => handleCopyText(data?.penjelasan_umum.teks_lengkap || '', 'penjelasan_full')}
              className={cn(
                "px-3.5 py-1.5 rounded-lg text-xs font-semibold border transition-all flex items-center gap-1.5",
                copiedId === 'penjelasan_full'
                  ? "bg-emerald-50 text-emerald-700 border-emerald-300"
                  : "bg-white hover:bg-slate-100 text-slate-700 border-slate-200"
              )}
            >
              {copiedId === 'penjelasan_full' ? <Check size={14} /> : <Copy size={14} />}
              {copiedId === 'penjelasan_full' ? "Tersalin" : "Salin Seluruh Penjelasan"}
            </button>
          </div>

          {/* READER VIEW */}
          <div className="prose max-w-none text-slate-800 text-xs sm:text-sm font-serif leading-relaxed whitespace-pre-line bg-slate-50/70 p-6 rounded-2xl border border-slate-200 max-h-[650px] overflow-y-auto">
            {data?.penjelasan_umum.teks_lengkap || "Memuat teks penjelasan umum..."}
          </div>

          <div className="flex items-center justify-between text-xs text-slate-500 pt-2 border-t border-slate-100">
            <span>Total Karakter Doktrin: <strong className="text-slate-800 font-semibold">{data?.penjelasan_umum.total_karakter?.toLocaleString('id-ID')} karakter</strong></span>
            <span>Tambahan Lembaran Negara Republik Indonesia Nomor 5587</span>
          </div>
        </div>
      )}

      {/* CONTENT: TAB 4 - NASKAH ASLI PDF */}
      {activeTab === 'pdf' && (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <FileCheck className="text-indigo-600" size={20} />
              <h3 className="text-sm font-bold text-slate-900">
                Naskah Asli PDF Lembaran Negara Tahun 2014 Nomor 244
              </h3>
            </div>
            <span className="text-xs text-slate-500">Halaman 1 - Pembukaan & Konsideran</span>
          </div>
          <div className="h-[750px] w-full rounded-xl overflow-hidden border border-slate-200">
            <PdfInteractiveViewer
              pdfUrl="/api/uu23/pdf/stream"
              tocMap={null}
            />
          </div>
        </div>
      )}
    </div>
  );
}
