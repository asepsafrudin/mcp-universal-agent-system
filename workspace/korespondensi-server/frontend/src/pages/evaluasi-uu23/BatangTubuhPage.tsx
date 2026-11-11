import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import axios from 'axios';
import { 
  Search, Filter, BookOpen, Scale, Sparkles, Building2, Download,
  ExternalLink, CheckCircle2, ChevronRight, ChevronDown, ChevronUp, FileSpreadsheet, RefreshCw,
  Info, ShieldCheck, Tag, Copy, Check, Table as TableIcon, Flame, Shield, Layers
} from 'lucide-react';
import { cn } from '../../lib/utils';
import { BatangTubuhItem, formatTextWithBold } from './types';

export default function BatangTubuhPage() {
  const [batangTubuhList, setBatangTubuhList] = useState<BatangTubuhItem[]>([]);
  const [klusterList, setKlusterList] = useState<string[]>([]);
  const [selectedKluster, setSelectedKluster] = useState<string>('SEMUA');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [filterDimensi, setFilterDimensi] = useState<'ALL' | 'MANAJERIAL' | 'SUBSTANSI'>('ALL');
  const [filterStatusUsulan, setFilterStatusUsulan] = useState<'ALL' | 'BERUBAH' | 'STATUS_QUO'>('ALL');
  const [expandedPasalIds, setExpandedPasalIds] = useState<Set<string>>(new Set());
  const [visibleCount, setVisibleCount] = useState<number>(50);
  const [loading, setLoading] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [enableHighlight, setEnableHighlight] = useState<boolean>(true);
  const [isFilterExpanded, setIsFilterExpanded] = useState<boolean>(false);

  // Interaktif Relasional antara Kolom 1 (Naskah Eksisting) dan Kolom 2/3 (Usulan K/L & Pemda)
  const [activeRelation, setActiveRelation] = useState<{
    pasalId: string;
    phrase: string;
    cardIds: string[];
    sources: Array<{ name: string; type: 'KL' | 'DAERAH'; substansi: string }>;
  } | null>(null);
  const [hoveredCardId, setHoveredCardId] = useState<string | null>(null);

  interface PhraseTrigger {
    cardId: string;
    sourceType: 'KL' | 'DAERAH';
    sourceName: string;
    substansi: string;
  }

  // Pembersihan otomatis spasi pecah dari hasil konversi PDF/OCR naskah asli
  const normalizeLegalText = (text: string) => {
    if (!text) return '';
    return text
      .replace(/\bti\s+dak\b/gi, 'tidak')
      .replace(/\bp\s+enyelenggaraan\b/gi, 'penyelenggaraan')
      .replace(/\bdima\s+ksud\b/gi, 'dimaksud')
      .replace(/\bya\s+ng\b/gi, 'yang')
      .replace(/\bse\s+telah\b/gi, 'setelah')
      .replace(/\bem\s+pat\b/gi, 'empat')
      .replace(/\bu\s+mum\b/gi, 'umum')
      .replace(/\bPus\s+at\b/gi, 'Pusat')
      .replace(/\bpera\s+turan\b/gi, 'peraturan')
      .replace(/\bperundang\s*-\s*undangan\b/gi, 'perundang-undangan')
      .replace(/\bsatua\s+n\b/gi, 'satuan')
      .replace(/\bPemerint\s+ahan\b/gi, 'Pemerintahan')
      .replace(/\bUndang\s*-\s*Undang\b/gi, 'Undang-Undang');
  };

  // Pemetaan presisi relasi antara frasa substantif di Naskah Eksisting dengan kartu usulan yang mentrigger
  const getPhraseRelationMap = (item: BatangTubuhItem) => {
    const rawTeks = normalizeLegalText(item.teks_eksisting || '');
    const teks = rawTeks.toLowerCase();
    const map = new Map<string, PhraseTrigger[]>();

    const STOP_WORDS = new Set([
      'dan', 'atau', 'yang', 'untuk', 'dengan', 'pada', 'dalam', 'atas', 'dari', 
      'oleh', 'kepada', 'sebagaimana', 'dimaksud', 'maksud', 'ayat', 'pasal', 
      'huruf', 'nomor', 'tahun', 'tentang', 'pemerintah', 'daerah', 'undang-undang', 
      'usulan', 'perubahan', 'revisi', 'naskah', 'usul', 'ketentuan', 'adalah', 
      'sebagai', 'antara', 'tersebut', 'bahwa', 'secara', 'terhadap', 'terkait', 
      'definisi', 'pengertian', 'batasan', 'bidang', 'dapat', 'harus', 'wajib', 
      'berdasarkan', 'sesuai', 'aturan', 'regulasi', 'nasional', 'negeri', 'negara', 
      'republik', 'indonesia', 'pusat', 'angka', 'butir', 'bab', 'bagian', 'agar', 
      'yaitu', 'yakni', 'lain', 'lainnya', 'serta', 'juga', 'akan', 'telah', 'bagi',
      'terkait', 'dengan', 'yang', 'serta', 'pada', 'dalam', 'tidak', 'ti', 'dak'
    ]);

    const addPhrase = (phrase: string, trigger: PhraseTrigger) => {
      const clean = phrase.trim().toLowerCase();
      if (!clean || clean.length < 4 || STOP_WORDS.has(clean)) return;
      if (teks.includes(clean)) {
        if (!map.has(clean)) {
          map.set(clean, []);
        }
        const list = map.get(clean)!;
        if (!list.some(x => x.cardId === trigger.cardId)) {
          list.push(trigger);
        }
      }
    };

    const processSourceText = (text: string, trigger: PhraseTrigger) => {
      if (!text) return;
      const quotes = text.match(/['"‘“]([^'"’”]{3,50})['"’”]/g);
      if (quotes) {
        quotes.forEach(q => {
          const clean = q.replace(/['"‘“”]/g, '').trim();
          addPhrase(clean, trigger);
        });
      }

      const words = text.match(/\b[a-zA-Z]{3,}\b/g) || [];
      for (let i = 0; i < words.length - 1; i++) {
        const w1 = words[i].toLowerCase();
        const w2 = words[i + 1].toLowerCase();
        if (!STOP_WORDS.has(w1) && !STOP_WORDS.has(w2)) {
          addPhrase(`${w1} ${w2}`, trigger);
        }
        if (i < words.length - 2) {
          const w3 = words[i + 2].toLowerCase();
          if (!STOP_WORDS.has(w1) && !STOP_WORDS.has(w3)) {
            addPhrase(`${w1} ${w2} ${w3}`, trigger);
          }
        }
      }
    };

    // Index usulan K/L
    item.usulan_kl_mk?.forEach((kl, idx) => {
      const cardId = `card-kl-${item.id}-${idx}`;
      const fullText = [kl.substansi, kl.masalah, kl.uraian].filter(Boolean).join(' ');
      processSourceText(fullText, {
        cardId,
        sourceType: 'KL',
        sourceName: kl.instansi,
        substansi: kl.substansi
      });
    });

    // Index usulan Daerah
    item.usulan_daerah?.forEach((da, idx) => {
      const cardId = `card-daerah-${item.id}-${idx}`;
      const subText = da.substansi || da.pokok_substansi || '';
      const rekText = da.rekomendasi || da.usulan_perubahan || '';
      const fullText = [subText, rekText].filter(Boolean).join(' ');
      processSourceText(fullText, {
        cardId,
        sourceType: 'DAERAH',
        sourceName: da.daerah || 'Pemerintah Daerah',
        substansi: subText
      });
    });

    return map;
  };

  // Helper untuk menyorot frasa intervensi secara murni & presisi (Non-destructive) dengan dukungan Relasi Interaktif
  const renderHighlightedTeks = (item: BatangTubuhItem) => {
    const teks = normalizeLegalText(item.teks_eksisting || '');
    if (!enableHighlight) return teks;

    const relationMap = getPhraseRelationMap(item);
    const phrases = Array.from(relationMap.keys());
    if (phrases.length === 0) return teks;

    const sortedPhrases = phrases.sort((a, b) => b.length - a.length).slice(0, 25);
    const escaped = sortedPhrases.map(p => p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|');
    if (!escaped) return teks;

    const regex = new RegExp(`(${escaped})`, 'gi');
    const parts = teks.split(regex);

    return parts.map((part, idx) => {
      const matchKey = part.toLowerCase();
      const triggers = relationMap.get(matchKey);

      if (triggers && triggers.length > 0) {
        const hasKL = triggers.some(t => t.sourceType === 'KL');
        const hasDaerah = triggers.some(t => t.sourceType === 'DAERAH');
        const triggerCardIds = triggers.map(t => t.cardId);

        const isHovered = hoveredCardId && triggerCardIds.includes(hoveredCardId);
        const isActive = activeRelation?.pasalId === item.id && activeRelation.phrase.toLowerCase() === matchKey;

        let badgeStyle = "bg-amber-100/90 text-amber-900 border-b-2 border-amber-400";
        if (hasKL && hasDaerah) {
          badgeStyle = "bg-purple-100/90 text-purple-900 border-b-2 border-purple-500";
        } else if (hasDaerah) {
          badgeStyle = "bg-emerald-100/90 text-emerald-900 border-b-2 border-emerald-500";
        } else if (hasKL) {
          badgeStyle = "bg-amber-100/90 text-amber-900 border-b-2 border-amber-400";
        }

        if (isActive) {
          badgeStyle = "bg-blue-600 text-white font-black ring-2 ring-blue-400 shadow-md scale-105";
        } else if (isHovered) {
          badgeStyle = "bg-amber-400 text-slate-900 font-extrabold ring-2 ring-amber-500 shadow-sm animate-pulse";
        }

        return (
          <mark
            key={idx}
            onClick={() => {
              setActiveRelation({
                pasalId: item.id,
                phrase: part,
                cardIds: triggerCardIds,
                sources: triggers.map(t => ({ name: t.sourceName, type: t.sourceType, substansi: t.substansi }))
              });

              if (triggerCardIds.length > 0) {
                const firstTarget = document.getElementById(triggerCardIds[0]);
                if (firstTarget) {
                  firstTarget.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                }
              }
            }}
            className={cn(
              "px-1 py-0.5 rounded cursor-pointer transition-all inline-block duration-150 relative group",
              badgeStyle
            )}
            title={`🎯 Intervensi ${hasKL && hasDaerah ? 'K/L & Pemda' : hasDaerah ? 'Pemda' : 'K/L'} (${triggers.length} usulan). Klik untuk menyorot kartu usulan di Kolom 2/3.`}
          >
            {part}
          </mark>
        );
      }
      return part;
    });
  };

  const fetchBatangTubuhData = async () => {
    try {
      setLoading(true);
      const res = await axios.get('/api/uu23/matriks-batang-tubuh');
      if (res.data && res.data.data) {
        const list: BatangTubuhItem[] = res.data.data;
        setBatangTubuhList(list);

        // Ekstrak kluster unik
        const klusters = Array.from(new Set(list.map(item => item.kluster_isu))).filter(Boolean);
        setKlusterList(klusters);

        // Auto-expand hanya pasal yang memiliki usulan
        const autoExpanded = new Set<string>();
        list.forEach(item => {
          const hasProposals = (item.usulan_kl_mk?.length || 0) > 0 || (item.usulan_daerah?.length || 0) > 0;
          if (hasProposals) {
            autoExpanded.add(item.id);
          }
        });
        setExpandedPasalIds(autoExpanded);
      }
    } catch (err) {
      console.error("Gagal memuat data matriks batang tubuh:", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBatangTubuhData();
  }, []);

  const togglePasalExpand = (id: string) => {
    setExpandedPasalIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const expandAllPasals = () => {
    const allIds = new Set(filteredList.map(item => item.id));
    setExpandedPasalIds(allIds);
  };

  const collapseAllStatusQuo = () => {
    const onlyChanged = new Set<string>();
    batangTubuhList.forEach(item => {
      if ((item.usulan_kl_mk?.length || 0) > 0 || (item.usulan_daerah?.length || 0) > 0) {
        onlyChanged.add(item.id);
      }
    });
    setExpandedPasalIds(onlyChanged);
  };

  const handleCopyPasal = (item: BatangTubuhItem) => {
    const text = `${item.pasal_label} (${item.bab_nomor}: ${item.bab_judul})\nKluster: ${item.kluster_isu}\n\n[Naskah Eksisting]\n${item.teks_eksisting}\n\n[Usulan K/L/MK]\n${item.usulan_kl_mk.map(u => `${u.instansi}: ${u.substansi} - ${u.uraian}`).join('\n')}\n\n[Usulan Daerah]\n${item.usulan_daerah.map(d => `${d.daerah}: ${(d.substansi || d.pokok_substansi || '')} - ${(d.rekomendasi || d.usulan_perubahan || '')}`).join('\n')}`;
    navigator.clipboard.writeText(text);
    setCopiedId(item.id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const exportBatangTubuhCSV = () => {
    if (!batangTubuhList || batangTubuhList.length === 0) return;
    const headers = ["BAB", "Pasal", "Kluster Isu", "Status Usulan", "Teks Eksisting", "Instansi KL/MK", "Substansi KL/MK", "Uraian KL/MK", "Daerah Pengusul", "Substansi Daerah", "Rekomendasi Daerah"];
    const rows: string[][] = [];

    batangTubuhList.forEach(item => {
      const hasProp = (item.usulan_kl_mk.length > 0 || item.usulan_daerah.length > 0);
      const statusLabel = hasProp ? "Terdampak Usulan" : "Status Quo (Tetap)";
      const maxRows = Math.max(item.usulan_kl_mk.length, item.usulan_daerah.length, 1);
      for (let i = 0; i < maxRows; i++) {
        const kl: any = item.usulan_kl_mk[i] || {};
        const da: any = item.usulan_daerah[i] || {};
        const daSub = da.substansi || da.pokok_substansi || '';
        const daRek = da.rekomendasi || da.usulan_perubahan || '';
        rows.push([
          `"${item.bab_nomor}: ${item.bab_judul.replace(/"/g, '""')}"`,
          `"${item.pasal_label}"`,
          `"${item.kluster_isu.replace(/"/g, '""')}"`,
          `"${statusLabel}"`,
          `"${(item.teks_eksisting || '').replace(/"/g, '""')}"`,
          `"${(kl.instansi || '').replace(/"/g, '""')}"`,
          `"${(kl.substansi || '').replace(/"/g, '""')}"`,
          `"${(kl.uraian || '').replace(/"/g, '""')}"`,
          `"${(da.daerah || '').replace(/"/g, '""')}"`,
          `"${daSub.replace(/"/g, '""')}"`,
          `"${daRek.replace(/"/g, '""')}"`
        ]);
      }
    });

    const csvContent = "data:text/csv;charset=utf-8,\uFEFF" + [headers.join(","), ...rows.map(e => e.join(","))].join("\n");
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `matriks_batang_tubuh_uu23_411_pasal_${new Date().toISOString().slice(0,10)}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Filter Data
  const filteredList = batangTubuhList.filter(item => {
    const hasProposals = (item.usulan_kl_mk?.length || 0) > 0 || (item.usulan_daerah?.length || 0) > 0;

    // 1. Filter Status Usulan (Semua / Hanya Berubah / Status Quo)
    if (filterStatusUsulan === 'BERUBAH' && !hasProposals) return false;
    if (filterStatusUsulan === 'STATUS_QUO' && hasProposals) return false;

    // 2. Kluster Isu
    const matchKluster = selectedKluster === 'SEMUA' || item.kluster_isu.toLowerCase() === selectedKluster.toLowerCase();
    if (!matchKluster) return false;

    // 3. Keyword Search
    const q = searchQuery.toLowerCase();
    const matchSearch = !q ||
      item.pasal_label.toLowerCase().includes(q) ||
      item.bab_nomor.toLowerCase().includes(q) ||
      item.bab_judul.toLowerCase().includes(q) ||
      item.teks_eksisting.toLowerCase().includes(q) ||
      item.kluster_isu.toLowerCase().includes(q) ||
      item.usulan_kl_mk.some(u => 
        u.instansi.toLowerCase().includes(q) ||
        u.substansi.toLowerCase().includes(q) ||
        u.uraian.toLowerCase().includes(q)
      ) ||
      item.usulan_daerah.some(d => {
        const dDaerah = (d.daerah || '').toLowerCase();
        const dSub = (d.substansi || d.pokok_substansi || '').toLowerCase();
        const dRek = (d.rekomendasi || d.usulan_perubahan || '').toLowerCase();
        return dDaerah.includes(q) || dSub.includes(q) || dRek.includes(q);
      });

    if (!matchSearch) return false;

    // 4. Dual-Lens Filter
    if (filterDimensi === 'MANAJERIAL') {
      const manajerialKlusters = [
        'kelembagaan & sotk daerah',
        'kepegawaian asn daerah',
        'pembinaan & pengawasan (binwas)',
        'forkopimda & kesbangpol',
        'kerja sama & kawasan khusus'
      ];
      const manajerialKeywords = ['kelembagaan', 'kecamatan', 'sotk', 'manajerial', 'koordinasi', 'supervisi', 'apip', 'inspektorat', 'kepegawaian', 'peran camat', 'struktur', 'tata kelola', 'pembinaan'];
      const matchDim = manajerialKlusters.includes(item.kluster_isu.toLowerCase()) ||
        item.usulan_daerah.some(u => {
          const uText = ((u.substansi || u.pokok_substansi || '') + ' ' + (u.rekomendasi || u.usulan_perubahan || '')).toLowerCase();
          return manajerialKeywords.some(k => uText.includes(k));
        }) ||
        item.usulan_kl_mk.some(u => manajerialKeywords.some(k => (u.substansi + ' ' + u.uraian).toLowerCase().includes(k)));
      if (!matchDim) return false;
    } else if (filterDimensi === 'SUBSTANSI') {
      const substansiKlusters = [
        'daerah kepulauan & wilayah laut',
        'keuangan daerah & dbh sda',
        'perizinan & sinkronisasi cipta kerja',
        'pembatalan perda & putusan mk',
        'digitalisasi & smart city',
        'agama & pembinaan umat',
        'inovasi & perlindungan hukum'
      ];
      const substansiKeywords = ['izin', 'perizinan', 'kewenangan', 'norma', 'standar', 'sertifikasi', 'nspk', 'ambang batas', 'substansi', 'pasal', 'kriteria', 'revisi', 'dbh', 'pajak', 'retribusi'];
      const matchDim = substansiKlusters.includes(item.kluster_isu.toLowerCase()) ||
        item.usulan_daerah.some(u => {
          const uText = ((u.substansi || u.pokok_substansi || '') + ' ' + (u.rekomendasi || u.usulan_perubahan || '')).toLowerCase();
          return substansiKeywords.some(k => uText.includes(k));
        }) ||
        item.usulan_kl_mk.some(u => substansiKeywords.some(k => (u.substansi + ' ' + u.uraian).toLowerCase().includes(k)));
      if (!matchDim) return false;
    }

    return true;
  });

  const getDimensiTag = (substansi: string = '', uraianOrRekomendasi: string = '', klusterIsu: string = '') => {
    const text = `${substansi} ${uraianOrRekomendasi} ${klusterIsu}`.toLowerCase();
    const manajerialKeywords = [
      'kelembagaan', 'kecamatan', 'sotk', 'manajerial', 'koordinasi', 'supervisi',
      'apip', 'inspektorat', 'kepegawaian', 'peran camat', 'struktur', 'tata kelola', 'pembinaan',
      'forkopimda', 'kesbangpol', 'kerja sama', 'asn', 'perangkat daerah'
    ];
    const isManajerial = manajerialKeywords.some(k => text.includes(k));
    if (isManajerial) {
      return {
        label: '🏛️ Manajerial',
        badgeClass: 'bg-indigo-50 text-indigo-700 border-indigo-200'
      };
    }
    return {
      label: '⚖️ Substansi Yuridis',
      badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200'
    };
  };

  const totalPasalTerdampak = batangTubuhList.filter(item => (item.usulan_kl_mk.length > 0 || item.usulan_daerah.length > 0)).length;
  const totalPasalStatusQuo = batangTubuhList.length - totalPasalTerdampak;

  const paginatedList = filteredList.slice(0, visibleCount);

  return (
    <div className="space-y-6 animate-fadeIn">
      {/* HEADER CONTROLS & FILTER SECTION (SIMPLIFIED & MINIMIZABLE) */}
      <div className="bg-white p-4 sm:p-5 rounded-3xl border border-slate-200 shadow-sm space-y-3">
        {/* COMPACT MAIN ROW: SEARCH, KLUSTER DROPDOWN, MODE TAMPILAN & ACTIONS */}
        <div className="flex flex-col lg:flex-row gap-3 justify-between items-stretch lg:items-center w-full">
          {/* SEARCH & DROPDOWN */}
          <div className="flex flex-1 flex-col sm:flex-row items-center gap-2.5 w-full">
            <div className="relative flex-1 w-full">
              <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                placeholder="Cari nomor pasal (mis. 'Pasal 1', 'Pasal 12'), BAB, kata kunci..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-9 pr-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs sm:text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:bg-white transition-all placeholder:text-slate-400"
              />
            </div>

            <div className="w-full sm:w-64">
              <select
                value={selectedKluster}
                onChange={(e) => setSelectedKluster(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 border border-slate-200 rounded-xl text-xs font-semibold text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                <option value="SEMUA">Semua Kluster Isu ({batangTubuhList.length})</option>
                {klusterList.map((kl) => (
                  <option key={kl} value={kl}>{kl}</option>
                ))}
              </select>
            </div>
          </div>

          {/* MODE TAMPILAN PILLS & ACTIONS */}
          <div className="flex flex-wrap items-center justify-between lg:justify-end gap-2 shrink-0">
            {/* MODE PILLS */}
            <div className="inline-flex p-1 bg-slate-100 rounded-xl border border-slate-200 gap-1">
              <button
                onClick={() => setFilterStatusUsulan('ALL')}
                className={cn(
                  "px-2.5 py-1 rounded-lg text-xs font-bold transition-all flex items-center gap-1",
                  filterStatusUsulan === 'ALL'
                    ? "bg-white text-slate-900 shadow-2xs border border-slate-200/80"
                    : "text-slate-600 hover:text-slate-900"
                )}
                title="Tampilkan seluruh pasal"
              >
                <BookOpen size={12} className="text-slate-500" />
                <span>Semua ({batangTubuhList.length})</span>
              </button>

              <button
                onClick={() => setFilterStatusUsulan('BERUBAH')}
                className={cn(
                  "px-2.5 py-1 rounded-lg text-xs font-bold transition-all flex items-center gap-1",
                  filterStatusUsulan === 'BERUBAH'
                    ? "bg-amber-500 text-white shadow-2xs"
                    : "text-slate-600 hover:text-slate-900"
                )}
                title="Hanya pasal yang terdapat usulan perubahan"
              >
                <Flame size={12} />
                <span>Terdampak ({totalPasalTerdampak})</span>
              </button>

              <button
                onClick={() => setFilterStatusUsulan('STATUS_QUO')}
                className={cn(
                  "px-2.5 py-1 rounded-lg text-xs font-bold transition-all flex items-center gap-1",
                  filterStatusUsulan === 'STATUS_QUO'
                    ? "bg-slate-800 text-white shadow-2xs"
                    : "text-slate-600 hover:text-slate-900"
                )}
                title="Hanya pasal tanpa usulan"
              >
                <Shield size={12} />
                <span>Status Quo ({totalPasalStatusQuo})</span>
              </button>
            </div>

            {/* BUTTON TOGGLE FILTER LANJUTAN */}
            <button
              onClick={() => setIsFilterExpanded(!isFilterExpanded)}
              className={cn(
                "px-3 py-1.5 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 border shadow-2xs",
                isFilterExpanded
                  ? "bg-indigo-50 border-indigo-200 text-indigo-700"
                  : "bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100"
              )}
              title="Tampilkan / Sembunyikan Opsi Filter & Kluster Lengkap"
            >
              <Filter size={13} className={isFilterExpanded ? "text-indigo-600" : "text-slate-400"} />
              <span>Opsi Lanjutan</span>
              {isFilterExpanded ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
              {(selectedKluster !== 'SEMUA' || filterDimensi !== 'ALL') && (
                <span className="w-1.5 h-1.5 rounded-full bg-blue-600 animate-pulse" />
              )}
            </button>

            {/* EKSPOR CSV */}
            <button
              onClick={exportBatangTubuhCSV}
              className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold transition-all shadow-2xs flex items-center gap-1.5"
              title="Ekspor Seluruh Data ke CSV"
            >
              <FileSpreadsheet size={13} />
              <span className="hidden sm:inline">Ekspor CSV</span>
            </button>
          </div>
        </div>

        {/* ACTIVE FILTER BADGES (WHEN COLLAPSED) */}
        {!isFilterExpanded && (selectedKluster !== 'SEMUA' || filterDimensi !== 'ALL' || searchQuery) && (
          <div className="flex flex-wrap items-center gap-1.5 pt-2 border-t border-slate-100 text-xs">
            <span className="text-[11px] font-semibold text-slate-400">Filter Aktif:</span>
            {selectedKluster !== 'SEMUA' && (
              <span className="px-2 py-0.5 bg-blue-50 text-blue-700 border border-blue-200 rounded-lg text-[11px] font-medium flex items-center gap-1">
                Kluster: {selectedKluster}
                <button onClick={() => setSelectedKluster('SEMUA')} className="hover:text-blue-900 font-bold ml-0.5">×</button>
              </span>
            )}
            {filterDimensi !== 'ALL' && (
              <span className="px-2 py-0.5 bg-purple-50 text-purple-700 border border-purple-200 rounded-lg text-[11px] font-medium flex items-center gap-1">
                Dimensi: {filterDimensi}
                <button onClick={() => setFilterDimensi('ALL')} className="hover:text-purple-900 font-bold ml-0.5">×</button>
              </span>
            )}
            {searchQuery && (
              <span className="px-2 py-0.5 bg-amber-50 text-amber-700 border border-amber-200 rounded-lg text-[11px] font-medium flex items-center gap-1">
                Pencarian: "{searchQuery}"
                <button onClick={() => setSearchQuery('')} className="hover:text-amber-900 font-bold ml-0.5">×</button>
              </span>
            )}
            <button
              onClick={() => { setSelectedKluster('SEMUA'); setFilterDimensi('ALL'); setSearchQuery(''); setFilterStatusUsulan('ALL'); }}
              className="text-[11px] text-rose-600 hover:underline font-semibold ml-1"
            >
              Reset Semua
            </button>
          </div>
        )}

        {/* EXPANDABLE ADVANCED FILTER DRAWER */}
        {isFilterExpanded && (
          <div className="pt-3 border-t border-slate-100 space-y-3 animate-fadeIn">
            <div className="flex flex-wrap items-center justify-between gap-3">
              {/* DUAL-LENS FILTER */}
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-xs font-bold text-slate-700 flex items-center gap-1">
                  <Scale size={13} className="text-indigo-600" />
                  Dimensi Isu:
                </span>
                <div className="inline-flex p-1 bg-slate-100 rounded-xl border border-slate-200 gap-1">
                  <button
                    onClick={() => setFilterDimensi('ALL')}
                    className={cn(
                      "px-2.5 py-1 rounded-lg text-xs font-semibold transition-all",
                      filterDimensi === 'ALL' ? "bg-white text-slate-900 shadow-2xs font-bold" : "text-slate-600"
                    )}
                  >
                    Semua Dimensi
                  </button>
                  <button
                    onClick={() => setFilterDimensi('MANAJERIAL')}
                    className={cn(
                      "px-2.5 py-1 rounded-lg text-xs font-semibold transition-all",
                      filterDimensi === 'MANAJERIAL' ? "bg-indigo-600 text-white shadow-2xs font-bold" : "text-slate-600"
                    )}
                  >
                    🏛️ Manajerial
                  </button>
                  <button
                    onClick={() => setFilterDimensi('SUBSTANSI')}
                    className={cn(
                      "px-2.5 py-1 rounded-lg text-xs font-semibold transition-all",
                      filterDimensi === 'SUBSTANSI' ? "bg-emerald-600 text-white shadow-2xs font-bold" : "text-slate-600"
                    )}
                  >
                    ⚖️ Substansi
                  </button>
                </div>
              </div>

              {/* BULK EXPAND / COLLAPSE CONTROLS */}
              <div className="flex items-center gap-2">
                <button
                  onClick={expandAllPasals}
                  className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold flex items-center gap-1 transition"
                  title="Buka seluruh lipatan pasal"
                >
                  <ChevronDown size={13} />
                  <span>Buka Semua</span>
                </button>
                <button
                  onClick={collapseAllStatusQuo}
                  className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg text-xs font-semibold flex items-center gap-1 transition"
                  title="Lipat kembali seluruh pasal status quo"
                >
                  <ChevronUp size={13} />
                  <span>Lipat Status Quo</span>
                </button>
              </div>
            </div>

            {/* QUICK KLUSTER PILLS */}
            <div className="space-y-1.5 pt-1">
              <span className="text-[11px] font-bold text-slate-500 uppercase tracking-wider block">
                Pilihan Cepat Kluster Isu ({klusterList.length} Kluster):
              </span>
              <div className="flex flex-wrap gap-1.5 items-center">
                <button
                  onClick={() => setSelectedKluster('SEMUA')}
                  className={cn(
                    "px-2.5 py-1 rounded-lg text-xs font-semibold transition-all",
                    selectedKluster === 'SEMUA'
                      ? "bg-slate-900 text-white shadow-xs"
                      : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
                  )}
                >
                  Semua ({batangTubuhList.length})
                </button>
                {klusterList.map((kl) => {
                  const count = batangTubuhList.filter(item => item.kluster_isu === kl).length;
                  const isSelected = selectedKluster === kl;
                  return (
                    <button
                      key={kl}
                      onClick={() => setSelectedKluster(kl)}
                      className={cn(
                        "px-2.5 py-1 rounded-lg text-xs font-semibold transition-all flex items-center gap-1.5",
                        isSelected
                          ? "bg-blue-600 text-white shadow-xs"
                          : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
                      )}
                    >
                      <span>{kl}</span>
                      <span className={cn(
                        "px-1.5 py-0.2 rounded-full text-[9.5px]",
                        isSelected ? "bg-blue-700 text-white" : "bg-slate-100 text-slate-600"
                      )}>
                        {count}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* 3-COLUMN COMPARISON CARDS / ACCORDION ROWS */}
      {loading ? (
        <div className="bg-white p-12 text-center rounded-3xl border border-slate-200 shadow-sm space-y-3">
          <div className="w-8 h-8 border-3 border-blue-600 border-t-transparent rounded-full animate-spin mx-auto" />
          <p className="text-sm font-semibold text-slate-600">Memuat Matriks Batang Tubuh 411 Pasal Lengkap...</p>
        </div>
      ) : filteredList.length === 0 ? (
        <div className="bg-white p-12 text-center rounded-3xl border border-slate-200 shadow-sm space-y-2">
          <Info size={32} className="mx-auto text-slate-400" />
          <h3 className="text-base font-bold text-slate-800">Tidak ada pasal yang cocok</h3>
          <p className="text-xs text-slate-500">Coba ubah kata kunci pencarian atau sesuaikan filter dimensi dan kluster isu.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {paginatedList.map((item) => {
            const hasProposals = (item.usulan_kl_mk?.length || 0) > 0 || (item.usulan_daerah?.length || 0) > 0;
            const isExpanded = expandedPasalIds.has(item.id);

            // 1. COLLAPSED VIEW FOR STATUS QUO (LIPATAN COMPACT)
            if (!hasProposals && !isExpanded) {
              return (
                <div 
                  key={item.id}
                  onClick={() => togglePasalExpand(item.id)}
                  className="bg-white rounded-2xl border border-slate-200/90 shadow-2xs hover:border-slate-300 hover:shadow-xs transition-all p-4 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 cursor-pointer group"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-9 h-9 rounded-xl bg-slate-100 group-hover:bg-slate-200 text-slate-700 font-bold flex items-center justify-center text-xs shrink-0 transition">
                      § {item.pasal_nomor}
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h4 className="font-extrabold text-slate-800 text-sm">{item.pasal_label}</h4>
                        <span className="text-xs text-slate-500 truncate max-w-[280px]">
                          {item.bab_nomor}: {item.bab_judul}
                        </span>
                        <span className="px-2 py-0.5 bg-slate-100 text-slate-600 border border-slate-200 rounded-full text-[10px] font-semibold">
                          {item.kluster_isu}
                        </span>
                      </div>
                      <p className="text-xs text-slate-400 truncate max-w-[550px] mt-0.5">
                        {item.teks_eksisting.slice(0, 110)}...
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 self-end sm:self-center shrink-0">
                    <span className="px-2.5 py-1 bg-slate-50 border border-slate-200 text-slate-500 rounded-xl text-[11px] font-bold flex items-center gap-1.5">
                      <Shield size={12} className="text-slate-400" />
                      Status Quo (0 Usulan)
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        togglePasalExpand(item.id);
                      }}
                      className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-semibold flex items-center gap-1 transition"
                    >
                      <span>Buka Teks</span>
                      <ChevronDown size={14} />
                    </button>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleCopyPasal(item);
                      }}
                      className="p-1.5 bg-slate-50 hover:bg-slate-100 text-slate-600 rounded-lg transition"
                      title="Salin Naskah Pasal"
                    >
                      {copiedId === item.id ? <Check size={14} className="text-emerald-600" /> : <Copy size={14} />}
                    </button>
                  </div>
                </div>
              );
            }

            // 2. EXPANDED VIEW (PASAL TERDAMPAK USULAN ATAU STATUS QUO YANG DIBUKA)
            return (
              <div 
                key={item.id}
                className={cn(
                  "bg-white rounded-3xl border shadow-sm overflow-hidden transition-all duration-200",
                  hasProposals 
                    ? "border-amber-200/80 shadow-amber-500/5 hover:shadow-md" 
                    : "border-slate-200 shadow-slate-500/5 hover:border-slate-300"
                )}
              >
                {/* CARD HEADER */}
                <div className={cn(
                  "p-5 border-b flex flex-col md:flex-row md:items-center justify-between gap-3",
                  hasProposals
                    ? "bg-gradient-to-r from-amber-50/40 via-indigo-50/20 to-white border-amber-200/60"
                    : "bg-slate-50/80 border-slate-200"
                )}>
                  <div className="flex items-center gap-3.5">
                    <div className={cn(
                      "w-11 h-11 rounded-2xl font-black flex items-center justify-center text-sm shadow-md shrink-0",
                      hasProposals
                        ? "bg-indigo-600 text-white shadow-indigo-500/20"
                        : "bg-slate-700 text-white shadow-slate-500/20"
                    )}>
                      § {item.pasal_nomor}
                    </div>
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="font-extrabold text-slate-900 text-base">{item.pasal_label}</h3>
                        <span className="px-2.5 py-0.5 bg-indigo-50 border border-indigo-200 text-indigo-700 rounded-full text-xs font-bold">
                          {item.bab_nomor}: {item.bab_judul}
                        </span>
                        {!hasProposals && (
                          <span className="px-2.5 py-0.5 bg-slate-100 border border-slate-200 text-slate-600 rounded-full text-xs font-bold flex items-center gap-1">
                            <Shield size={12} className="text-slate-400" />
                            Status Quo (Naskah Utuh Tetap)
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-500 mt-0.5 flex items-center gap-2">
                        <Tag size={12} className="text-slate-400" />
                        Kluster Isu: <span className="font-bold text-slate-700">{item.kluster_isu}</span>
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 flex-wrap">
                    {hasProposals ? (
                      <>
                        <span className="px-2.5 py-1 bg-amber-50 text-amber-800 border border-amber-200 rounded-xl text-xs font-bold flex items-center gap-1">
                          <Flame size={12} className="text-amber-600" />
                          {item.usulan_kl_mk.length} Usulan K/L / MK
                        </span>
                        <span className="px-2.5 py-1 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded-xl text-xs font-bold flex items-center gap-1">
                          <Building2 size={12} className="text-emerald-600" />
                          {item.usulan_daerah.length} Usulan Pemda
                        </span>
                      </>
                    ) : (
                      <span className="px-2.5 py-1 bg-slate-100 text-slate-600 border border-slate-200 rounded-xl text-xs font-semibold">
                        Tidak Ada Usulan Perubahan
                      </span>
                    )}

                    {!hasProposals && (
                      <button
                        onClick={() => togglePasalExpand(item.id)}
                        className="px-2.5 py-1.5 bg-slate-200 hover:bg-slate-300 text-slate-700 rounded-xl text-xs font-bold flex items-center gap-1 transition"
                      >
                        <ChevronUp size={14} />
                        <span>Lipat</span>
                      </button>
                    )}

                    <button
                      onClick={() => handleCopyPasal(item)}
                      className="p-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-lg transition-all"
                      title="Salin Naskah Komparasi"
                    >
                      {copiedId === item.id ? <Check size={14} className="text-emerald-600" /> : <Copy size={14} />}
                    </button>
                  </div>
                </div>

                {/* 3-COLUMN CONTENT */}
                <div className="p-5 sm:p-6">
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                    {/* COLUMN 1: EXISTING TEXT */}
                    <div id={`kolom-1-${item.id}`} className={cn(
                      "space-y-3 p-4 sm:p-5 rounded-2xl border transition-all",
                      hasProposals ? "bg-slate-50/80 border-slate-200" : "bg-slate-50/40 border-slate-200 lg:col-span-3"
                    )}>
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-extrabold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                          <BookOpen size={14} className="text-slate-600" />
                          Kolom 1: Teks Eksisting (UU 23/2014)
                        </span>
                        <div className="flex items-center gap-2">
                          <span className="text-[11px] font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded-md border border-indigo-200">
                            100% Naskah Otentik
                          </span>
                        </div>
                      </div>

                      <div className="text-sm text-slate-800 leading-relaxed whitespace-pre-line font-serif bg-white p-4 rounded-xl border border-slate-200 shadow-2xs">
                        {renderHighlightedTeks(item)}
                      </div>

                      {item.penjelasan_resmi && item.penjelasan_resmi !== 'Cukup jelas.' && (
                        <div className="text-xs text-slate-600 bg-amber-50/50 p-3 rounded-xl border border-amber-200/60 leading-relaxed">
                          <strong className="text-amber-900 font-bold block mb-1">📖 Penjelasan Resmi Pasal:</strong>
                          {item.penjelasan_resmi}
                        </div>
                      )}
                    </div>

                    {/* COLUMN 2 & 3 ONLY SHOWN IF HAS PROPOSALS */}
                    {hasProposals && (
                      <>
                        {/* COLUMN 2: KL / MK PROPOSALS */}
                        <div className="space-y-3 bg-amber-50/30 p-4 sm:p-5 rounded-2xl border border-amber-200/70">
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-extrabold uppercase tracking-wider text-amber-800 flex items-center gap-1.5">
                              <Scale size={14} className="text-amber-700" />
                              Kolom 2: Rekomendasi K/L & MK
                            </span>
                            <span className="text-[11px] font-bold text-amber-800 bg-amber-100 px-2 py-0.5 rounded-md border border-amber-300">
                              {item.usulan_kl_mk.length} Usulan
                            </span>
                          </div>

                          <div className="space-y-3">
                            {item.usulan_kl_mk.length === 0 ? (
                              <div className="text-xs text-slate-400 italic text-center py-6">
                                Belum ada usulan reformulasi pasal dari Kementerian/Lembaga untuk pasal ini.
                              </div>
                            ) : (
                              item.usulan_kl_mk.map((kl, idx) => {
                                const cardId = `card-kl-${item.id}-${idx}`;
                                const isLinked = activeRelation?.pasalId === item.id && activeRelation.cardIds.includes(cardId);
                                const tag = getDimensiTag(kl.substansi, kl.uraian, item.kluster_isu);

                                const cardPhrases: string[] = [];
                                const relMap = getPhraseRelationMap(item);
                                relMap.forEach((triggers, phrase) => {
                                  if (triggers.some(t => t.cardId === cardId)) {
                                    cardPhrases.push(phrase);
                                  }
                                });

                                return (
                                  <div 
                                    key={idx}
                                    id={cardId}
                                    onMouseEnter={() => setHoveredCardId(cardId)}
                                    onMouseLeave={() => setHoveredCardId(null)}
                                    className={cn(
                                      "p-3.5 rounded-xl border transition-all duration-200 space-y-2.5",
                                      isLinked 
                                        ? "bg-amber-50/90 border-amber-500 ring-3 ring-amber-500 shadow-lg scale-[1.01]" 
                                        : "bg-white border-amber-200 shadow-xs hover:border-amber-300"
                                    )}
                                  >
                                    {isLinked && (
                                      <div className="bg-amber-600 text-white text-[11px] font-bold px-3 py-1.5 rounded-xl flex items-center justify-between shadow-xs animate-fadeIn">
                                        <span className="flex items-center gap-1.5">
                                          <Sparkles size={13} className="text-amber-200 shrink-0" />
                                          <span>🎯 Terhubung ke frasa: <strong className="underline decoration-white">"{activeRelation.phrase}"</strong> di Kolom 1</span>
                                        </span>
                                        <button
                                          type="button"
                                          onClick={(e) => {
                                            e.stopPropagation();
                                            setActiveRelation(null);
                                          }}
                                          className="text-[10px] bg-white/20 hover:bg-white/30 text-white px-1.5 py-0.5 rounded font-semibold transition ml-1"
                                          title="Tutup sorotan relasi"
                                        >
                                          ✕ Lepas
                                        </button>
                                      </div>
                                    )}

                                    <div className="flex items-center justify-between gap-2 flex-wrap">
                                      <span className="font-bold text-xs text-slate-900">{kl.instansi}</span>
                                      <div className="flex items-center gap-1 flex-wrap">
                                        <span className={cn("px-2 py-0.5 rounded text-[9px] font-bold border", tag.badgeClass)}>
                                          {tag.label}
                                        </span>
                                        <span className="px-2 py-0.5 bg-amber-100 text-amber-800 rounded text-[10px] font-extrabold border border-amber-200 whitespace-nowrap">
                                          {kl.status_norma || "Terinventarisasi"}
                                        </span>
                                      </div>
                                    </div>
                                    <div className="text-xs font-bold text-slate-800">{kl.substansi}</div>
                                    <div className="text-xs text-slate-700 bg-amber-50/60 p-3 rounded-lg border border-amber-100 leading-relaxed whitespace-pre-line">
                                      {formatTextWithBold(kl.uraian)}
                                    </div>

                                    {cardPhrases.length > 0 && (
                                      <div className="pt-2 flex items-center gap-1.5 flex-wrap border-t border-slate-100">
                                        <span className="text-[10px] text-slate-500 font-semibold flex items-center gap-1">
                                          <Sparkles size={11} className="text-amber-600" />
                                          Sorot di Kolom 1:
                                        </span>
                                        {cardPhrases.map((cp, cpi) => (
                                          <button
                                            key={cpi}
                                            type="button"
                                            onClick={() => {
                                              setActiveRelation({
                                                pasalId: item.id,
                                                phrase: cp,
                                                cardIds: [cardId],
                                                sources: [{ name: kl.instansi, type: 'KL', substansi: kl.substansi }]
                                              });
                                              const col1 = document.getElementById(`kolom-1-${item.id}`);
                                              if (col1) col1.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                                            }}
                                            className={cn(
                                              "px-2 py-0.5 text-[10px] rounded-md font-bold transition border cursor-pointer",
                                              activeRelation?.pasalId === item.id && activeRelation.phrase.toLowerCase() === cp.toLowerCase()
                                                ? "bg-blue-600 text-white border-blue-700 shadow-xs"
                                                : "bg-amber-100 hover:bg-amber-200 text-amber-900 border-amber-300"
                                            )}
                                            title={`Klik untuk menyorot frasa "${cp}" pada Naskah Eksisting Batang Tubuh`}
                                          >
                                            🎯 "{cp}"
                                          </button>
                                        ))}
                                      </div>
                                    )}

                                    <div className="pt-1 flex items-center justify-between text-[11px] border-t border-slate-100">
                                      <Link
                                        to={`/evaluasi-uu23/dim-kl?instansi=${encodeURIComponent(kl.instansi)}`}
                                        className="text-indigo-600 hover:text-indigo-800 font-semibold text-[11px] flex items-center gap-1"
                                      >
                                        Buka di Modul DIM ➔
                                      </Link>
                                      {kl.gdrive_url && (
                                        <a
                                          href={kl.gdrive_url}
                                          target="_blank"
                                          rel="noreferrer"
                                          className="px-2 py-0.5 bg-amber-600 hover:bg-amber-700 text-white rounded font-semibold text-[10px] flex items-center gap-1 transition-all"
                                        >
                                          Sumber 🔗
                                        </a>
                                      )}
                                    </div>
                                  </div>
                                );
                              })
                            )}
                          </div>
                        </div>

                        {/* COLUMN 3: REGIONAL / PEMDA PROPOSALS */}
                        <div className="space-y-3 bg-emerald-50/30 p-4 sm:p-5 rounded-2xl border border-emerald-200/70">
                          <div className="flex items-center justify-between">
                            <span className="text-xs font-extrabold uppercase tracking-wider text-emerald-800 flex items-center gap-1.5">
                              <Building2 size={14} className="text-emerald-700" />
                              Kolom 3: Usulan Pemerintah Daerah
                            </span>
                            <span className="text-[11px] font-bold text-emerald-800 bg-emerald-100 px-2 py-0.5 rounded-md border border-emerald-300">
                              {item.usulan_daerah.length} Masukan Daerah
                            </span>
                          </div>

                          <div className="space-y-3">
                            {item.usulan_daerah.length === 0 ? (
                              <div className="text-xs text-slate-400 italic text-center py-6">
                                Belum ada usulan reformulasi redaksional dari Pemerintah Daerah untuk pasal ini.
                              </div>
                            ) : (
                              item.usulan_daerah.map((da, idx) => {
                                const cardId = `card-daerah-${item.id}-${idx}`;
                                const isLinked = activeRelation?.pasalId === item.id && activeRelation.cardIds.includes(cardId);
                                const daSubstansi = da.substansi || da.pokok_substansi || 'Usulan Masukan Daerah';
                                const daRekomendasi = da.rekomendasi || da.usulan_perubahan || '';
                                const daStatusNorma = da.status_norma || da.status_rekomendasi || da.disposisi_kode || 'USULAN HARMONISASI';
                                const isBold = da.is_usulan_baru_bold || da.format_visual?.has_bold || daRekomendasi.includes('**');
                                const tag = getDimensiTag(daSubstansi, daRekomendasi, item.kluster_isu);

                                const cardPhrases: string[] = [];
                                const relMap = getPhraseRelationMap(item);
                                relMap.forEach((triggers, phrase) => {
                                  if (triggers.some(t => t.cardId === cardId)) {
                                    cardPhrases.push(phrase);
                                  }
                                });

                                return (
                                  <div 
                                    key={idx}
                                    id={cardId}
                                    onMouseEnter={() => setHoveredCardId(cardId)}
                                    onMouseLeave={() => setHoveredCardId(null)}
                                    className={cn(
                                      "p-3.5 rounded-xl border transition-all duration-200 space-y-2.5",
                                      isLinked
                                        ? "bg-emerald-50/90 border-emerald-500 ring-3 ring-emerald-500 shadow-lg scale-[1.01]"
                                        : "bg-white border-emerald-200 shadow-xs hover:border-emerald-300"
                                    )}
                                  >
                                    {isLinked && (
                                      <div className="bg-emerald-700 text-white text-[11px] font-bold px-3 py-1.5 rounded-xl flex items-center justify-between shadow-xs animate-fadeIn">
                                        <span className="flex items-center gap-1.5">
                                          <Sparkles size={13} className="text-amber-300 shrink-0" />
                                          <span>🎯 Terhubung ke frasa: <strong className="underline decoration-amber-300">"{activeRelation.phrase}"</strong> di Kolom 1</span>
                                        </span>
                                        <button
                                          type="button"
                                          onClick={(e) => {
                                            e.stopPropagation();
                                            setActiveRelation(null);
                                          }}
                                          className="text-[10px] bg-white/20 hover:bg-white/30 text-white px-1.5 py-0.5 rounded font-semibold transition ml-1"
                                          title="Tutup sorotan relasi"
                                        >
                                          ✕ Lepas
                                        </button>
                                      </div>
                                    )}

                                    <div className="flex items-center justify-between gap-2 flex-wrap">
                                      <span className="font-bold text-xs text-emerald-900 flex items-center gap-1.5">
                                        <Building2 size={13} className="text-emerald-600 shrink-0" />
                                        {da.daerah}
                                      </span>
                                      <div className="flex items-center gap-1 flex-wrap">
                                        <span className={cn("px-2 py-0.5 rounded text-[9px] font-bold border", tag.badgeClass)}>
                                          {tag.label}
                                        </span>
                                        {isBold && (
                                          <span className="px-1.5 py-0.5 bg-amber-500 text-white font-extrabold text-[9px] rounded tracking-wide shadow-2xs">
                                            🟡 TEKS TEBAL
                                          </span>
                                        )}
                                        <span className={cn(
                                          "px-2 py-0.5 rounded text-[10px] font-extrabold whitespace-nowrap",
                                          daStatusNorma.includes('NORMA BARU') || daStatusNorma.includes('APPROVED')
                                            ? "bg-emerald-100 text-emerald-800 border border-emerald-300"
                                            : "bg-blue-100 text-blue-800 border border-blue-200"
                                        )}>
                                          {daStatusNorma}
                                        </span>
                                      </div>
                                    </div>
                                    <div className="text-xs font-bold text-slate-900">{daSubstansi}</div>
                                    <div className="text-xs text-slate-700 bg-emerald-50/60 p-3 rounded-lg border border-emerald-100 leading-relaxed whitespace-pre-line">
                                      {formatTextWithBold(daRekomendasi)}
                                    </div>

                                    {cardPhrases.length > 0 && (
                                      <div className="pt-2 flex items-center gap-1.5 flex-wrap border-t border-slate-100">
                                        <span className="text-[10px] text-slate-500 font-semibold flex items-center gap-1">
                                          <Sparkles size={11} className="text-emerald-600" />
                                          Sorot di Kolom 1:
                                        </span>
                                        {cardPhrases.map((cp, cpi) => (
                                          <button
                                            key={cpi}
                                            type="button"
                                            onClick={() => {
                                              setActiveRelation({
                                                pasalId: item.id,
                                                phrase: cp,
                                                cardIds: [cardId],
                                                sources: [{ name: da.daerah, type: 'DAERAH', substansi: daSubstansi }]
                                              });
                                              const col1 = document.getElementById(`kolom-1-${item.id}`);
                                              if (col1) col1.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                                            }}
                                            className={cn(
                                              "px-2 py-0.5 text-[10px] rounded-md font-bold transition border cursor-pointer",
                                              activeRelation?.pasalId === item.id && activeRelation.phrase.toLowerCase() === cp.toLowerCase()
                                                ? "bg-emerald-700 text-white border-emerald-800 shadow-xs"
                                                : "bg-emerald-100 hover:bg-emerald-200 text-emerald-900 border-emerald-300"
                                            )}
                                            title={`Klik untuk menyorot frasa "${cp}" pada Naskah Eksisting Batang Tubuh`}
                                          >
                                            🎯 "{cp}"
                                          </button>
                                        ))}
                                      </div>
                                    )}

                                    {da.gdrive_url && (
                                      <div className="pt-1 flex items-center justify-between text-[11px] border-t border-slate-100">
                                        <span className="text-slate-500 truncate max-w-[180px]" title={da.filename}>
                                          📄 {da.filename || 'Dokumen Sarmak Daerah'}
                                        </span>
                                        <a
                                          href={da.gdrive_url}
                                          target="_blank"
                                          rel="noreferrer"
                                          className="px-2 py-0.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded font-semibold text-[10px] flex items-center gap-1 transition-all"
                                        >
                                          Sumber 🔗
                                        </a>
                                      </div>
                                    )}
                                  </div>
                                );
                              })
                            )}
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                </div>
              </div>
            );
          })}

          {/* LOAD MORE BUTTON FOR SMOOTH BROWSING OF 411 PASALS */}
          {filteredList.length > visibleCount && (
            <div className="pt-4 text-center">
              <button
                onClick={() => setVisibleCount(prev => prev + 50)}
                className="px-6 py-3 bg-blue-600 hover:bg-blue-700 text-white font-bold text-sm rounded-2xl shadow-sm transition hover:shadow flex items-center gap-2 mx-auto"
              >
                <span>Tampilkan 50 Pasal Berikutnya ({Math.min(visibleCount, filteredList.length)} dari {filteredList.length} Pasal Terpilih)</span>
                <ChevronDown size={16} />
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
