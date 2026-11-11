import React, { useState, useEffect, useRef, useCallback } from 'react';
import * as pdfjsLib from 'pdfjs-dist';
import { 
  Search, ZoomIn, ZoomOut, RotateCw, Crop, MousePointer, 
  ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, 
  Download, Copy, Check, ExternalLink, Bookmark, Layers, 
  Maximize2, X, Sparkles, FileText, ArrowUpDown, RefreshCw, Scissors, Highlighter,
  PanelLeftClose, PanelLeftOpen, Minimize2
} from 'lucide-react';
import { toast } from 'sonner';
import { cn } from '../../lib/utils';
import { PdfTocMap, PdfTocBab, PdfTocPasal, PdfTocLampiran } from '../../pages/evaluasi-uu23/types';

// Set worker source
if (typeof window !== 'undefined') {
  pdfjsLib.GlobalWorkerOptions.workerSrc = `https://cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjsLib.version || '4.10.38'}/pdf.worker.min.mjs`;
}

interface TextHighlightBox {
  left: number;
  top: number;
  width: number;
  height: number;
  text?: string;
  isCurrent?: boolean;
}

interface PdfInteractiveViewerProps {
  pdfUrl: string;
  tocMap: PdfTocMap | null;
  onToggleAuxiliary?: () => void;
  showAuxiliary?: boolean;
  isAppSidebarCollapsed?: boolean;
  onToggleAppSidebar?: () => void;
}

type ToolMode = 'select' | 'crop';

