# Instruksi Kerja Teknis: Polishing Aksesibilitas WCAG AA (Kontras Warna ~14 Titik)

**Kepada:** Command Code Agent  
**Dari:** Senior Supervisor (Antigravity Agent)  
**Target:** WCAG AA Contrast Compliance (>4.5:1 untuk teks normal / >3:1 untuk icon UI di atas background terang)  

---

## 📌 Rincian 14 Titik Penggantian `text-slate-400` ➔ `text-slate-500` / `text-slate-600`

### 1. `src/components/TopNav.tsx` (3 titik)
1. **Baris ~35:**
   `<Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 ...`
   ➔ Ganti ke: `text-slate-500`
2. **Baris ~40:**
   `... placeholder:text-slate-400"`
   ➔ Ganti ke: `placeholder:text-slate-500`
3. **Baris ~72:**
   `<ChevronDown className={`w-3.5 h-3.5 text-slate-400 group-hover:text-slate-600 ...`
   ➔ Ganti ke: `text-slate-500`

---

### 2. `src/pages/SuratInternal.tsx` (6 titik)
1. **Baris ~210:**
   `<Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />`
   ➔ Ganti ke: `text-slate-500`
2. **Baris ~410:**
   `className="p-1.5 rounded-lg text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 transition-colors"`
   ➔ Ganti ke: `text-slate-500`
3. **Baris ~449:**
   `className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 transition-colors"`
   ➔ Ganti ke: `text-slate-500`
4. **Baris ~477:**
   `className="text-slate-400 hover:text-indigo-600 transition-colors p-1"`
   ➔ Ganti ke: `text-slate-500`
5. **Baris ~599:**
   `className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg text-xs transition-colors"`
   ➔ Ganti ke: `text-slate-500`
6. **Baris ~701:**
   `<p className="text-[11px] text-slate-400 italic">`
   ➔ Ganti ke: `text-slate-600 italic` *(teks 11px butuh kontras minimal 4.5:1)*

---

### 3. `src/pages/SuratEksternal.tsx` (5 titik)
1. **Baris ~121:**
   `<Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />`
   ➔ Ganti ke: `text-slate-500`
2. **Baris ~265:**
   `className="p-1.5 rounded-lg text-slate-400 hover:text-blue-600 hover:bg-blue-50 transition-colors"`
   ➔ Ganti ke: `text-slate-500`
3. **Baris ~304:**
   `className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 transition-colors"`
   ➔ Ganti ke: `text-slate-500`
4. **Baris ~324:**
   `className="text-slate-400 hover:text-blue-600 transition-colors p-1"`
   ➔ Ganti ke: `text-slate-500`
5. **Baris ~445:**
   `className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg text-xs transition-colors"`
   ➔ Ganti ke: `text-slate-500`

---

## 🔍 Verifikasi Quality Gates
Jalankan verifikasi memory-safe:
```bash
cd /home/aseps/MCP/workspace/korespondensi-server/frontend
NODE_OPTIONS="--max-old-space-size=2048" npm run lint
NODE_OPTIONS="--max-old-space-size=2048" npm run build
```
Pastikan `tsc --noEmit` 0 error dan build sukses tanpa warning.
