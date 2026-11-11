#!/usr/bin/env python3
"""
Skrip injeksi tab Sintesis Semantik ke storage/diff/pengantar-diskusi-uu-23.html
Menambahkan tab 'Sintesis Semantik' berdampingan dengan tab 'Teks ekstraksi'.
"""

import sys
from pathlib import Path
from bs4 import BeautifulSoup

def main():
    target_file = Path("/home/aseps/MCP/workspace/paparan-uu23-2026/storage/diff/pengantar-diskusi-uu-23.html")
    if not target_file.exists():
        print(f"Error: {target_file} tidak ditemukan.")
        return 1

    content = target_file.read_text(encoding="utf-8")
    
    # Sintesis Semantik Khusus Halaman 3 (dan template untuk halaman lainnya)
    semantic_h3_html = """
<section class='tabpane' id='pane-3-semantic' data-pane='semantic' role='tabpanel' aria-labelledby='tab-3-semantic' tabindex='0' hidden>
  <div class='semantic-synthesis-box' style='padding: 18px; line-height: 1.6; font-size: 14px;'>
    <div style='background: #e6f4ea; border-left: 4px solid #137333; padding: 12px 16px; border-radius: 4px; margin-bottom: 20px;'>
      <h3 style='margin: 0 0 6px 0; font-size: 16px; color: #137333;'>💡 Rekonstruksi Semantik Dokumen (Mind-Map / Diagram Alur)</h3>
      <p style='margin: 0; font-size: 13.5px; color: #202124;'>
        Halaman ini menyajikan <strong>Peta Keterkaitan Revisi UU No. 23 Tahun 2014</strong> terhadap <strong>4 Undang-Undang Sektoral Utama</strong> dan <strong>6 Putusan Mahkamah Konstitusi</strong> yang telah mengubah norma materi batang tubuh serta lampiran pembagian urusan pemerintahan.
      </p>
    </div>

    <div style='margin-bottom: 24px;'>
      <h4 style='font-size: 14.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid #dadce0; padding-bottom: 6px; margin-bottom: 12px;'>
        🏛️ 1. Pilar Pokok Inti: UU No. 23 Tahun 2014 tentang Pemerintahan Daerah
      </h4>
      <div style='background: #f8f9fa; border: 1px solid #dadce0; border-radius: 6px; padding: 14px; margin-bottom: 12px;'>
        <ul style='margin: 0; padding-left: 20px;'>
          <li><strong>Materi Batang Tubuh:</strong> Terdiri dari <strong>27 Bab</strong> dan <strong>411 Pasal</strong>.</li>
          <li><strong>Lampiran Pembagian Urusan Pemerintahan:</strong>
            <ul style='margin-top: 4px; padding-left: 20px;'>
              <li><strong>6 Urusan Wajib Pelayanan Dasar</strong> (Yandas) — mencakup 37 Sub Urusan.</li>
              <li><strong>18 Urusan Wajib Non-Pelayanan Dasar</strong> (Non Yandas) — mencakup 89 Sub Urusan.</li>
              <li><strong>8 Urusan Pilihan</strong> — mencakup 40 Sub Urusan.</li>
            </ul>
          </li>
        </ul>
      </div>
    </div>

    <div style='margin-bottom: 24px;'>
      <h4 style='font-size: 14.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid #dadce0; padding-bottom: 6px; margin-bottom: 12px;'>
        📜 2. Perubahan Kewenangan Akibat 4 UU Sektoral
      </h4>
      <div style='display: grid; grid-template-columns: 1fr; gap: 12px;'>
        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px 14px; background: #fff;'>
          <span style='background: #e8f0fe; color: #1a73e8; font-weight: bold; padding: 2px 8px; border-radius: 4px; font-size: 12px;'>UU No. 6 Tahun 2023 (Cipta Kerja - Omnibus)</span>
          <p style='margin: 8px 0 4px 0;'><strong>Peralihan Kewenangan Perizinan ke Pemerintah Pusat:</strong></p>
          <p style='margin: 0; color: #3c4043; font-size: 13px;'>Meliputi persetujuan kesesuaian tata ruang, izin pemanfaatan ruang laut, izin usaha hortikultura, izin pelayanan kesehatan hewan, izin tenaga kesehatan hewan, izin bidang kehutanan, izin usaha panas bumi, izin usaha industri, izin kawasan industri, izin usaha gudang, izin usaha perdagangan, dan izin bengkel.</p>
        </div>

        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px 14px; background: #fff;'>
          <span style='background: #fef7e0; color: #b06000; font-weight: bold; padding: 2px 8px; border-radius: 4px; font-size: 12px;'>UU No. 1 Tahun 2022 (HKPD - Hubungan Keuangan Pusat & Daerah)</span>
          <p style='margin: 8px 0 4px 0;'><strong>Penyesuaian Ketentuan Keuangan & Pajak Daerah:</strong></p>
          <p style='margin: 0; color: #3c4043; font-size: 13px;'>Pengaturan ulang terkait Pajak Daerah dan Retribusi Daerah (PDRD), pendapatan transfer dari Pusat, rincian dana perimbangan (DAU, DAK, dan DBH), dana darurat, pinjaman daerah, serta mekanisme evaluasi rancangan Perda terkait PDRD (Pasal 1 angka 30, 38, 47-49; Pasal 245; Pasal 279; Pasal 285 ayat (2); Pasal 288-291, 296, 302, 324-325).</p>
        </div>

        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px 14px; background: #fff;'>
          <span style='background: #e6f4ea; color: #137333; font-weight: bold; padding: 2px 8px; border-radius: 4px; font-size: 12px;'>UU No. 17 Tahun 2019 (Sumber Daya Air / SDA)</span>
          <p style='margin: 8px 0 4px 0;'><strong>Pencabutan & Pengalihan Sub-Urusan SDA:</strong></p>
          <ul style='margin: 0; padding-left: 20px; color: #3c4043; font-size: 13px;'>
            <li>Mencabut pembagian urusan bidang PUPR sub urusan Sumber Daya Air terkait kewenangan pengembangan dan pengelolaan sistem irigasi primer dan sekunder (Lampiran huruf C sub urusan SDA).</li>
            <li>Mencabut pembagian urusan pemerintahan bidang ESDM sub urusan geologi (Lampiran huruf CC sub urusan geologi).</li>
          </ul>
        </div>

        <div style='border: 1px solid #dadce0; border-radius: 6px; padding: 12px 14px; background: #fff;'>
          <span style='background: #fce8e6; color: #c5221f; font-weight: bold; padding: 2px 8px; border-radius: 4px; font-size: 12px;'>UU No. 3 Tahun 2020 (Minerba)</span>
          <p style='margin: 8px 0 4px 0;'><strong>Pencabutan Sub-Urusan Mineral & Batubara:</strong></p>
          <p style='margin: 0; color: #3c4043; font-size: 13px;'>Mencabut pembagian urusan pemerintahan bidang ESDM pada sub urusan mineral dan batubara (Lampiran huruf CC).</p>
        </div>
      </div>
    </div>

    <div>
      <h4 style='font-size: 14.5px; text-transform: uppercase; letter-spacing: 0.5px; color: #5f6368; border-bottom: 1px solid #dadce0; padding-bottom: 6px; margin-bottom: 12px;'>
        ⚖️ 3. Implikasi 6 Putusan Mahkamah Konstitusi
      </h4>
      <div style='border: 1px solid #dadce0; border-radius: 6px; overflow: hidden;'>
        <table style='width: 100%; border-collapse: collapse; font-size: 13px;'>
          <thead style='background: #f1f3f4;'>
            <tr>
              <th style='padding: 8px 12px; text-align: left; border-bottom: 1px solid #dadce0; width: 32%;'>No. Putusan MK</th>
              <th style='padding: 8px 12px; text-align: left; border-bottom: 1px solid #dadce0; width: 23%;'>Pasal UU 23/2014</th>
              <th style='padding: 8px 12px; text-align: left; border-bottom: 1px solid #dadce0;'>Substansi & Amar Putusan</th>
            </tr>
          </thead>
          <tbody>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px;'><strong>1. Putusan MK No. 7/PUU-XIII/2015</strong></td>
              <td style='padding: 8px 12px;'>Pasal 158 ayat (1)</td>
              <td style='padding: 8px 12px;'>Membatalkan mekanisme pengisian anggota DPRD Kab/Kota di daerah yang baru dibentuk setelah Pemilu.</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px;'><strong>2. Putusan MK No. 137/PUU-XIII/2015</strong></td>
              <td style='padding: 8px 12px;'>Pasal 251 ayat (2), (3), (4), dan (8)</td>
              <td style='padding: 8px 12px;'>Membatalkan wewenang Gubernur sebagai Wakil Pemerintah Pusat (GWPP) untuk membatalkan Perda Kab/Kota.</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px;'><strong>3. Putusan MK No. 56/PUU-XIV/2016</strong></td>
              <td style='padding: 8px 12px;'>Pasal 251 ayat (1), (4), (5), dan (7)</td>
              <td style='padding: 8px 12px;'>Membatalkan wewenang Mendagri untuk membatalkan Perda Provinsi (pengujian Perda dialihkan murni ke Mahkamah Agung).</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px;'><strong>4. Putusan MK No. 31/PUU-XX/2022</strong></td>
              <td style='padding: 8px 12px;'>Pasal 112 ayat (4)</td>
              <td style='padding: 8px 12px;'>Peresmian Ketua dan Wakil Ketua DPRD Provinsi dengan Keputusan Menteri.</td>
            </tr>
            <tr style='border-bottom: 1px solid #eee;'>
              <td style='padding: 8px 12px;'><strong>5. Putusan MK No. 88/PUU-XXI/2023</strong></td>
              <td style='padding: 8px 12px;'>Pasal 193 ayat (2) huruf i</td>
              <td style='padding: 8px 12px;'>Ketentuan pemberhentian antarwaktu (PAW) anggota DPRD Kab/Kota karena berpindah partai politik.</td>
            </tr>
            <tr>
              <td style='padding: 8px 12px;'><strong>6. Putusan MK No. 135/PUU-XXII/2024</strong></td>
              <td style='padding: 8px 12px;'>Pasal Transisi Pilkada Serentak</td>
              <td style='padding: 8px 12px;'>Pemilihan serentak DPRD Prov/Kab/Kota dan KDH/WKDH dilaksanakan paling singkat 2 tahun atau paling lama 2,5 tahun sejak pelantikan anggota DPR/DPD atau Presiden/Wapres.</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</section>
"""

    tab_button_h3 = "<button class='tab' id='tab-3-semantic' role='tab' data-tab='semantic' aria-controls='pane-3-semantic' aria-selected='false' tabindex='-1' style='color:#137333;font-weight:600;'>✨ Sintesis Semantik</button>"

    # Periksa apakah sudah pernah disuntikkan sebelumnya
    if "data-tab='semantic'" in content:
        print("Tab Sintesis Semantik sudah ada dalam HTML. Melewati penambahan ulang.")
        return 0

    # 1. Sisipkan Tombol Tab setelah tab 'text' pada pg3
    target_needle_btn = "<button class='tab' id='tab-3-text' role='tab' data-tab='text' aria-controls='pane-3-text' aria-selected='true' tabindex='0'>Teks ekstraksi</button>"
    if target_needle_btn not in content:
        print("Error: Needle tombol tab-3-text tidak ditemukan.")
        return 1
    
    content = content.replace(target_needle_btn, target_needle_btn + tab_button_h3)

    # 2. Sisipkan Tabpane setelah pane-3-text
    target_needle_pane = "</section><section class='tabpane' id='pane-3-evidence'"
    if target_needle_pane not in content:
        print("Error: Needle tabpane evidence tidak ditemukan.")
        return 1

    content = content.replace(target_needle_pane, "</section>" + semantic_h3_html + "<section class='tabpane' id='pane-3-evidence'")

    target_file.write_text(content, encoding="utf-8")
    print("✅ Berhasil menyuntikkan Tab Sintesis Semantik ke storage/diff/pengantar-diskusi-uu-23.html")
    return 0

if __name__ == "__main__":
    sys.exit(main())
