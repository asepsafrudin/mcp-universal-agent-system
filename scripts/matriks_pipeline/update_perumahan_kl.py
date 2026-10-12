import json

def update_perumahan_kl():
    matriks_path = '/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json'
    with open(matriks_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    for bidang in data.get('data_komparasi', []):
        if bidang.get('kode') == 'D' or 'PERUMAHAN' in bidang.get('nama_bidang', '').upper():
            # Update usulan_kl_bidang
            bidang['usulan_kl_bidang'] = [
                {
                    'instansi': 'Kementerian Perumahan dan Kawasan Permukiman (Kementerian PKP)',
                    'subfolder': 'Kementerian Perumahan',
                    'file_name': 'Copy of Bagi Usulan Masukan Terkait Rencana Revisi UU No 23 Tahun 2014 tentang Pemerintah Daerah.pdf',
                    'file_id': '1nnTxOBYeIhe_bFqTv1m3GcfcI__z2re2',
                    'file_url': 'https://drive.google.com/file/d/1nnTxOBYeIhe_bFqTv1m3GcfcI__z2re2/view',
                    'nomor_surat': 'PR.01.01-PA/005 (17 Februari 2025)',
                    'bidang_nama_asli': 'PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERUMAHAN DAN KAWASAN PERMUKIMAN',
                    'bidang_kode': 'D',
                    'substansi': 'Sub-Urusan 1: Perumahan — Desentralisasi Kewenangan Penyediaan Rumah MBR ke Daerah Provinsi & Kab/Kota (Asta Cita Prioritas ke-13)',
                    'permasalahan': 'Mengacu pada Lampiran UU 23/2014 Huruf D angka 1, penyediaan rumah bagi Masyarakat Berpenghasilan Rendah (MBR) saat ini eksklusif hanya menjadi wewenang Pemerintah Pusat. Hal ini membatasi keterlibatan dan alokasi APBD Daerah Provinsi dan Kabupaten/Kota dalam mempercepat pemenuhan target pembangunan hunian layak terjangkau sesuai Program Prioritas ke-13 Presiden RI.',
                    'rekomendasi': '[USULAN KEWENANGAN BARU / TULISAN MIRING] Merevisi Matriks Lampiran Huruf D dengan menambahkan norma kewenangan baru bertulisan miring: 1) Daerah Provinsi (huruf a tambahan): "Penyediaan rumah bagi masyarakat berpenghasilan rendah (MBR)". 2) Daerah Kabupaten/Kota (huruf a tambahan): "Penyediaan rumah bagi masyarakat berpenghasilan rendah (MBR)".',
                    'keterangan': 'Usulan resmi K/L (Surat Kementerian PKP No. PR.01.01-PA/005 tanggal 17 Februari 2025). Tulisan miring pada tabel halaman 2 menandai penambahan kewenangan baru bagi Provinsi dan Kabupaten/Kota.',
                    'is_usulan_baru_miring': True
                }
            ]
            print(f"Updated usulan_kl_bidang for Bidang {bidang['nama_bidang']}")
            break

    with open(matriks_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print('[SUCCESS] Matriks Komparasi JSON updated with Kementerian PKP italic proposal details.')

if __name__ == '__main__':
    update_perumahan_kl()
