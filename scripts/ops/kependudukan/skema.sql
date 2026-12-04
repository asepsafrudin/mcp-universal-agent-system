-- Skema database kependudukan (Fase 0).
-- Sumber data: folder Google Drive "KK" + data_kk.csv.
-- Konvensi: kolom & komentar Bahasa Indonesia, tanggal ISO-8601, NIK/nomor KK 16 digit.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS meta (
    kunci            TEXT PRIMARY KEY,
    nilai            TEXT NOT NULL,
    diperbarui_pada  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Satu baris per berkas sumber (Drive file id sebagai identitas stabil).
CREATE TABLE IF NOT EXISTS dokumen (
    dokumen_id        TEXT PRIMARY KEY,
    nama_berkas       TEXT NOT NULL,
    mime_type         TEXT NOT NULL,
    jenis             TEXT NOT NULL
        CHECK (jenis IN ('KK', 'KTP', 'CSV', 'LAINNYA')),
    jumlah_halaman    INTEGER,
    ukuran_byte       INTEGER,
    md5               TEXT,
    modified_drive    TEXT,
    path_lokal        TEXT,
    metode_ekstraksi  TEXT
        CHECK (metode_ekstraksi IN ('text_layer', 'ocr_doctr', 'ocr_easyocr', 'ocr_tesseract', 'ocr_runpod', 'ocr_gemini', 'csv', 'manual')),
    status_ekstraksi  TEXT NOT NULL DEFAULT 'tertunda'
        CHECK (status_ekstraksi IN ('tertunda', 'sebagian', 'selesai', 'gagal')),
    catatan           TEXT,
    dibuat_pada       TEXT NOT NULL DEFAULT (datetime('now')),
    diperbarui_pada   TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Jejak ekstraksi apa adanya per halaman; tidak pernah ditimpa.
CREATE TABLE IF NOT EXISTS ekstraksi_raw (
    raw_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    dokumen_id      TEXT NOT NULL REFERENCES dokumen(dokumen_id) ON DELETE CASCADE,
    halaman         INTEGER NOT NULL DEFAULT 1,
    jenis_konten    TEXT NOT NULL
        CHECK (jenis_konten IN ('kk', 'ktp', 'teks')),
    metode          TEXT NOT NULL,
    payload_json    TEXT NOT NULL,
    skor_kualitas   REAL,
    dibuat_pada     TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (dokumen_id, halaman, metode)
);

-- Registri KK kanonik hasil konsolidasi (Fase 3).
CREATE TABLE IF NOT EXISTS kk (
    nomor_kk            TEXT PRIMARY KEY CHECK (length(nomor_kk) = 16),
    kepala_keluarga     TEXT,
    alamat              TEXT,
    rt                  TEXT,
    rw                  TEXT,
    desa_kelurahan      TEXT,
    kecamatan           TEXT,
    kabupaten_kota      TEXT,
    provinsi            TEXT,
    kode_pos            TEXT,
    tanggal_dikeluarkan TEXT,
    skor_kualitas       REAL,
    dibuat_pada         TEXT NOT NULL DEFAULT (datetime('now')),
    diperbarui_pada     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS anggota (
    anggota_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    nik                TEXT,
    nama               TEXT NOT NULL,
    jenis_kelamin      TEXT
        CHECK (jenis_kelamin IN ('LAKI-LAKI', 'PEREMPUAN')),
    tempat_lahir       TEXT,
    tanggal_lahir      TEXT,
    agama              TEXT,
    pendidikan         TEXT,
    pekerjaan          TEXT,
    golongan_darah     TEXT,
    status_perkawinan  TEXT,
    tanggal_perkawinan TEXT,
    status_hubungan    TEXT,
    kewarganegaraan    TEXT,
    no_paspor          TEXT,
    no_kitap           TEXT,
    nama_ayah          TEXT,
    nama_ibu           TEXT,
    nomor_kk           TEXT NOT NULL REFERENCES kk(nomor_kk) ON DELETE CASCADE,
    urutan             INTEGER,
    skor_kualitas      REAL,
    sumber_jenis_kelamin TEXT,
    sumber_tanggal_lahir TEXT,
    dibuat_pada        TEXT NOT NULL DEFAULT (datetime('now')),
    diperbarui_pada    TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (nomor_kk, urutan)
);

-- Asal-usul setiap KK kanonik (satu KK bisa muncul di beberapa berkas).
CREATE TABLE IF NOT EXISTS kk_sumber (
    nomor_kk    TEXT NOT NULL REFERENCES kk(nomor_kk) ON DELETE CASCADE,
    dokumen_id  TEXT NOT NULL REFERENCES dokumen(dokumen_id) ON DELETE CASCADE,
    halaman     INTEGER NOT NULL DEFAULT 1,
    peran       TEXT NOT NULL DEFAULT 'utama'
        CHECK (peran IN ('utama', 'duplikat', 'pembanding')),
    PRIMARY KEY (nomor_kk, dokumen_id, halaman)
);

-- Data KTP dari foto (verifikasi silang terhadap anggota).
CREATE TABLE IF NOT EXISTS ktp (
    nik               TEXT PRIMARY KEY CHECK (length(nik) = 16),
    nama              TEXT,
    tempat_lahir      TEXT,
    tanggal_lahir     TEXT,
    jenis_kelamin     TEXT
        CHECK (jenis_kelamin IN ('LAKI-LAKI', 'PEREMPUAN')),
    golongan_darah    TEXT,
    alamat            TEXT,
    rt                TEXT,
    rw                TEXT,
    desa_kelurahan    TEXT,
    kecamatan         TEXT,
    agama             TEXT,
    status_perkawinan TEXT,
    pekerjaan         TEXT,
    kewarganegaraan   TEXT,
    berlaku_sampai    TEXT,
    dokumen_id        TEXT REFERENCES dokumen(dokumen_id),
    skor_kualitas     REAL,
    dibuat_pada       TEXT NOT NULL DEFAULT (datetime('now')),
    diperbarui_pada   TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Temuan validasi; menjadi dasar laporan kualitas, bukan penghapusan diam-diam.
CREATE TABLE IF NOT EXISTS temuan_kualitas (
    temuan_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    dokumen_id   TEXT REFERENCES dokumen(dokumen_id) ON DELETE CASCADE,
    nomor_kk     TEXT,
    nik          TEXT,
    kategori     TEXT NOT NULL
        CHECK (kategori IN (
            'nik_tidak_valid', 'duplikat_nik', 'duplikat_kk', 'field_kosong',
            'konflik_nilai', 'ocr_ragu', 'lainnya'
        )),
    tingkat      TEXT NOT NULL CHECK (tingkat IN ('info', 'peringatan', 'kritis')),
    detail       TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'terbuka'
        CHECK (status IN ('terbuka', 'ditinjau', 'selesai')),
    dibuat_pada  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_anggota_nik        ON anggota(nik);
CREATE INDEX IF NOT EXISTS idx_anggota_nomor_kk   ON anggota(nomor_kk);
CREATE INDEX IF NOT EXISTS idx_kk_kecamatan       ON kk(kecamatan);
CREATE INDEX IF NOT EXISTS idx_kk_desa            ON kk(desa_kelurahan);
CREATE INDEX IF NOT EXISTS idx_temuan_status      ON temuan_kualitas(status, tingkat);
CREATE INDEX IF NOT EXISTS idx_dokumen_status     ON dokumen(status_ekstraksi);
CREATE INDEX IF NOT EXISTS idx_ekstraksi_dokumen  ON ekstraksi_raw(dokumen_id);

CREATE VIEW IF NOT EXISTS v_anggota_lengkap AS
SELECT
    a.anggota_id,
    a.nik,
    a.nama,
    a.jenis_kelamin,
    a.tempat_lahir,
    a.tanggal_lahir,
    a.status_hubungan,
    a.nomor_kk,
    k.kepala_keluarga,
    k.alamat,
    k.rt,
    k.rw,
    k.desa_kelurahan,
    k.kecamatan,
    k.kabupaten_kota,
    k.provinsi
FROM anggota a
JOIN kk k ON k.nomor_kk = a.nomor_kk;

CREATE VIEW IF NOT EXISTS v_ringkasan_kecamatan AS
SELECT
    COALESCE(k.kecamatan, '(tidak diketahui)') AS kecamatan,
    COUNT(DISTINCT k.nomor_kk) AS jumlah_kk,
    COUNT(a.anggota_id)        AS jumlah_anggota
FROM kk k
LEFT JOIN anggota a ON a.nomor_kk = k.nomor_kk
GROUP BY 1;

CREATE VIEW IF NOT EXISTS v_duplikat_nik AS
SELECT
    nik,
    COUNT(*)                   AS jumlah_baris,
    COUNT(DISTINCT nomor_kk)   AS jumlah_kk,
    GROUP_CONCAT(nama, ' | ')  AS nama_terkait
FROM anggota
WHERE nik IS NOT NULL AND nik <> ''
GROUP BY nik
HAVING COUNT(*) > 1;
