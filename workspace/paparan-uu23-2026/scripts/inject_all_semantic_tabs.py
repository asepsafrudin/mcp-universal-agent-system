#!/usr/bin/env python3
"""
Skrip untuk menginjeksi Tab '✨ Sintesis Semantik' ke semua halaman (pg1 s.d. pg6)
pada file storage/diff/pengantar-diskusi-uu-23.html, dan menjadikannya tab aktif pertama.
"""
from pathlib import Path
import re

DIFF_HTML = Path("/home/aseps/MCP/workspace/paparan-uu23-2026/storage/diff/pengantar-diskusi-uu-23.html")

SEMANTIC_HTML_PER_PAGE = {
    1: """
  <div class='semantic-synthesis-box' style='padding: 18px; line-height: 1.6; font-size: 14px;'>
    <div style='background: #e8f0fe; border-left: 4px solid #1a73e8; padding: 14px 18px; border-radius: 4px; margin-bottom: 20px;'>
      <h3 style='margin: 0 0 6px 0; font-size: 16px; color: #1a73e8;'>📑 Judul Dokumen & Konteks Pembahasan</h3>
      <p style='margin: 0; font-size: 14px; color: #202124;'>
        <strong>PENGANTAR DISKUSI: REVISI UU NO. 23 TAHUN 2014 TENTANG PEMERINTAHAN DAERAH</strong>
      </p>
    </div>
    <div style='background: #fff; border: 1px solid #dadce0; border-radius: 6px; padding: 16px;'>
      <h4 style='font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; margin-top: 0; margin-bottom: 10px;'>
        Ringkasan Halaman Sampul (Cover):
      </h4>
      <ul style='margin: 0; padding-left: 20px; color: #3c4043;'>
        <li><strong>Fungsi Dokumen:</strong> Bahan Pengantar Diskusi / Pemantik Urgensi Revisi UU No. 23 Tahun 2014.</li>
        <li><strong>Arketipe Visual:</strong> Dokumen Paparan Eksekutif / Presentasi Kebijakan Otonomi Daerah.</li>
        <li><strong>Cakupan Bahan:</strong> 6 Halaman tematik yang mengkaji landasan konstitusi, kronologi regulasi 81 tahun, disharmoni regulasi sektoral & MK, kaitan Prolegnas 2025/2026, anatomi materi batang tubuh, serta 5 alasan strategis revisi.</li>
      </ul>
    </div>
  </div>
""",

    2: """
  <div class='semantic-synthesis-box' style='padding: 18px; line-height: 1.6; font-size: 14px;'>
    <div style='background: #e8f0fe; border-left: 4px solid #1a73e8; padding: 12px 16px; border-radius: 4px; margin-bottom: 20px;'>
      <h3 style='margin: 0 0 6px 0; font-size: 16px; color: #1a73e8;'>⚖️ Landasan Konstitusional & Kronologi Regulasi Pemda (1945–2026 / 81 Tahun)</h3>
      <p style='margin: 0; font-size: 13.5px; color: #202124;'>
        Halaman ini menyajikan <strong>Amanat UUD 1945</strong> (Bab VI Pemda, disahkan 18 Agustus 2000 pada Perubahan Kedua) serta garis waktu evolusi 81 tahun undang-undang yang mengatur pemerintahan daerah di Indonesia.
      </p>
    </div>

    <div style='margin-bottom: 22px;'>
      <h4 style='font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid #dadce0; padding-bottom: 6px; margin-bottom: 12px;'>
        🏛️ 1. Pokok Amanat UUD 1945 (Bab VI Pemerintah Daerah)
      </h4>
      <div style='display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px;'>
        <div style='background: #f8f9fa; border: 1px solid #dadce0; border-radius: 6px; padding: 12px;'>
          <strong style='color: #1a73e8;'>Pasal 18 UUD 1945</strong>
          <ul style='margin: 8px 0 0 0; padding-left: 18px; font-size: 13px; color: #3c4043;'>
            <li>NKRI dibagi atas provinsi, dan provinsi dibagi atas kab/kota (ayat 1).</li>
            <li>Mengatur & mengurus sendiri urusan berdasarkan <strong>otonomi & tugas pembantuan</strong> (ayat 2).</li>
            <li>Memiliki DPRD yang dipilih via Pemilu (ayat 3).</li>
            <li>KDH (Gubernur/Bupati/Walikota) dipilih demokratis (ayat 4).</li>
            <li>Otonomi seluas-luasnya kecuali urusan absolut Pusat (ayat 5).</li>
            <li>Berhak menetapkan Perda & perkada lain (ayat 6).</li>
          </ul>
        </div>
        <div style='background: #f8f9fa; border: 1px solid #dadce0; border-radius: 6px; padding: 12px;'>
          <strong style='color: #1a73e8;'>Pasal 18A UUD 1945</strong>
          <ul style='margin: 8px 0 0 0; padding-left: 18px; font-size: 13px; color: #3c4043;'>
            <li>Hubungan wewenang Pusat-Daerah dan antardaerah memperhatikan kekhususan & keragaman daerah (ayat 1).</li>
            <li>Hubungan keuangan, pelayanan umum, pemanfaatan SDA diatur adil & selaras berdasarkan UU (ayat 2).</li>
          </ul>
        </div>
        <div style='background: #f8f9fa; border: 1px solid #dadce0; border-radius: 6px; padding: 12px;'>
          <strong style='color: #1a73e8;'>Pasal 18B UUD 1945</strong>
          <ul style='margin: 8px 0 0 0; padding-left: 18px; font-size: 13px; color: #3c4043;'>
            <li>Negara mengakui satuan Pemda yang bersifat <strong>khusus atau istimewa</strong> (ayat 1).</li>
            <li>Negara menghormati kesatuan <strong>masyarakat hukum adat</strong> dan hak tradisionalnya (ayat 2).</li>
          </ul>
        </div>
      </div>
    </div>

    <div>
      <h4 style='font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid #dadce0; padding-bottom: 6px; margin-bottom: 12px;'>
        ⏱️ 2. Garis Waktu Kronologis UU Pemerintahan Daerah (1945 s.d. 2026)
      </h4>
      <div style='display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; font-size: 12.5px;'>
        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 10px; background: #fff;'>
          <span style='background: #e8eaed; color: #3c4043; font-weight: bold; padding: 2px 6px; border-radius: 3px;'>1945–1957</span>
          <p style='margin: 6px 0 2px 0;'><strong>UU 1/1945:</strong> Kedudukan KND (berlaku ~3 thn).</p>
          <p style='margin: 0; color: #5f6368;'><strong>UU 2/1948:</strong> Pokok Pemda awal kemerdekaan.</p>
          <p style='margin: 2px 0 0 0; color: #5f6368;'><strong>UU 1/1957:</strong> Pokok-pokok Pemda masa peralihan.</p>
        </div>
        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 10px; background: #fff;'>
          <span style='background: #fce8e6; color: #c5221f; font-weight: bold; padding: 2px 6px; border-radius: 3px;'>Orde Baru (1965–1974)</span>
          <p style='margin: 6px 0 2px 0;'><strong>UU 18/1965:</strong> Efektif hanya 30 hari akibat G30S PKI.</p>
          <p style='margin: 0; color: #c5221f;'><strong>UU 5/1974:</strong> Sentralistik Orde Baru, bertahan hingga 25 tahun.</p>
        </div>
        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 10px; background: #fff;'>
          <span style='background: #fef7e0; color: #b06000; font-weight: bold; padding: 2px 6px; border-radius: 3px;'>Awal Reformasi (1999–2004)</span>
          <p style='margin: 6px 0 2px 0;'><strong>UU 22/1999:</strong> Desentralisasi pasca-Reformasi (+ UU 25/1999 Perimbangan Keu).</p>
          <p style='margin: 0; color: #b06000;'><strong>UU 32/2004:</strong> Pilkada langsung. Diubah via Perpu 3/2005 jo. UU 8/2005 & UU 12/2008.</p>
        </div>
        <div style='border: 1px solid #137333; border-radius: 6px; padding: 10px; background: #e6f4ea;'>
          <span style='background: #137333; color: #fff; font-weight: bold; padding: 2px 6px; border-radius: 3px;'>Era Eksisting (2014)</span>
          <p style='margin: 6px 0 2px 0; color: #137333;'><strong>UU 23/2014:</strong></p>
          <p style='margin: 0; color: #202124;'>Memperkenalkan klasifikasi urusan (Absolut, Konkuren, Pilihan), Standar Pelayanan Minimal (SPM), RPJPD/RPJMD, dan restrukturisasi DPRD & KDH.</p>
        </div>
      </div>
    </div>
  </div>
""",

    4: """
  <div class='semantic-synthesis-box' style='padding: 18px; line-height: 1.6; font-size: 14px;'>
    <div style='background: #fef7e0; border-left: 4px solid #b06000; padding: 12px 16px; border-radius: 4px; margin-bottom: 20px;'>
      <h3 style='margin: 0 0 6px 0; font-size: 16px; color: #b06000;'>📋 Keterkaitan Revisi UU 23/2014 dengan RUU Prolegnas Prioritas (2025 & 2026)</h3>
      <p style='margin: 0; font-size: 13.5px; color: #202124;'>
        Pencermatan Prolegnas Prioritas 2025 (<strong>52 RUU</strong>) dan Prolegnas Prioritas 2026 (<strong>32 Luncuran + 21 Usulan Baru = 53 RUU</strong>) menunjukkan adanya <strong>8 RUU Prioritas</strong> yang bersinggungan langsung dengan norma materiil dan pembagian urusan dalam UU 23/2014.
      </p>
    </div>

    <div>
      <h4 style='font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid #dadce0; padding-bottom: 6px; margin-bottom: 12px;'>
        📊 Matriks 8 RUU Prolegnas Prioritas yang Bersinggungan Langsung
      </h4>
      <div style='border: 1px solid #dadce0; border-radius: 6px; overflow: hidden; background: #fff;'>
        <table style='width: 100%; border-collapse: collapse; font-size: 13px;'>
          <thead style='background: #f8f9fa;'>
            <tr>
              <th style='padding: 8px 12px; text-align: center; border-bottom: 1px solid #dadce0; width: 5%;'>No</th>
              <th style='padding: 8px 12px; text-align: left; border-bottom: 1px solid #dadce0; width: 35%;'>Rancangan Undang-Undang (Inisiatif)</th>
              <th style='padding: 8px 12px; text-align: left; border-bottom: 1px solid #dadce0;'>Keterkaitan Pasal & Urusan dalam UU 23/2014</th>
            </tr>
          </thead>
          <tbody>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px; text-align: center;'><strong>1</strong></td>
              <td style='padding: 8px 12px;'><strong>RUU BUMD</strong><br><small style='color: #5f6368;'>RUU Baru, Inisiatif Baleg DPR (Prioritas 2025/2026)</small></td>
              <td style='padding: 8px 12px;'><strong>Bab XII BUMD</strong> (Pasal 331–343), Pasal 1 angka 40, Pasal 134 (1) c, Pasal 298 (5) c; Bab VIII Keuangan Daerah; Bab X Perencanaan Pembangunan.</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px; text-align: center;'><strong>2</strong></td>
              <td style='padding: 8px 12px;'><strong>RUU Pilkada (UU 1/2015) & RUU Pemilu (UU 7/2017)</strong><br><small style='color: #5f6368;'>Inisiatif Baleg DPR (Prioritas 2025/2026)</small></td>
              <td style='padding: 8px 12px;'><strong>Bab VI</strong> (Pasal 59–78) KDH/WKDH; <strong>Bab VII</strong> DPRD; Bab XXV Ketentuan Peralihan; Bab XXVI Ketentuan Penutup.</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px; text-align: center;'><strong>3</strong></td>
              <td style='padding: 8px 12px;'><strong>RUU Daerah Kepulauan</strong><br><small style='color: #5f6368;'>RUU Baru, Inisiatif DPD RI (Prioritas 2025/2026)</small></td>
              <td style='padding: 8px 12px;'><strong>Bab II</strong> Asas, Tugas & Fungsi; <strong>Bab III</strong> Pembagian Urusan; <strong>Bab IV</strong> Penyelenggaraan Pemda; <strong>Bab V</strong> Penataan Daerah; <strong>Bab VIII</strong> Keuangan Daerah.</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px; text-align: center;'><strong>4</strong></td>
              <td style='padding: 8px 12px;'><strong>RUU Pangan (UU 18/2012)</strong><br><small style='color: #5f6368;'>Inisiatif Komisi IV DPR RI (Prioritas 2025/2026)</small></td>
              <td style='padding: 8px 12px;'>Lampiran Pembagian Urusan Konkuren Non-Pelayanan Dasar <strong>Bidang Pangan</strong>.</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px; text-align: center;'><strong>5</strong></td>
              <td style='padding: 8px 12px;'><strong>RUU Penguatan BUMD</strong><br><small style='color: #5f6368;'>Inisiatif Baleg DPR RI (Prioritas 2025/2026)</small></td>
              <td style='padding: 8px 12px;'>Harmonisasi tata kelola investasi modal daerah, dividen PAD, dan pengawasan komisaris/direksi BUMD.</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px; text-align: center;'><strong>6</strong></td>
              <td style='padding: 8px 12px;'><strong>RUU Kesehatan (UU 17/2023 Omnibus)</strong><br><small style='color: #5f6368;'>Inisiatif DPR RI (Prolegnas 2025–2029)</small></td>
              <td style='padding: 8px 12px;'>Lampiran Pembagian Urusan Wajib Pelayanan Dasar <strong>Bidang Kesehatan</strong> (Kesiapan faskes, nakes, & alokasi belanja wajib kesehatan).</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px; text-align: center;'><strong>7</strong></td>
              <td style='padding: 8px 12px;'><strong>RUU Kehutanan (UU 41/1999)</strong><br><small style='color: #5f6368;'>Inisiatif Komisi IV DPR RI (Prioritas 2025/2026)</small></td>
              <td style='padding: 8px 12px;'>Lampiran Pembagian Urusan Pemerintahan Pilihan <strong>Bidang Kehutanan</strong>.</td>
            </tr>
            <tr>
              <td style='padding: 8px 12px; text-align: center;'><strong>8</strong></td>
              <td style='padding: 8px 12px;'><strong>RUU Sistem Pendidikan Nasional (UU 20/2003)</strong><br><small style='color: #5f6368;'>Inisiatif Komisi X DPR RI (Prioritas 2025/2026)</small></td>
              <td style='padding: 8px 12px;'>Lampiran Pembagian Urusan Wajib Pelayanan Dasar <strong>Bidang Pendidikan</strong> (Kewenangan pengelolaan SMA/SMK oleh Provinsi vs SD/SMP oleh Kab/Kota).</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
""",

    5: """
  <div class='semantic-synthesis-box' style='padding: 18px; line-height: 1.6; font-size: 14px;'>
    <div style='background: #e6f4ea; border-left: 4px solid #137333; padding: 12px 16px; border-radius: 4px; margin-bottom: 20px;'>
      <h3 style='margin: 0 0 6px 0; font-size: 16px; color: #137333;'>🗺️ Anatomi Batang Tubuh UU 23/2014 & Riwayat Perubahan Materiil</h3>
      <p style='margin: 0; font-size: 13.5px; color: #202124;'>
        Struktur UU 23/2014 terdiri dari <strong>27 Bab dan 411 Pasal</strong> serta <strong>Lampiran Pembagian Urusan Konkuren</strong> (6 Urusan Yandas, 18 Urusan Non-Yandas, dan 8 Urusan Pilihan). Selama kurun waktu 2014–2024, undang-undang ini telah mengalami 2 kali revisi langsung dan beberapa kali pencabutan parsial oleh UU sektoral.
      </p>
    </div>

    <div style='margin-bottom: 22px;'>
      <h4 style='font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid #dadce0; padding-bottom: 6px; margin-bottom: 12px;'>
        🏛️ 1. Peta 27 Bab Pokok Batang Tubuh
      </h4>
      <div style='display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; font-size: 12.5px;'>
        <div style='background: #f8f9fa; border: 1px solid #dadce0; border-radius: 6px; padding: 10px;'>
          <strong>Kelompok Urusan & Wilayah</strong>
          <ul style='margin: 6px 0 0 0; padding-left: 18px; color: #3c4043;'>
            <li>Bab I: Ketentuan Umum (Ps. 1)</li>
            <li>Bab II: Pembagian Wilayah Negara (Ps. 2–4)</li>
            <li>Bab III: Kekuasaan Pemerintahan (Ps. 5–8)</li>
            <li>Bab IV: Urusan Pemerintahan (Ps. 9–26)</li>
            <li>Bab V: Kewenangan Daerah Laut & Kepulauan (Ps. 27–30)</li>
            <li>Bab VI: Penataan Daerah (Ps. 31–56)</li>
          </ul>
        </div>
        <div style='background: #f8f9fa; border: 1px solid #dadce0; border-radius: 6px; padding: 10px;'>
          <strong>Kelompok Kelembagaan & Kebijakan</strong>
          <ul style='margin: 6px 0 0 0; padding-left: 18px; color: #3c4043;'>
            <li>Bab VII: Penyelenggaraan Pemda (Ps. 57–207)</li>
            <li>Bab VIII: Perangkat Daerah (Ps. 208–235)</li>
            <li>Bab IX: Perda dan Perkada (Ps. 236–257)</li>
            <li>Bab X: Pembangunan Daerah (Ps. 258–278)</li>
            <li>Bab XI: Keuangan Daerah (Ps. 279–330)</li>
            <li>Bab XII: BUMD (Ps. 331–343)</li>
            <li>Bab XIII: Pelayanan Publik (Ps. 344–353)</li>
            <li>Bab XIV: Partisipasi Masyarakat (Ps. 354)</li>
          </ul>
        </div>
        <div style='background: #f8f9fa; border: 1px solid #dadce0; border-radius: 6px; padding: 10px;'>
          <strong>Kelompok Kawasan, Desa, Binwas & Penutup</strong>
          <ul style='margin: 6px 0 0 0; padding-left: 18px; color: #3c4043;'>
            <li>Bab XV: Perkotaan (Ps. 355–359)</li>
            <li>Bab XVI: Kawasan Khusus (Ps. 360–362)</li>
            <li>Bab XVII: Kerjasama & Perselisihan (Ps. 363–370)</li>
            <li>Bab XVIII: Desa (Ps. 371–372)</li>
            <li>Bab XIX: Pembinaan & Pengawasan (Ps. 373–383)</li>
            <li>Bab XX: Tindakan Hukum Terhadap ASN (Ps. 384–385)</li>
            <li>Bab XXI: Inovasi Daerah (Ps. 386–390)</li>
            <li>Bab XXII: SIPD (Ps. 391–395)</li>
            <li>Bab XXIII sd XXVII: Dewan Pertimbangan, Pidana, Peralihan & Penutup (Ps. 396–411)</li>
          </ul>
        </div>
      </div>
    </div>

    <div>
      <h4 style='font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid #dadce0; padding-bottom: 6px; margin-bottom: 12px;'>
        🔄 2. Riwayat Modifikasi Regulasi atas UU 23/2014
      </h4>
      <div style='display: grid; grid-template-columns: 1fr 1fr; gap: 12px; font-size: 13px;'>
        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px; background: #fff;'>
          <span style='background: #e8f0fe; color: #1a73e8; font-weight: bold; padding: 2px 7px; border-radius: 4px; font-size: 12px;'>Revisi Formal Langsung</span>
          <p style='margin: 8px 0 4px 0;'><strong>UU No. 2 Tahun 2015:</strong> Penyesuaian dengan Perpu 1/2014 terkait Pilkada (penghapusan tugas DPRD memilih KDH).</p>
          <p style='margin: 0;'><strong>UU No. 9 Tahun 2015:</strong> Pengaturan transisi kepemimpinan daerah yang demokratis serta penyesuaian fungsi pengawasan DPRD.</p>
        </div>
        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px; background: #fff;'>
          <span style='background: #fce8e6; color: #c5221f; font-weight: bold; padding: 2px 7px; border-radius: 4px; font-size: 12px;'>Belum Dicermati Terhadap UU Baru Lainnya</span>
          <p style='margin: 8px 0 4px 0;'><strong>UU 20/2023 tentang ASN:</strong> Manajemen kepegawaian dan penghapusan tenaga honorer daerah.</p>
          <p style='margin: 0;'><strong>UU 3/2024 tentang Perubahan UU Desa:</strong> Masa jabatan kepala desa & dana alokasi desa yang memerlukan harmonisasi dengan peran fasilitasi Kabupaten.</p>
        </div>
      </div>
    </div>
  </div>
""",

    6: """
  <div class='semantic-synthesis-box' style='padding: 18px; line-height: 1.6; font-size: 14px;'>
    <div style='background: #e8f0fe; border-left: 4px solid #1a73e8; padding: 12px 16px; border-radius: 4px; margin-bottom: 20px;'>
      <h3 style='margin: 0 0 6px 0; font-size: 16px; color: #1a73e8;'>🎯 5 Alasan Pokok Urgensi Revisi UU 23/2014 & Status Prolegnas 2026</h3>
      <p style='margin: 0; font-size: 13.5px; color: #202124;'>
        RUU Perubahan atas UU No. 23 Tahun 2014 merupakan <strong>inisiatif bersama DPR RI dan DPD RI</strong> yang telah resmi disetujui masuk ke dalam <strong>Prolegnas Prioritas Perubahan Kedua Tahun 2026</strong> (Rapat Paripurna ke-19 pada 20 Mei 2026, hasil Raker Baleg DPR, Kemenkumham, dan PPUU DPD RI).
      </p>
    </div>

    <div>
      <h4 style='font-size: 14px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid #dadce0; padding-bottom: 6px; margin-bottom: 12px;'>
        🚀 5 Alasan Pokok Mengapa Revisi Harus Dilakukan:
      </h4>
      <div style='display: grid; grid-template-columns: 1fr; gap: 12px;'>
        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px 14px; background: #fff;'>
          <div style='display: flex; align-items: center; gap: 8px; margin-bottom: 6px;'>
            <span style='background: #1a73e8; color: #fff; font-weight: bold; width: 24px; height: 24px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 12px;'>1</span>
            <strong style='font-size: 14.5px; color: #1a73e8;'>Mengembalikan Semangat Desentralisasi yang Seimbang</strong>
          </div>
          <p style='margin: 0; color: #3c4043; font-size: 13px;'>
            Menegaskan kembali otonomi daerah yang luas, nyata, dan bertanggung jawab sesuai Bab VI UUD 1945. Membuka ruang bagi <strong>Kebijakan Otonomi Asimetris</strong> berdasarkan karakteristik dan kontribusi ekonomi khusus daerah (seperti pariwisata Bali) tanpa harus berstatus Otsus penuh, guna menghargai kearifan lokal.
          </p>
        </div>

        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px 14px; background: #fff;'>
          <div style='display: flex; align-items: center; gap: 8px; margin-bottom: 6px;'>
            <span style='background: #1a73e8; color: #fff; font-weight: bold; width: 24px; height: 24px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 12px;'>2</span>
            <strong style='font-size: 14.5px; color: #1a73e8;'>Menyesuaikan Dinamika Regulasi Sektoral & Putusan MK</strong>
          </div>
          <p style='margin: 0; color: #3c4043; font-size: 13px;'>
            Banyaknya regulasi sektoral pasca-2014 (seperti UU Cipta Kerja, UU HKPD, UU SDA, UU Minerba) serta 6 Putusan Mahkamah Konstitusi menuntut reposisi hukum. Tanpa revisi komprehensif, disharmoni dan ketidakpastian hukum antarlevel pemerintahan akan terus berulang.
          </p>
        </div>

        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px 14px; background: #fff;'>
          <div style='display: flex; align-items: center; gap: 8px; margin-bottom: 6px;'>
            <span style='background: #1a73e8; color: #fff; font-weight: bold; width: 24px; height: 24px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 12px;'>3</span>
            <strong style='font-size: 14.5px; color: #1a73e8;'>Menjamin Efektivitas Pelayanan Publik</strong>
          </div>
          <p style='margin: 0; color: #3c4043; font-size: 13px;'>
            Membangun pembagian urusan dan kewenangan yang rasional berbasis kapasitas riil daerah, memotong rantai birokrasi, dan menjamin pelayanan publik yang lebih cepat, transparan, dan terukur mutunya melalui SPM.
          </p>
        </div>

        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px 14px; background: #fff;'>
          <div style='display: flex; align-items: center; gap: 8px; margin-bottom: 6px;'>
            <span style='background: #1a73e8; color: #fff; font-weight: bold; width: 24px; height: 24px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 12px;'>4</span>
            <strong style='font-size: 14.5px; color: #1a73e8;'>Mendorong Pemerataan Pembangunan & Kemandirian Daerah</strong>
          </div>
          <p style='margin: 0; color: #3c4043; font-size: 13px;'>
            Memperkuat desentralisasi fiskal dan daya saing daerah guna menekan ketimpangan antarwilayah. Disertai evaluasi objektif atas kebijakan <strong>moratorium pemekaran daerah otonom baru (DOB)</strong> agar selaras dengan kebutuhan strategis daerah.
          </p>
        </div>

        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px 14px; background: #fff;'>
          <div style='display: flex; align-items: center; gap: 8px; margin-bottom: 6px;'>
            <span style='background: #1a73e8; color: #fff; font-weight: bold; width: 24px; height: 24px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 12px;'>5</span>
            <strong style='font-size: 14.5px; color: #1a73e8;'>Mengantisipasi Dinamika Nasional & Global</strong>
          </div>
          <p style='margin: 0; color: #3c4043; font-size: 13px;'>
            Menjawab tuntutan transformasi digital pemerintahan (SPBE/Satu Data), mitigasi perubahan iklim, pembangunan ekonomi hijau, dan ketahanan pangan nasional di tingkat daerah.
          </p>
        </div>
      </div>
    </div>
  </div>
"""
}

