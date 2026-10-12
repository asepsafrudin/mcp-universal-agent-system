import json

def inject_natuna_proposals():
    matriks_path = '/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json'
    with open(matriks_path, 'r', encoding='utf-8') as f:
        matriks_data = json.load(f)

    natuna_meta = {
        'daerah': 'Kabupaten Natuna',
        'filename': 'Penyampaian usulan dan masuk UU 23.pdf',
        'format': 'PDF',
        'file_id': '1ofUHT-L53PMsp-GJnNRU8OmRHmiKpspm',
        'size': '2.27 MB',
        'pages_or_paragraphs': 9,
        'gdrive_view_url': 'https://drive.google.com/file/d/1ofUHT-L53PMsp-GJnNRU8OmRHmiKpspm/view?usp=sharing',
        'gdrive_download_url': 'https://drive.google.com/uc?id=1ofUHT-L53PMsp-GJnNRU8OmRHmiKpspm&export=download',
        'local_path': '/home/aseps/MCP/storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/Kab. Natuna/Penyampaian usulan dan masuk UU 23.pdf'
    }

    # Proposas by domain
    # 1. Kelautan dan Perikanan
    natuna_kelautan = [
        {
            'daerah': 'Kabupaten Natuna',
            'daerah_nama': 'Kabupaten Natuna (Kepulauan Riau)',
            'file_name': natuna_meta['filename'],
            'file_id': natuna_meta['file_id'],
            'file_url': natuna_meta['gdrive_view_url'],
            'bidang_nama_asli': 'KELAUTAN DAN PERIKANAN',
            'substansi': 'Kewenangan Pengelolaan Laut 0–7 Mil Laut bagi Kabupaten/Kota Berciri Kepulauan (Pasal 27 & 28)',
            'permasalahan': 'UU 23/2014 menarik seluruh kewenangan laut 0-12 mil ke Provinsi, sehingga Kabupaten Kepulauan dan Perbatasan terdepan kehilangan kendali atas pengawasan laut, perlindungan nelayan kecil, dan pengelolaan pesisir terdekat.',
            'rekomendasi': '[USULAN NORMA BARU KEPULAUAN] 1) Kabupaten/Kota Kepulauan berwenang mengelola wilayah laut 0 s.d. 7 mil laut dari garis pantai pulau terluar ke arah laut lepas. 2) Meliputi pemberdayaan nelayan kecil, pengelolaan perikanan skala kecil, tambatan perahu/pelabuhan perikanan lokal, konservasi pesisir & pulau kecil, serta wisata bahari. 3) Kewenangan Provinsi disesuaikan menjadi 7 s.d. 20 mil laut.',
            'keterangan': 'Surat Bupati Natuna No. 500.10.16/278/BAPPERIDA-UP4/VII/2026 tanggal 1 Juli 2026 (Tabel Halaman 4-6).',
            'is_usulan_baru_merah': False,
            'source_metadata': natuna_meta
        }
    ]

    # 2. Pangan & Pertanian
    natuna_pangan = [
        {
            'daerah': 'Kabupaten Natuna',
            'daerah_nama': 'Kabupaten Natuna (Kepulauan Riau)',
            'file_name': natuna_meta['filename'],
            'file_id': natuna_meta['file_id'],
            'file_url': natuna_meta['gdrive_view_url'],
            'bidang_nama_asli': 'PANGAN',
            'substansi': 'Kebijakan Afirmatif Pangan & Pertanian Daerah Kepulauan & Perbatasan (Pasal 13A Baru)',
            'permasalahan': 'Kabupaten kepulauan dan perbatasan memiliki kerentanan tinggi terhadap gangguan rantai pasok pangan, tingginya biaya logistik antarpulau, dan keterbatasan infrastruktur pertanian.',
            'rekomendasi': '[USULAN PASAL 13A BARU] Pemerintah Pusat memberikan kebijakan afirmatif: pendanaan khusus APBN, subsidi distribusi pangan antarpulau, penyediaan cadangan pangan pemda, dan bantuan sarana produksi berbasis indeks kemahalan wilayah.',
            'keterangan': 'Surat Bupati Natuna No. 500.10.16/278/BAPPERIDA-UP4/VII/2026 (Tabel Halaman 3-4).',
            'is_usulan_baru_merah': False,
            'source_metadata': natuna_meta
        }
    ]

    # 3. Tenaga Kerja
    natuna_naker = [
        {
            'daerah': 'Kabupaten Natuna',
            'daerah_nama': 'Kabupaten Natuna (Kepulauan Riau)',
            'file_name': natuna_meta['filename'],
            'file_id': natuna_meta['file_id'],
            'file_url': natuna_meta['gdrive_view_url'],
            'bidang_nama_asli': 'TENAGA KERJA',
            'substansi': 'Kewenangan Pengawasan Ketenagakerjaan (Wasnaker) & K3 di Kabupaten Kepulauan Perbatasan',
            'permasalahan': 'Rentang kendali pengawas ketenagakerjaan Provinsi sangat jauh dari pulau-pulau terdepan sehingga pengawasan norma kerja dan keselamatan kerja (K3) pada perusahaan di Natuna tidak optimal.',
            'rekomendasi': 'Menambahkan kewenangan Pemerintah Kabupaten/Kota Kepulauan untuk melaksanakan pengawasan ketenagakerjaan dan membentuk Jabatan Fungsional Pengawas Ketenagakerjaan (Wasnaker) terhadap perusahaan di wilayahnya sesuai NSPK.',
            'keterangan': 'Surat Bupati Natuna (Tabel Halaman 9 Poin 13).',
            'is_usulan_baru_merah': False,
            'source_metadata': natuna_meta
        }
    ]

    # 4. Lintas Urusan / Kelembagaan / Fiskal
    natuna_lintas = [
        {
            'daerah': 'Kabupaten Natuna',
            'daerah_nama': 'Kabupaten Natuna (Kepulauan Riau)',
            'file_name': natuna_meta['filename'],
            'file_id': natuna_meta['file_id'],
            'file_url': natuna_meta['gdrive_view_url'],
            'bidang_nama_asli': 'LINTAS URUSAN / KELEMBAGAAN / SPM / SIPD',
            'substansi': 'Alokasi Dana Percepatan Pembangunan Khusus 8 Kabupaten Perbatasan NKRI & Otonomi Khusus Perbatasan (Pasal 361)',
            'permasalahan': 'Belum terdapat pendanaan khusus di luar DAU/DAK bagi kabupaten kepulauan yang berbatasan langsung dengan negara lain melalui laut.',
            'rekomendasi': '[USULAN PASAL 361 & BAB XVIA] Pemerintah Pusat mengalokasikan Dana Khusus Percepatan Pembangunan Perbatasan bagi 8 Kabupaten Terdepan: 1) Natuna, 2) Anambas, 3) Sangihe, 4) Talaud, 5) Maluku Barat Daya, 6) Kepulauan Aru, 7) Pulau Morotai, 8) Halmahera Selatan.',
            'keterangan': 'Surat Bupati Natuna (Tabel Halaman 7-8 Poin 9-11).',
            'is_usulan_baru_merah': False,
            'source_metadata': natuna_meta
        },
        {
            'daerah': 'Kabupaten Natuna',
            'daerah_nama': 'Kabupaten Natuna (Kepulauan Riau)',
            'file_name': natuna_meta['filename'],
            'file_id': natuna_meta['file_id'],
            'file_url': natuna_meta['gdrive_view_url'],
            'bidang_nama_asli': 'LINTAS URUSAN / KELEMBAGAAN / SPM / SIPD',
            'substansi': 'Keadilan Bagi Hasil Pemanfaatan Ruang Laut & Aset Negara (Pasal 285)',
            'permasalahan': 'Kabupaten lokasi aset strategis nasional dan pemanfaatan ruang laut belum memperoleh bagian bagi hasil PNBP yang proporsional.',
            'rekomendasi': '[USULAN PASAL 285 AYAT 3-4] Pemerintah Daerah kepulauan memperoleh bagian hasil yang proporsional dari pemanfaatan aset negara dan ruang laut di wilayah administrasinya yang diprioritaskan untuk percepatan pembangunan daerah kepulauan.',
            'keterangan': 'Surat Bupati Natuna (Tabel Halaman 7 Poin 8).',
            'is_usulan_baru_merah': False,
            'source_metadata': natuna_meta
        },
        {
            'daerah': 'Kabupaten Natuna',
            'daerah_nama': 'Kabupaten Natuna (Kepulauan Riau)',
            'file_name': natuna_meta['filename'],
            'file_id': natuna_meta['file_id'],
            'file_url': natuna_meta['gdrive_view_url'],
            'bidang_nama_asli': 'LINTAS URUSAN / KELEMBAGAAN / SPM / SIPD',
            'substansi': 'Kepastian Hukum Hibah & Bantuan Operasional Pendidikan Keagamaan, MTQ & Insentif Guru Agama (Pasal 10 Penjelasan)',
            'permasalahan': 'Urusan agama yang merupakan urusan absolut pusat sering menimbulkan keraguan audit bagi Pemda dalam menyalurkan bantuan operasional rumah ibadah dan insentif guru agama.',
            'rekomendasi': '[USULAN PENJELASAN PASAL 10] Penegasan bahwa Daerah berwenang memberikan hibah, bantuan operasional, dan insentif untuk kegiatan keagamaan (MTQ, bantuan rumah ibadah, insentif pendidik non-formal keagamaan).',
            'keterangan': 'Surat Bupati Natuna (Tabel Halaman 6-7 Poin 7).',
            'is_usulan_baru_merah': False,
            'source_metadata': natuna_meta
        }
    ]

    total_injected = 0

    for bidang in matriks_data.get('data_komparasi', []):
        nama = bidang.get('nama_bidang', '').upper()
        kode = bidang.get('kode', '')
        
        target_proposals = []
        if 'KELAUTAN' in nama:
            target_proposals = natuna_kelautan
        elif 'PANGAN' in nama:
            target_proposals = natuna_pangan
        elif 'TENAGA KERJA' in nama:
            target_proposals = natuna_naker
        elif 'LINTAS' in nama or kode == 'LINTAS':
            target_proposals = natuna_lintas

        if target_proposals:
            if 'dokumen_sumber_gdrive' not in bidang:
                bidang['dokumen_sumber_gdrive'] = []
            
            existing_doc_files = [d.get('file_name') or d.get('filename') for d in bidang['dokumen_sumber_gdrive']]
            if natuna_meta['filename'] not in existing_doc_files:
                bidang['dokumen_sumber_gdrive'].append({
                    'instansi': natuna_meta['daerah'],
                    'daerah': natuna_meta['daerah'],
                    'file_name': natuna_meta['filename'],
                    'filename': natuna_meta['filename'],
                    'file_id': natuna_meta['file_id'],
                    'url': natuna_meta['gdrive_view_url'],
                    'gdrive_view_url': natuna_meta['gdrive_view_url'],
                    'gdrive_download_url': natuna_meta['gdrive_download_url'],
                    'local_path': natuna_meta['local_path'],
                    'format': natuna_meta['format'],
                    'size': natuna_meta['size']
                })

            if 'usulan_daerah_bidang' not in bidang:
                bidang['usulan_daerah_bidang'] = []

            # Append proposals
            for p in target_proposals:
                bidang['usulan_daerah_bidang'].append(p)
                total_injected += 1
            print(f"Added {len(target_proposals)} Natuna proposals to Bidang {nama}")

    # Update metadata
    total_usulan_daerah = sum(len(b.get('usulan_daerah_bidang', [])) for b in matriks_data.get('data_komparasi', []))
    matriks_data['metadata']['total_usulan_daerah'] = total_usulan_daerah

    with open(matriks_path, 'w', encoding='utf-8') as f:
        json.dump(matriks_data, f, indent=2, ensure_ascii=False)

    print(f'[SUCCESS] Injected {total_injected} Natuna proposals into Matriks Master JSON! Total usulan daerah: {total_usulan_daerah}')

if __name__ == '__main__':
    inject_natuna_proposals()
