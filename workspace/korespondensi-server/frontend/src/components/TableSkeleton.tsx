import React from 'react';

interface TableSkeletonProps {
  /** Jumlah baris placeholder yang dirender */
  rows?: number;
  /** Jumlah kolom tabel */
  cols?: number;
  /** Kelas CSS tambahan untuk kustomisasi */
  className?: string;
}

/**
 * Skeleton loading untuk tabel menggantikan spinner monoton.
 * Mengurangi Cumulative Layout Shift (CLS) dengan menjaga layout tetap terisi.
 * Menggunakan tema gelap sesuai DESIGN.md token.
 */
export function TableSkeleton({ rows = 6, cols = 6, className = '' }: TableSkeletonProps) {
  return (
    <table className="w-full text-left border-collapse">
      <thead>
        <tr className="border-b border-slate-700">
          {Array.from({ length: cols }).map((_, i) => (
            <th key={i} className="p-3.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
              <div className="h-3 w-full bg-slate-800 rounded animate-pulse" />
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-800/50">
        {Array.from({ length: rows }).map((_, rowIdx) => (
          <tr key={rowIdx}>
            {Array.from({ length: cols }).map((_, colIdx) => {
              // Variasi lebar kolom agar terlihat realistis
              const widths = ['w-8', 'w-24', 'w-40', 'w-48', 'w-32', 'w-16'];
              const width = widths[colIdx % widths.length];
              return (
                <td key={colIdx} className="p-3.5">
                  <div className={`h-3 ${width} bg-slate-800 rounded animate-pulse`} />
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default TableSkeleton;