def inject_all_pages():
    content = DIFF_HTML.read_text(encoding="utf-8")

    # Injeksi setiap halaman
    for p in range(1, 7):
        if p == 3:
            # Halaman 3 sudah memiliki tab semantic aktif, lewati injeksi ulang
            continue

        sem_content = SEMANTIC_HTML_PER_PAGE.get(p)
        if not sem_content:
            continue

        # 1. Sisipkan tombol tab semantic di urutan pertama
        # Pola tablist halaman p: <div class='tabs' role='tablist' aria-label='Tampilan halaman {p}'>
        tab_button_semantic = f"<button class='tab' id='tab-{p}-semantic' role='tab' data-tab='semantic' aria-controls='pane-{p}-semantic' aria-selected='true' tabindex='0' style='color:#0d652d;font-weight:700;'>✨ Sintesis Semantik</button>"
        
        # Ubah tab text jadi aria-selected="false" tabindex="-1"
        tabs_pattern = rf"(<div class='tabs' role='tablist' aria-label='Tampilan halaman {p}'>)(<button class='tab' id='tab-{p}-text' role='tab' data-tab='text' aria-controls='pane-{p}-text') aria-selected='true' tabindex='0'([^>]*>)"
        
        if re.search(tabs_pattern, content):
            content = re.sub(
                tabs_pattern,
                rf"\1{tab_button_semantic}\2 aria-selected='false' tabindex='-1'\3",
                content
            )
            print(f"Halaman {p}: Tombol tab semantik berhasil disuntikkan di awal.")
        else:
            print(f"Warning: Pola tablist halaman {p} tidak cocok!")

        # 2. Sisipkan section tabpane semantic dan tambahkan hidden pada pane-text
        # Cari: <section class='tabpane' id='pane-{p}-text' data-pane='text' role='tabpanel' aria-labelledby='tab-{p}-text' tabindex='0' >
        # Ubah jadi hidden dan sisipkan pane-semantic sebelumnya
        pane_semantic = f"<section class='tabpane' id='pane-{p}-semantic' data-pane='semantic' role='tabpanel' aria-labelledby='tab-{p}-semantic' tabindex='0'>{sem_content}</section>\n"
        
        text_pane_pattern = rf"(<section class='tabpane' id='pane-{p}-text' data-pane='text' role='tabpanel' aria-labelledby='tab-{p}-text' tabindex='0'\s*)>"
        if re.search(text_pane_pattern, content):
            content = re.sub(
                text_pane_pattern,
                rf"{pane_semantic}\1hidden>",
                content
            )
            print(f"Halaman {p}: Section pane semantik berhasil disuntikkan & pane-text di-hidden.")
        else:
            print(f"Warning: Pola pane-text halaman {p} tidak cocok!")

    DIFF_HTML.write_text(content, encoding="utf-8")
    print("Selesai menginjeksi seluruh halaman ke pengantar-diskusi-uu-23.html!")

if __name__ == "__main__":
    inject_all_pages()
