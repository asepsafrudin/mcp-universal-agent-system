import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { ChevronLeft, ChevronRight, MoveHorizontal } from 'lucide-react';

interface ScrollableTableCardProps {
  children: ReactNode;
  itemCount?: number;
}

/**
 * Pembungkus tabel dengan kontainer scroll vertikal (untuk sticky header)
 * serta kontrol bar horizontal (tombol geser kiri/kanan + slider posisi)
 * agar kolom yang terpotong pada layar sempit mudah digeser.
 */
export function ScrollableTableCard({ children, itemCount }: ScrollableTableCardProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [scrollState, setScrollState] = useState({
    left: 0,
    maxScroll: 0,
  });

  const syncScrollState = useCallback(() => {
    const el = containerRef.current;
    if (!el) return;
    const maxScroll = Math.max(0, el.scrollWidth - el.clientWidth);
    setScrollState({
      left: Math.min(el.scrollLeft, maxScroll),
      maxScroll,
    });
  }, []);

  useEffect(() => {
    syncScrollState();
    const el = containerRef.current;
    if (!el) return;
    const observer = new ResizeObserver(syncScrollState);
    observer.observe(el);
    if (el.firstElementChild) {
      observer.observe(el.firstElementChild);
    }
    return () => observer.disconnect();
  }, [syncScrollState, itemCount]);

  const scrollByAmount = (delta: number) => {
    containerRef.current?.scrollBy({ left: delta, behavior: 'smooth' });
  };

  const handleSliderChange = (val: number) => {
    if (containerRef.current) {
      containerRef.current.scrollLeft = val;
    }
  };

  const canScrollLeft = scrollState.left > 2;
  const canScrollRight = scrollState.maxScroll - scrollState.left > 2;
  const hasHorizontalOverflow = scrollState.maxScroll > 2;

  return (
    <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      {/* Kontrol Bar Geser Horizontal */}
      <div className="px-4 py-2 bg-slate-50/90 border-b border-slate-200 flex items-center justify-between gap-3 flex-wrap">
        <div className="flex items-center gap-2 text-xs text-slate-500">
          <MoveHorizontal size={14} className="text-slate-400" />
          <span>
            {typeof itemCount === 'number' ? `${itemCount} data` : 'Daftar data'}
            {hasHorizontalOverflow ? ' • Geser kanan/kiri untuk melihat seluruh kolom' : ''}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => scrollByAmount(-260)}
            disabled={!canScrollLeft}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-white border border-slate-200 text-slate-700 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            title="Geser tabel ke kiri"
          >
            <ChevronLeft size={14} /> Kiri
          </button>

          {hasHorizontalOverflow && (
            <input
              type="range"
              min={0}
              max={scrollState.maxScroll}
              value={scrollState.left}
              onChange={(e) => handleSliderChange(Number(e.target.value))}
              aria-label="Geser posisi horizontal tabel"
              className="w-28 sm:w-40 accent-blue-600 cursor-pointer"
            />
          )}

          <button
            type="button"
            onClick={() => scrollByAmount(260)}
            disabled={!canScrollRight}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-medium bg-white border border-slate-200 text-slate-700 hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            title="Geser tabel ke kanan"
          >
            Kanan <ChevronRight size={14} />
          </button>
        </div>
      </div>

      {/* Kontainer Scroll Vertikal + Horizontal untuk Sticky Header */}
      <div
        ref={containerRef}
        onScroll={syncScrollState}
        className="overflow-auto max-h-[calc(100vh-290px)]"
      >
        {children}
      </div>
    </div>
  );
}