export const PdfInteractiveViewer: React.FC<PdfInteractiveViewerProps> = ({
  pdfUrl,
  tocMap,
  onToggleAuxiliary,
  showAuxiliary = false,
  isAppSidebarCollapsed,
  onToggleAppSidebar
}) => {
  const [pdfDoc, setPdfDoc] = useState<pdfjsLib.PDFDocumentProxy | null>(null);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [totalPages, setTotalPages] = useState<number>(460);
  const [scale, setScale] = useState<number>(1.25);
  const [rotation, setRotation] = useState<number>(0);
  const [toolMode, setToolMode] = useState<ToolMode>('select');
  const [loading, setLoading] = useState<boolean>(true);
  const [showToc, setShowToc] = useState<boolean>(true);
  const [activeTocTab, setActiveTocTab] = useState<'batang_tubuh' | 'penjelasan' | 'lampiran'>('batang_tubuh');
  const [isLegaMode, setIsLegaMode] = useState<boolean>(false);
  const [isLandscape, setIsLandscape] = useState<boolean>(false);
  
  // Search state
  const [searchTerm, setSearchTerm] = useState<string>('');
  const [searchResults, setSearchResults] = useState<number[]>([]);
  const [currentSearchIdx, setCurrentSearchIdx] = useState<number>(-1);
  const [isSearching, setIsSearching] = useState<boolean>(false);
  const [pasalSearchQuery, setPasalSearchQuery] = useState<string>('');
  const [pageHighlights, setPageHighlights] = useState<TextHighlightBox[]>([]);

  // Crop / Snippet state
  const [isCropping, setIsCropping] = useState<boolean>(false);
  const [cropStart, setCropStart] = useState<{ x: number; y: number } | null>(null);
  const [cropRect, setCropRect] = useState<{ x: number; y: number; w: number; h: number } | null>(null);
  const [cropPreviewUrl, setCropPreviewUrl] = useState<string | null>(null);

  // Citation selection
  const [selectedText, setSelectedText] = useState<string>('');
  const [selectionPos, setSelectionPos] = useState<{ x: number; y: number } | null>(null);

  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const renderTaskRef = useRef<any>(null);

  // Load PDF Document
  useEffect(() => {
    let isMounted = true;
    setLoading(true);

    const loadPdf = async () => {
      try {
        const loadingTask = pdfjsLib.getDocument({
          url: pdfUrl,
          cMapUrl: `https://cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjsLib.version || '4.10.38'}/cmaps/`,
          cMapPacked: true,
        });
        const doc = await loadingTask.promise;
        if (isMounted) {
          setPdfDoc(doc);
          setTotalPages(doc.numPages);
          setLoading(false);
        }
      } catch (err: any) {
        console.error("Gagal memuat file PDF:", err);
        if (isMounted) {
          toast.error("Gagal memuat naskah PDF otentik.");
          setLoading(false);
        }
      }
    };

    loadPdf();
    return () => {
      isMounted = false;
    };
  }, [pdfUrl]);

  // Compute text highlights on current page for search query
  const updatePageHighlights = useCallback(async (pageNumber: number, query: string, doc: pdfjsLib.PDFDocumentProxy | null) => {
    if (!doc || !query.trim()) {
      setPageHighlights([]);
      return;
    }

    try {
      const page = await doc.getPage(pageNumber);
      const viewport = page.getViewport({ scale, rotation });
      const textContent = await page.getTextContent();
      const q = query.toLowerCase();
      const highlights: TextHighlightBox[] = [];

      for (const item of textContent.items as any[]) {
        if (!item.str) continue;
        const str = item.str;
        const strLower = str.toLowerCase();
        let matchIdx = strLower.indexOf(q);

        while (matchIdx !== -1) {
          const totalChars = str.length || 1;
          const fontWidth = item.width || 0;
          const fontHeight = Math.hypot(item.transform[2], item.transform[3]) || Math.abs(item.transform[3]) || 12;
          const charWidth = fontWidth / totalChars;

          const startX = item.transform[4] + (matchIdx * charWidth);
          const matchWidth = Math.max(charWidth * q.length, 6);
          const startY = item.transform[5];

          // Convert PDF coordinates [x1, y1, x2, y2] to Viewport pixel coordinates
          const [x1, y1, x2, y2] = viewport.convertToViewportRectangle([
            startX,
            startY,
            startX + matchWidth,
            startY + fontHeight
          ]);

          const left = Math.min(x1, x2);
          const top = Math.min(y1, y2);
          const width = Math.abs(x2 - x1);
          const height = Math.abs(y2 - y1);

          highlights.push({
            left,
            top,
            width,
            height,
            text: str.substr(matchIdx, q.length)
          });

          matchIdx = strLower.indexOf(q, matchIdx + q.length);
        }
      }

      setPageHighlights(highlights);
    } catch (err) {
      console.error("Gagal menghitung posisi highlight:", err);
    }
  }, [scale, rotation]);

  // Render Page on Canvas
  const renderPage = useCallback(async (pageNumber: number) => {
    if (!pdfDoc || !canvasRef.current) return;

    try {
      if (renderTaskRef.current) {
        renderTaskRef.current.cancel();
      }

      const page = await pdfDoc.getPage(pageNumber);
      const canvas = canvasRef.current;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;

      const viewport = page.getViewport({ scale, rotation });
      const pixelRatio = window.devicePixelRatio || 1;

      // Detect landscape orientation (e.g. Lampiran 32 Urusan hal 314-460 or width > height)
      const pageIsLandscape = viewport.width > viewport.height || (pageNumber >= 314 && pageNumber <= 460);
      setIsLandscape(pageIsLandscape);

      canvas.width = Math.floor(viewport.width * pixelRatio);
      canvas.height = Math.floor(viewport.height * pixelRatio);
      canvas.style.width = `${Math.floor(viewport.width)}px`;
      canvas.style.height = `${Math.floor(viewport.height)}px`;

      ctx.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);

      const renderContext = {
        canvasContext: ctx,
        viewport: viewport,
        canvas: canvas,
      };

      const renderTask = page.render(renderContext);
      renderTaskRef.current = renderTask;
      await renderTask.promise;

      // Update text highlights for the rendered page
      if (searchTerm.trim()) {
        updatePageHighlights(pageNumber, searchTerm, pdfDoc);
      } else {
        setPageHighlights([]);
      }
    } catch (err: any) {
      if (err?.name !== 'RenderingCancelledException') {
        console.error("Render error:", err);
      }
    }
  }, [pdfDoc, scale, rotation, searchTerm, updatePageHighlights]);

  useEffect(() => {
    renderPage(currentPage);
  }, [currentPage, renderPage]);

  // Fit PDF Page width to the container viewport
  const fitToWidth = useCallback(async () => {
    if (!pdfDoc || !containerRef.current) return;
    try {
      const page = await pdfDoc.getPage(currentPage);
      const baseViewport = page.getViewport({ scale: 1, rotation });
      const containerWidth = containerRef.current.clientWidth;
      const availableWidth = Math.max(300, containerWidth - 48);
      const targetScale = Math.min(2.5, Math.max(0.4, availableWidth / baseViewport.width));
      setScale(parseFloat(targetScale.toFixed(2)));
      toast.info(`Tampilan disesuaikan dengan lebar kontainer (${Math.round(targetScale * 100)}%)`);
    } catch (err) {
      console.error("Fit width error:", err);
    }
  }, [pdfDoc, currentPage, rotation]);

  const toggleLegaMode = () => {
    if (!isLegaMode) {
      if (!isAppSidebarCollapsed && onToggleAppSidebar) {
        onToggleAppSidebar();
      }
      setShowToc(false);
      setIsLegaMode(true);
      setTimeout(() => {
        fitToWidth();
      }, 200);
      toast.success("Mode Space Lega aktif: Panel samping disembunyikan untuk tampilan maksimal.");
    } else {
      setShowToc(true);
      setIsLegaMode(false);
      if (isAppSidebarCollapsed && onToggleAppSidebar) {
        onToggleAppSidebar();
      }
      toast.info("Mode standar dipulihkan.");
    }
  };

  // Page Jump handler
  const goToPage = (p: number) => {
    const pageNum = Math.max(1, Math.min(p, totalPages));
    setCurrentPage(pageNum);
    setCropRect(null);
    setCropPreviewUrl(null);
    setSelectedText('');
    setSelectionPos(null);
  };

  // Full-text search across PDF pages
  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!pdfDoc || !searchTerm.trim()) {
      setSearchResults([]);
      setCurrentSearchIdx(-1);
      setPageHighlights([]);
      return;
    }

    setIsSearching(true);
    const query = searchTerm.toLowerCase();
    const matches: number[] = [];

    try {
      for (let i = 1; i <= pdfDoc.numPages; i++) {
        const page = await pdfDoc.getPage(i);
        const textContent = await page.getTextContent();
        const pageText = textContent.items.map((item: any) => item.str).join(' ').toLowerCase();
        if (pageText.includes(query)) {
          matches.push(i);
        }
      }

      setSearchResults(matches);
      if (matches.length > 0) {
        setCurrentSearchIdx(0);
        goToPage(matches[0]);
        updatePageHighlights(matches[0], searchTerm, pdfDoc);
        toast.success(`Ditemukan ${matches.length} halaman yang memuat "${searchTerm}" (Highlight Aktif)`);
      } else {
        setCurrentSearchIdx(-1);
        setPageHighlights([]);
        toast.info(`Kata kunci "${searchTerm}" tidak ditemukan.`);
      }
    } catch (err) {
      console.error("Search error:", err);
      toast.error("Gagal melakukan pencarian teks.");
    } finally {
      setIsSearching(false);
    }
  };

  const nextSearchResult = () => {
    if (searchResults.length === 0) return;
    const nextIdx = (currentSearchIdx + 1) % searchResults.length;
    setCurrentSearchIdx(nextIdx);
    goToPage(searchResults[nextIdx]);
    updatePageHighlights(searchResults[nextIdx], searchTerm, pdfDoc);
  };

  const prevSearchResult = () => {
    if (searchResults.length === 0) return;
    const prevIdx = (currentSearchIdx - 1 + searchResults.length) % searchResults.length;
    setCurrentSearchIdx(prevIdx);
    goToPage(searchResults[prevIdx]);
    updatePageHighlights(searchResults[prevIdx], searchTerm, pdfDoc);
  };

  const clearSearch = () => {
    setSearchTerm('');
    setSearchResults([]);
    setCurrentSearchIdx(-1);
    setPageHighlights([]);
  };

  // Crop / Snippet tool interactions
  const handleMouseDown = (e: React.MouseEvent<HTMLDivElement>) => {
    if (toolMode !== 'crop' || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    setIsCropping(true);
    setCropStart({ x, y });
    setCropRect({ x, y, w: 0, h: 0 });
    setCropPreviewUrl(null);
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!isCropping || !cropStart || !canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    const currentX = Math.max(0, Math.min(e.clientX - rect.left, rect.width));
    const currentY = Math.max(0, Math.min(e.clientY - rect.top, rect.height));

    const x = Math.min(cropStart.x, currentX);
    const y = Math.min(cropStart.y, currentY);
    const w = Math.abs(currentX - cropStart.x);
    const h = Math.abs(currentY - cropStart.y);

    setCropRect({ x, y, w, h });
  };

  const handleMouseUp = () => {
    if (!isCropping || !cropRect || !canvasRef.current) return;
    setIsCropping(false);

    if (cropRect.w > 20 && cropRect.h > 20) {
      generateCropSnippet(cropRect);
    }
  };

  const generateCropSnippet = (rect: { x: number; y: number; w: number; h: number }) => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const pixelRatio = window.devicePixelRatio || 1;
    const cropCanvas = document.createElement('canvas');
    cropCanvas.width = rect.w * pixelRatio;
    cropCanvas.height = rect.h * pixelRatio;

    const ctx = cropCanvas.getContext('2d');
    if (!ctx) return;

    ctx.drawImage(
      canvas,
      rect.x * pixelRatio,
      rect.y * pixelRatio,
      rect.w * pixelRatio,
      rect.h * pixelRatio,
      0,
      0,
      cropCanvas.width,
      cropCanvas.height
    );

    const dataUrl = cropCanvas.toDataURL('image/png');
    setCropPreviewUrl(dataUrl);
  };

  const copyCropToClipboard = async () => {
    if (!cropPreviewUrl) return;
    try {
      const res = await fetch(cropPreviewUrl);
      const blob = await res.blob();
      await navigator.clipboard.write([
        new ClipboardItem({ 'image/png': blob })
      ]);
      toast.success("Cuplikan gambar PDF berhasil disalin ke clipboard!");
    } catch (err) {
      console.error("Gagal menyalin gambar:", err);
      toast.error("Gagal menyalin gambar otomatis ke clipboard.");
    }
  };

  const downloadCropImage = () => {
    if (!cropPreviewUrl) return;
    const a = document.createElement('a');
    a.href = cropPreviewUrl;
    a.download = `UU23_2014_Snippet_Hal_${currentPage}_${Date.now()}.png`;
    a.click();
    toast.success("Cuplikan gambar berhasil diunduh.");
  };

  // Text Selection and Verbatim Citation
  const handleMouseUpSelection = () => {
    if (toolMode !== 'select') return;
    const selection = window.getSelection();
    const text = selection ? selection.toString().trim() : '';

    if (text.length > 3) {
      setSelectedText(text);
      const range = selection?.getRangeAt(0);
      const rect = range?.getBoundingClientRect();
      if (rect) {
        setSelectionPos({
          x: rect.left + rect.width / 2,
          y: rect.top - 10
        });
      }
    } else {
      setSelectedText('');
      setSelectionPos(null);
    }
  };

  const copyCitation = () => {
    if (!selectedText) return;
    const citation = `Kutipan Naskah Otentik UU No. 23 Tahun 2014 tentang Pemerintahan Daerah\n(LNRI Tahun 2014 No. 244 / TLNRI No. 5587 - Halaman ${currentPage}):\n\n"${selectedText}"`;
    navigator.clipboard.writeText(citation);
    toast.success("Kutipan resmi berhasil disalin beserta sitasi!");
    setSelectedText('');
    setSelectionPos(null);
  };

  // Filter TOC lists
  const filteredPasalList = (tocMap?.pasal_list || []).filter(p => {
    if (!pasalSearchQuery.trim()) return true;
    const q = pasalSearchQuery.toLowerCase();
    return String(p.nomor).includes(q) || p.label.toLowerCase().includes(q);
  });

  return (
    <div className="flex flex-col h-[calc(100vh-140px)] min-h-[680px] bg-slate-900 rounded-3xl border border-slate-700/60 overflow-hidden shadow-2xl relative select-none">
      {/* TOP CONTROL TOOLBAR */}
      <div className="bg-slate-950/90 backdrop-blur-md border-b border-slate-800 px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-white z-20 shrink-0">
        
        {/* Left: Sidebar Toggle, App Sidebar Toggle & Page Navigation */}
        <div className="flex items-center gap-2 flex-wrap">
          {/* TOC Panel Toggle (Hide/Expand) */}
          <button
            onClick={() => setShowToc(!showToc)}
            className={cn(
              "px-3 py-1.5 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 border",
              showToc 
                ? "bg-blue-600/30 text-blue-300 border-blue-500/40" 
                : "bg-blue-600 text-white border-blue-400 shadow-sm"
            )}
            title={showToc ? "Sembunyikan Panel Kiri (Hide) - Ruang Lebih Lega" : "Perluas / Buka Panel Navigasi & 32 Urusan (Expand)"}
          >
            {showToc ? <PanelLeftClose size={14} /> : <PanelLeftOpen size={14} />}
            <span className="hidden sm:inline">{showToc ? "Sembunyikan Panel" : "Buka Navigasi (TOC)"}</span>
          </button>

          {/* App Sidebar Toggle if provided */}
          {onToggleAppSidebar && (
            <button
              onClick={onToggleAppSidebar}
              className={cn(
                "px-2.5 py-1.5 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 border",
                isAppSidebarCollapsed
                  ? "bg-indigo-600/30 text-indigo-300 border-indigo-500/40"
                  : "bg-slate-800 hover:bg-slate-700 text-slate-300 border-slate-700"
              )}
              title={isAppSidebarCollapsed ? "Perluas Sidebar Utama Dashboard" : "Sembunyikan Sidebar Utama Dashboard (Maksimalkan Space Lanskap)"}
            >
              {isAppSidebarCollapsed ? <PanelLeftOpen size={14} /> : <PanelLeftClose size={14} />}
              <span className="hidden lg:inline">{isAppSidebarCollapsed ? "Sidebar Utama" : "Sembunyikan Sidebar"}</span>
            </button>
          )}

          {/* Mode Space Lega (Lanskap 32 Urusan) */}
          <button
            onClick={toggleLegaMode}
            className={cn(
              "px-2.5 py-1.5 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 border",
              isLegaMode
                ? "bg-gradient-to-r from-amber-600 to-amber-700 text-white border-amber-400 shadow-md animate-pulse"
                : "bg-slate-800 hover:bg-slate-700 text-amber-300 border-amber-500/30"
            )}
            title="Mode Space Lega: Sembunyikan panel samping & maksimalkan ruang baca lanskap 32 urusan"
          >
            <Sparkles size={13} className={isLegaMode ? "text-white" : "text-amber-400"} />
            <span className="hidden md:inline">{isLegaMode ? "Keluar Mode Lega" : "Mode Space Lega"}</span>
          </button>

          {/* 32 Urusan Landscape Indicator Badge */}
          {(isLandscape || (currentPage >= 314 && currentPage <= 460)) && (
            <div className="hidden xl:flex items-center gap-1 px-2.5 py-1 bg-amber-500/15 border border-amber-500/30 rounded-xl text-amber-300 text-[10px] font-bold">
              <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
              <span>32 Urusan (Lanskap)</span>
            </div>
          )}

          <div className="h-5 w-px bg-slate-800 mx-1 hidden sm:block" />

          <div className="flex items-center gap-1 bg-slate-900 border border-slate-800 rounded-xl p-0.5">
            <button
              onClick={() => goToPage(1)}
              disabled={currentPage <= 1}
              className="p-1.5 hover:bg-slate-800 disabled:opacity-30 rounded-lg text-slate-300"
              title="Halaman Pertama"
            >
              <ChevronsLeft size={16} />
            </button>
            <button
              onClick={() => goToPage(currentPage - 1)}
              disabled={currentPage <= 1}
              className="p-1.5 hover:bg-slate-800 disabled:opacity-30 rounded-lg text-slate-300"
              title="Halaman Sebelumnya"
            >
              <ChevronLeft size={16} />
            </button>

            <div className="flex items-center px-2 text-xs font-mono font-bold text-slate-200 gap-1">
              <input
                type="number"
                min={1}
                max={totalPages}
                value={currentPage}
                onChange={(e) => goToPage(parseInt(e.target.value) || 1)}
                className="w-12 bg-slate-800 border border-slate-700 rounded px-1.5 py-0.5 text-center text-white focus:outline-blue-500 font-bold"
              />
              <span className="text-slate-400">/ {totalPages}</span>
            </div>

            <button
              onClick={() => goToPage(currentPage + 1)}
              disabled={currentPage >= totalPages}
              className="p-1.5 hover:bg-slate-800 disabled:opacity-30 rounded-lg text-slate-300"
              title="Halaman Berikutnya"
            >
              <ChevronRight size={16} />
            </button>
            <button
              onClick={() => goToPage(totalPages)}
              disabled={currentPage >= totalPages}
              className="p-1.5 hover:bg-slate-800 disabled:opacity-30 rounded-lg text-slate-300"
              title="Halaman Terakhir"
            >
              <ChevronsRight size={16} />
            </button>
          </div>
        </div>

        {/* Center: Search in PDF with Realtime Highlighting */}
        <form onSubmit={handleSearch} className="flex items-center gap-1.5 flex-1 max-w-xs sm:max-w-sm">
          <div className="relative w-full">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              placeholder="Cari & sorot teks di PDF..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full bg-slate-900 border border-slate-700/80 rounded-xl pl-8 pr-20 py-1.5 text-xs text-white placeholder-slate-500 focus:outline-blue-500"
            />
            {searchTerm && (
              <div className="absolute right-2 top-1/2 -translate-y-1/2 flex items-center gap-1">
                {searchResults.length > 0 && (
                  <span className="text-[10px] font-mono text-emerald-400 font-bold bg-emerald-950/80 px-1.5 py-0.5 rounded border border-emerald-500/40">
                    {currentSearchIdx + 1}/{searchResults.length}
                  </span>
                )}
                <button
                  type="button"
                  onClick={clearSearch}
                  className="p-0.5 text-slate-400 hover:text-white rounded"
                  title="Hapus Pencarian & Sorotan"
                >
                  <X size={13} />
                </button>
              </div>
            )}
          </div>
          {searchResults.length > 0 && (
            <div className="flex items-center gap-0.5 bg-slate-900 border border-slate-800 rounded-xl p-0.5">
              <button
                type="button"
                onClick={prevSearchResult}
                className="p-1 hover:bg-slate-800 rounded text-slate-300"
                title="Hasil Sebelumnya"
              >
                <ChevronLeft size={14} />
              </button>
              <button
                type="button"
                onClick={nextSearchResult}
                className="p-1 hover:bg-slate-800 rounded text-slate-300"
                title="Hasil Berikutnya"
              >
                <ChevronRight size={14} />
              </button>
            </div>
          )}
        </form>

        {/* Right: Tools, Zoom, Rotate, Crop & Auxiliary */}
        <div className="flex items-center gap-2">
          {/* Tool Modes */}
          <div className="flex items-center bg-slate-900 border border-slate-800 rounded-xl p-0.5">
            <button
              onClick={() => { setToolMode('select'); setCropRect(null); setCropPreviewUrl(null); }}
              className={cn(
                "px-2.5 py-1.5 rounded-lg text-xs font-semibold transition-all flex items-center gap-1",
                toolMode === 'select' ? "bg-blue-600 text-white shadow-sm" : "text-slate-400 hover:text-white"
              )}
              title="Mode Seleksi Teks & Salin"
            >
              <MousePointer size={13} />
              <span className="hidden md:inline">Seleksi</span>
            </button>
            <button
              onClick={() => { setToolMode('crop'); setSelectedText(''); }}
              className={cn(
                "px-2.5 py-1.5 rounded-lg text-xs font-semibold transition-all flex items-center gap-1",
                toolMode === 'crop' ? "bg-amber-600 text-white shadow-sm" : "text-slate-400 hover:text-white"
              )}
              title="Mode Potong Gambar (Crop Snippet)"
            >
              <Scissors size={13} />
              <span className="hidden md:inline">Potong (Crop)</span>
            </button>
          </div>

          <div className="h-5 w-px bg-slate-800 mx-1 hidden md:block" />

          {/* Zoom & Rotation */}
          <div className="flex items-center gap-1 bg-slate-900 border border-slate-800 rounded-xl p-0.5">
            <button
              onClick={() => setScale(s => Math.max(0.6, s - 0.15))}
              className="p-1.5 hover:bg-slate-800 rounded-lg text-slate-300"
              title="Perkecil (Zoom Out)"
            >
              <ZoomOut size={15} />
            </button>
            <span className="px-1.5 text-[11px] font-mono text-slate-300 font-bold min-w-[42px] text-center">
              {Math.round(scale * 100)}%
            </span>
            <button
              onClick={() => setScale(s => Math.min(2.5, s + 0.15))}
              className="p-1.5 hover:bg-slate-800 rounded-lg text-slate-300"
              title="Perbesar (Zoom In)"
            >
              <ZoomIn size={15} />
            </button>
            <button
              onClick={() => setRotation(r => (r + 90) % 360)}
              className="p-1.5 hover:bg-slate-800 rounded-lg text-slate-300"
              title="Putar Halaman (Rotate)"
            >
              <RotateCw size={15} />
            </button>
            <button
              onClick={fitToWidth}
              className="px-2 py-1 hover:bg-slate-800 rounded-lg text-amber-300 hover:text-amber-200 transition-colors flex items-center gap-1 text-[11px] font-semibold"
              title="Paskan dengan Lebar Layar (Fit to Width) - Sangat Optimal untuk Format Lanskap 32 Urusan"
            >
              <Maximize2 size={13} />
              <span className="hidden xl:inline">Paskan Lebar</span>
            </button>
          </div>

          {/* Auxiliary Data Toggle */}
          {onToggleAuxiliary && (
            <button
              onClick={onToggleAuxiliary}
              className={cn(
                "px-3 py-1.5 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 border",
                showAuxiliary
                  ? "bg-purple-600 text-white border-purple-500 shadow-sm"
                  : "bg-slate-800 hover:bg-slate-700 text-slate-300 border-slate-700"
              )}
              title="Buka Lapisan Data JSON / SQL Terstruktur"
            >
              <Layers size={14} />
              <span className="hidden lg:inline">Lapisan Data</span>
            </button>
          )}

          {/* Download Original PDF */}
          <a
            href={pdfUrl}
            download="UU_Nomor_23_Tahun_2014_BPK_RI.pdf"
            className="p-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl border border-slate-700 transition-all"
            title="Unduh PDF Resmi Asli BPK RI (460 Halaman)"
          >
            <Download size={15} />
          </a>
        </div>
      </div>

      {/* MAIN WORKSPACE: SIDEBAR + PDF CANVAS */}
      <div className="flex-1 flex overflow-hidden relative">
        
        {/* SMART STRUCTURAL TOC SIDEBAR */}
        {showToc && (
          <aside className="w-72 sm:w-80 bg-slate-950/95 border-r border-slate-800 flex flex-col shrink-0 z-10 transition-all animate-fadeIn relative">
            {/* Aside Header with Title and explicit Hide / Collapse Button */}
            <div className="flex items-center justify-between px-3.5 py-2.5 border-b border-slate-800 bg-slate-900/90 shrink-0">
              <div className="flex items-center gap-2 text-xs font-bold text-slate-200">
                <Bookmark size={15} className="text-blue-400" />
                <span>Navigasi & 32 Urusan</span>
              </div>
              <button
                onClick={() => setShowToc(false)}
                className="p-1 rounded-lg bg-slate-800/80 hover:bg-slate-700 text-slate-400 hover:text-white transition-all flex items-center gap-1 text-[11px] font-semibold cursor-pointer"
                title="Sembunyikan Panel Kiri (Hide) - Space Lebih Lega"
              >
                <PanelLeftClose size={15} />
                <span className="text-[10px]">Tutup</span>
              </button>
            </div>

            {/* Tabs */}
            <div className="flex border-b border-slate-800 p-2 gap-1 bg-slate-900/60">
              <button
                onClick={() => setActiveTocTab('batang_tubuh')}
                className={cn(
                  "flex-1 py-1.5 px-2 rounded-lg text-[11px] font-bold transition-all text-center",
                  activeTocTab === 'batang_tubuh'
                    ? "bg-blue-600 text-white shadow-xs"
                    : "text-slate-400 hover:text-white"
                )}
              >
                Batang Tubuh
              </button>
              <button
                onClick={() => setActiveTocTab('penjelasan')}
                className={cn(
                  "flex-1 py-1.5 px-2 rounded-lg text-[11px] font-bold transition-all text-center",
                  activeTocTab === 'penjelasan'
                    ? "bg-blue-600 text-white shadow-xs"
                    : "text-slate-400 hover:text-white"
                )}
              >
                Penjelasan
              </button>
              <button
                onClick={() => setActiveTocTab('lampiran')}
                className={cn(
                  "flex-1 py-1.5 px-2 rounded-lg text-[11px] font-bold transition-all text-center",
                  activeTocTab === 'lampiran'
                    ? "bg-blue-600 text-white shadow-xs"
                    : "text-slate-400 hover:text-white"
                )}
              >
                32 Bidang
              </button>
            </div>

            {/* Quick Pasal Search in Sidebar */}
            {activeTocTab === 'batang_tubuh' && (
              <div className="p-2.5 border-b border-slate-800 bg-slate-900/40">
                <input
                  type="text"
                  placeholder="Lompat ke nomor pasal (misal: 12)..."
                  value={pasalSearchQuery}
                  onChange={(e) => setPasalSearchQuery(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1 text-xs text-white placeholder-slate-500 focus:outline-blue-500"
                />
              </div>
            )}

            {/* TOC Items Scrollable */}
            <div className="flex-1 overflow-y-auto p-3 space-y-2 text-xs divide-y divide-slate-800/40">
              {activeTocTab === 'batang_tubuh' && (
                <div className="space-y-3">
                  {/* Quick Segment Jump */}
                  <div className="grid grid-cols-2 gap-1.5 pb-2">
                    <button
                      onClick={() => goToPage(1)}
                      className="px-2 py-1.5 bg-slate-900 hover:bg-slate-800 rounded-lg border border-slate-800 text-left text-slate-300 font-semibold text-[11px]"
                    >
                      📜 Konsiderans (Hal 1)
                    </button>
                    <button
                      onClick={() => goToPage(212)}
                      className="px-2 py-1.5 bg-slate-900 hover:bg-slate-800 rounded-lg border border-slate-800 text-left text-slate-300 font-semibold text-[11px]"
                    >
                      ✍️ Pengesahan (Hal 212)
                    </button>
                  </div>

                  {/* List of BAB & Pasals */}
                  {tocMap?.bab_list.map((bab, idx) => (
                    <div key={idx} className="pt-2">
                      <button
                        onClick={() => goToPage(bab.page)}
                        className={cn(
                          "w-full text-left p-2 rounded-xl transition-all flex items-start justify-between gap-2",
                          currentPage === bab.page
                            ? "bg-blue-600/30 text-blue-300 border border-blue-500/40 font-bold"
                            : "bg-slate-900/40 hover:bg-slate-800/80 text-slate-200 border border-slate-800/50"
                        )}
                      >
                        <div className="space-y-0.5">
                          <div className="text-[10px] font-mono text-blue-400 font-bold">{bab.nomor}</div>
                          <div className="text-xs line-clamp-2 leading-tight font-semibold">{bab.judul}</div>
                        </div>
                        <span className="text-[10px] font-mono text-slate-400 bg-slate-950 px-1.5 py-0.5 rounded shrink-0">
                          Hal. {bab.page}
                        </span>
                      </button>

                      {/* Mini Pasal grid under Bab */}
                      <div className="grid grid-cols-4 gap-1 mt-1.5 pl-2">
                        {filteredPasalList
                          .filter(p => p.bab === bab.nomor)
                          .map(p => (
                            <button
                              key={p.nomor}
                              onClick={() => goToPage(p.page)}
                              className={cn(
                                "py-1 px-1.5 text-[10px] font-mono rounded text-center transition-all border",
                                currentPage === p.page
                                  ? "bg-blue-600 text-white font-bold border-blue-400 shadow-2xs"
                                  : "bg-slate-900/60 hover:bg-slate-800 text-slate-300 border-slate-800"
                              )}
                              title={`Pasal ${p.nomor} - Halaman ${p.page}`}
                            >
                              P.{p.nomor}
                            </button>
                          ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {activeTocTab === 'penjelasan' && (
                <div className="space-y-2 pt-2">
                  <button
                    onClick={() => goToPage(213)}
                    className="w-full text-left p-2.5 bg-slate-900 hover:bg-slate-800 text-emerald-300 rounded-xl border border-emerald-500/30 font-bold flex justify-between items-center"
                  >
                    <span>I. Penjelasan Umum</span>
                    <span className="text-[10px] font-mono text-slate-400 bg-slate-950 px-1.5 py-0.5 rounded">Hal. 213</span>
                  </button>

                  <div className="pt-2 text-[11px] font-bold text-slate-400 uppercase tracking-wider px-1">
                    II. Penjelasan Pasal demi Pasal (411 Pasal)
                  </div>
                  <div className="grid grid-cols-3 gap-1.5">
                    {tocMap?.penjelasan_list.map(p => (
                      <button
                        key={p.nomor}
                        onClick={() => goToPage(p.page)}
                        className={cn(
                          "py-1.5 px-2 text-[10px] font-mono rounded-lg text-center transition-all border",
                          currentPage === p.page
                            ? "bg-emerald-600 text-white font-bold border-emerald-400 shadow-2xs"
                            : "bg-slate-900 hover:bg-slate-800 text-slate-300 border-slate-800"
                        )}
                        title={`Penjelasan Pasal ${p.nomor} (Halaman ${p.page})`}
                      >
                        P.{p.nomor}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {activeTocTab === 'lampiran' && (
                <div className="space-y-1.5 pt-2">
                  <div className="flex items-center justify-between px-1 pb-1">
                    <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                      Matriks 32 Urusan (Hal 314–460)
                    </div>
                    <button
                      onClick={() => { setShowToc(false); fitToWidth(); }}
                      className="text-[10px] text-amber-400 hover:text-amber-300 font-semibold flex items-center gap-1 bg-amber-500/10 hover:bg-amber-500/20 px-2 py-0.5 rounded-md border border-amber-500/20 transition-all cursor-pointer"
                      title="Sembunyikan panel ini dan paskan tampilan agar ruang lanskap lega"
                    >
                      <PanelLeftClose size={11} />
                      <span>Space Lega</span>
                    </button>
                  </div>
                  {tocMap?.lampiran_list.map((lamp, idx) => (
                    <button
                      key={idx}
                      onClick={() => goToPage(lamp.page)}
                      className={cn(
                        "w-full text-left p-2 rounded-xl transition-all flex items-start justify-between gap-2 border",
                        currentPage === lamp.page
                          ? "bg-amber-600/30 text-amber-300 border-amber-500/40 font-bold"
                          : "bg-slate-900 hover:bg-slate-800 text-slate-300 border-slate-800/60"
                      )}
                    >
                      <span className="line-clamp-2 text-xs">{lamp.title}</span>
                      <span className="text-[10px] font-mono text-slate-400 bg-slate-950 px-1.5 py-0.5 rounded shrink-0">
                        Hal. {lamp.page}
                      </span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </aside>
        )}

        {/* FLOATING EXPAND TRIGGER WHEN TOC IS HIDDEN */}
        {!showToc && (
          <div className="absolute left-3 top-3 z-30 flex items-center gap-2 animate-fadeIn">
            <button
              onClick={() => setShowToc(true)}
              className="flex items-center gap-2 px-3 py-2 bg-blue-600/95 hover:bg-blue-600 text-white rounded-xl shadow-2xl backdrop-blur-md border border-blue-400/40 text-xs font-bold transition-all hover:scale-105 group cursor-pointer"
              title="Perluas / Buka Panel Navigasi & 32 Urusan (Expand)"
            >
              <PanelLeftOpen size={16} className="text-white group-hover:scale-110 transition-transform" />
              <span>Daftar 32 Urusan</span>
            </button>

            {(isLandscape || (currentPage >= 314 && currentPage <= 460)) && (
              <button
                onClick={fitToWidth}
                className="flex items-center gap-1.5 px-2.5 py-2 bg-slate-900/90 hover:bg-slate-800 text-amber-300 rounded-xl shadow-xl backdrop-blur-md border border-amber-500/30 text-xs font-semibold transition-all cursor-pointer"
                title="Paskan Lanskap ke Layar (Fit to Width)"
              >
                <Maximize2 size={13} />
                <span>Paskan Lebar</span>
              </button>
            )}
          </div>
        )}

        {/* PDF VIEWPORT CANVAS CONTAINER */}
        <div 
          ref={containerRef}
          onMouseUp={handleMouseUpSelection}
          className="flex-1 bg-slate-900/90 overflow-auto flex justify-center items-start p-4 sm:p-8 relative scrollbar-thin scrollbar-thumb-slate-700"
        >
          {loading ? (
            <div className="flex flex-col items-center justify-center my-auto space-y-3 text-slate-400">
              <RefreshCw className="animate-spin text-blue-500" size={36} />
              <div className="text-sm font-semibold">Memuat Naskah Otentik UU 23/2014...</div>
              <div className="text-xs text-slate-500">Sumber Terverifikasi JDIH BPK RI (460 Halaman)</div>
            </div>
          ) : (
            <div 
              className={cn(
                "relative shadow-2xl transition-all border border-slate-700/80 bg-white rounded-lg overflow-hidden",
                toolMode === 'crop' && "cursor-crosshair"
              )}
              onMouseDown={handleMouseDown}
              onMouseMove={handleMouseMove}
              onMouseUp={handleMouseUp}
            >
              <canvas ref={canvasRef} className="block" />

              {/* SEARCH TEXT HIGHLIGHT OVERLAYS (EXACT POSITIONING OVER CANVAS) */}
              {pageHighlights.map((hl, idx) => (
                <div
                  key={idx}
                  className="absolute bg-amber-400/55 border border-amber-600/80 rounded-xs pointer-events-none z-10 transition-all shadow-2xs mix-blend-multiply"
                  style={{
                    left: `${hl.left}px`,
                    top: `${hl.top}px`,
                    width: `${hl.width}px`,
                    height: `${hl.height}px`,
                  }}
                  title={hl.text ? `Pencarian: ${hl.text}` : undefined}
                />
              ))}

              {/* CROP BOX OVERLAY */}
              {cropRect && cropRect.w > 0 && cropRect.h > 0 && (
                <div 
                  className="absolute border-2 border-amber-400 bg-amber-500/20 pointer-events-none z-30 transition-all rounded shadow-sm"
                  style={{
                    left: `${cropRect.x}px`,
                    top: `${cropRect.y}px`,
                    width: `${cropRect.w}px`,
                    height: `${cropRect.h}px`,
                  }}
                >
                  <span className="absolute -top-6 left-0 bg-amber-500 text-slate-950 text-[10px] font-bold px-1.5 py-0.5 rounded font-mono shadow">
                    {Math.round(cropRect.w)} × {Math.round(cropRect.h)} px
                  </span>
                </div>
              )}
            </div>
          )}

          {/* FLOATING TEXT SELECTION CITATION POPUP */}
          {selectedText && selectionPos && (
            <div 
              className="fixed z-50 transform -translate-x-1/2 -translate-y-full mb-2 bg-slate-950 text-white px-3 py-2 rounded-2xl border border-blue-500/50 shadow-2xl flex items-center gap-2 transition-all duration-200"
              style={{ left: `${selectionPos.x}px`, top: `${selectionPos.y}px` }}
            >
              <button
                onClick={copyCitation}
                className="px-3 py-1 bg-blue-600 hover:bg-blue-500 text-white rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 shadow-sm"
              >
                <Copy size={13} />
                <span>Salin Naskah & Sitasi Resmi</span>
              </button>
              <button
                onClick={() => { setSelectedText(''); setSelectionPos(null); }}
                className="p-1 text-slate-400 hover:text-white rounded-lg"
              >
                <X size={14} />
              </button>
            </div>
          )}
        </div>

        {/* CROP MODAL / PREVIEW DRAWER */}
        {cropPreviewUrl && (
          <div className="absolute bottom-6 right-6 z-40 bg-slate-950/95 border border-amber-500/40 rounded-2xl p-4 shadow-2xl text-white max-w-sm sm:max-w-md animate-fadeIn">
            <div className="flex items-center justify-between pb-2 border-b border-slate-800 mb-3">
              <div className="flex items-center gap-1.5 text-xs font-bold text-amber-400">
                <Crop size={15} />
                <span>Hasil Cuplikan Naskah Otentik</span>
              </div>
              <button 
                onClick={() => setCropPreviewUrl(null)}
                className="text-slate-400 hover:text-white"
              >
                <X size={16} />
              </button>
            </div>

            <div className="bg-slate-900 rounded-xl p-2 border border-slate-800 max-h-48 overflow-auto mb-3 flex justify-center">
              <img src={cropPreviewUrl} alt="Cropped PDF Snippet" className="max-w-full rounded shadow-sm" />
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={copyCropToClipboard}
                className="flex-1 px-3 py-2 bg-amber-600 hover:bg-amber-500 text-white rounded-xl text-xs font-bold transition-all flex items-center justify-center gap-1.5 shadow-sm"
              >
                <Copy size={13} />
                <span>Salin Gambar</span>
              </button>
              <button
                onClick={downloadCropImage}
                className="flex-1 px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-xl text-xs font-bold transition-all flex items-center justify-center gap-1.5 border border-slate-700"
              >
                <Download size={13} />
                <span>Unduh PNG</span>
              </button>
            </div>
          </div>
        )}
      </div>

      {/* FOOTER STATUS BAR */}
      <div className="bg-slate-950 border-t border-slate-800/80 px-4 py-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400 z-20 shrink-0">
        <div className="flex items-center gap-2">
          <span className="inline-block w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span className="font-semibold text-slate-300">Naskah Resmi BPK RI:</span>
          <span>LNRI 2014 No. 244 • TLNRI No. 5587</span>
          {pageHighlights.length > 0 && (
            <span className="px-2 py-0.5 bg-amber-500/20 text-amber-300 border border-amber-500/30 rounded-md font-bold flex items-center gap-1">
              <Highlighter size={12} />
              <span>{pageHighlights.length} sorotan pada hal. {currentPage}</span>
            </span>
          )}
        </div>

        <div className="flex items-center gap-3 text-slate-400 font-mono">
          <span>Mode: <strong className="text-white uppercase">{toolMode}</strong></span>
          <span>•</span>
          <span>Halaman Aktif: <strong className="text-blue-400">{currentPage}</strong> dari {totalPages}</span>
        </div>
      </div>
    </div>
  );
};
