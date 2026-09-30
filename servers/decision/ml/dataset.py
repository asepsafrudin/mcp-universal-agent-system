"""
Labeled routing dataset for the Decision Server ML router.

Each sample is (task_text, target_server). The set is intentionally bilingual
(Indonesian + English) because tasks in this hub arrive in both languages, and
it is kept small but *discriminative* so a linear TF-IDF model can separate the
classes meaningfully.

These 100+ samples are the ground truth the model is trained on; the trainer
holds out a stratified split for honest accuracy reporting.
"""
from typing import List, Tuple

LABELED_SAMPLES: List[Tuple[str, str]] = [
    # ------------------------------------------------------------------ core
    ("read file README.md and show its contents", "core"),
    ("baca isi file /home/aseps/MCP/README.md", "core"),
    ("write this content into a new file", "core"),
    ("tulis konten ini ke file config.yaml", "core"),
    ("list all files in the storage directory", "core"),
    ("lihat daftar direktori di folder storage", "core"),
    ("copy this file to the backup folder", "core"),
    ("salin file laporan ke folder arsip", "core"),
    ("move and rename the file to report_final.md", "core"),
    ("pindahkan file ke direktori lain", "core"),
    ("delete the temporary file", "core"),
    ("hapus file sampah di folder tmp", "core"),
    ("grep for the word password inside this project", "core"),
    ("cari teks TODO di semua berkas python", "core"),
    ("run the shell command ls -la", "core"),
    ("jalankan perintah shell untuk cek disk usage", "core"),
    ("validate that this path is safe to access", "core"),
    ("cek apakah path ini diizinkan", "core"),
    ("make an http request to this url and return the body", "core"),
    ("ambillah data dari endpoint http ini", "core"),
    ("who am i and what is the current working directory", "core"),
    ("fokus pada filesystem dan perintah terminal", "core"),

    # ---------------------------------------------------------------- memory
    ("remember that the deployment uses port 3227", "memory"),
    ("ingat fakta ini untuk sesi berikutnya", "memory"),
    ("save this fact to long term memory", "memory"),
    ("simpan memori jangka panjang tentang keputusan arsitektur", "memory"),
    ("recall what we decided about the database last week", "memory"),
    ("cari ingatan lama tentang rotasi kredensial", "memory"),
    ("search my memories for the migration notes", "memory"),
    ("cari di memori tentang konfigurasi mikrotik", "memory"),
    ("list all stored memories in this namespace", "memory"),
    ("tampilkan semua memori di namespace proyek", "memory"),
    ("forget the outdated memory entry", "memory"),
    ("lupakan ingatan yang sudah tidak relevan", "memory"),
    ("quantize this memory to reduce its size", "memory"),
    ("evaluate whether this memory is verified", "memory"),
    ("tandai memori ini sebagai terverifikasi", "memory"),
    ("what do you remember about our previous session", "memory"),
    ("apakah kamu masih mengingat preferensi saya", "memory"),
    ("store this preference permanently", "memory"),

    # ------------------------------------------------------------- knowledge
    ("index the documentation folder so it becomes searchable", "knowledge"),
    ("index dokumen proyek ini ke basis pengetahuan", "knowledge"),
    ("build a retrieval index over the workspace", "knowledge"),
    ("buat indeks pengetahuan dari folder docs", "knowledge"),
    ("semantic search across our knowledge base", "knowledge"),
    ("cari jawaban di basis pengetahuan internal", "knowledge"),
    ("retrieve the most relevant passages about WAL mode", "knowledge"),
    ("temukan bagian dokumen yang membahas embedding", "knowledge"),
    ("reindex this project from scratch", "knowledge"),
    ("bangun ulang indeks pengetahuan proyek", "knowledge"),
    ("forget the knowledge for this project", "knowledge"),
    ("hapus indeks pengetahuan proyek lama", "knowledge"),
    ("how many chunks are indexed for this project", "knowledge"),
    ("statistik basis pengetahuan kita berapa", "knowledge"),
    ("rag search over the internal corpus", "knowledge"),
    ("lakukan pencarian hybrid pada dokumen internal", "knowledge"),

    # ---------------------------------------------------------------- skills
    ("register this prompt pattern as a reusable skill", "skills"),
    ("daftarkan prosedur ini sebagai skill", "skills"),
    ("recall a skill for setting up sqlite wal mode", "skills"),
    ("cari skill yang cocok untuk tugas ini", "skills"),
    ("list all registered skills in this namespace", "skills"),
    ("tampilkan daftar skill yang tersedia", "skills"),
    ("load the frontend developer skill definition", "skills"),
    ("muat template prompt untuk skill mikrotik", "skills"),
    ("update the description of this skill", "skills"),
    ("ubah isi template skill ini", "skills"),
    ("delete the obsolete skill", "skills"),
    ("hapus skill yang sudah usang", "skills"),
    ("bulk load skills from the registry directory", "skills"),
    ("impor semua definisi skill dari folder registry", "skills"),
    ("which reusable workflow fits this task", "skills"),
    ("skill apa yang harus saya pakai untuk ini", "skills"),

    # -------------------------------------------------------------- document
    ("extract text from this scanned pdf", "document"),
    ("ekstrak teks dari gambar hasil scan", "document"),
    ("run ocr on this document image", "document"),
    ("lakukan ocr pada berkas pdf ini", "document"),
    ("parse this document into markdown with structure", "document"),
    ("ubah dokumen ini menjadi markdown berstruktur", "document"),
    ("read the text in this photo of a form", "document"),
    ("baca tulisan pada lembar disposisi ini", "document"),
    ("extract the table content from this pdf", "document"),
    ("ambil isi tabel dari dokumen pdf tersebut", "document"),
    ("what does this scanned letter say", "document"),
    ("transkrip isi surat yang dipindai ini", "document"),
    ("convert this image to searchable text", "document"),
    ("ubah gambar dokumen ini jadi teks", "document"),

    # ---------------------------------------------------------------- bridge
    ("send an email to the team about the audit", "bridge"),
    ("kirim email ke pimpinan soal laporan", "bridge"),
    ("list my recent gmail messages", "bridge"),
    ("lihat pesan gmail terbaru", "bridge"),
    ("send a telegram message to myself", "bridge"),
    ("kirim pesan telegram ke chat admin", "bridge"),
    ("ask gemini to summarize this text", "bridge"),
    ("minta gemini menjelaskan konsep ini", "bridge"),
    ("run google vision ocr on this image", "bridge"),
    ("pakai vision api untuk membaca gambar", "bridge"),
    ("check the mikrotik router identity", "bridge"),
    ("cek identitas dan versi router mikrotik", "bridge"),
    ("ping a host from the router", "bridge"),
    ("jalankan perintah ssh ke router", "bridge"),
    ("export the routeros configuration", "bridge"),
    ("lihat resource cpu dan memori router", "bridge"),
    ("what is the current router uptime", "bridge"),
    ("kirim ringkasan harian lewat chat", "bridge"),

    # ------------------------------------------------ core (expanded)
    ("show me the directory tree of this project", "core"),
    ("tampilkan struktur folder proyek ini", "core"),
    ("create a new folder called reports", "core"),
    ("buat direktori baru bernama logs", "core"),
    ("append this line to the end of the file", "core"),
    ("open and return the raw bytes of this file", "core"),
    ("cek apakah file ini ada dan berapa ukurannya", "core"),
    ("find every python file larger than one megabyte", "core"),
    ("temukan semua berkas json di folder config", "core"),
    ("execute a safe read only terminal command", "core"),
    ("apakah perintah shell ini masuk whitelist", "core"),
    ("download the page at this url and save it", "core"),
    ("escape and clean this string before use", "core"),
    ("hitung hash sha256 dari file ini", "core"),
    ("set the file permission to read only", "core"),
    ("rename all files in this folder with a prefix", "core"),
    ("cek kepemilikan file di workspace", "core"),
    ("print the last twenty lines of this log", "core"),

    # ---------------------------------------------- memory (expanded)
    ("note this down so you can use it later", "memory"),
    ("catat preferensi ini supaya diingat", "memory"),
    ("persist this context between sessions", "memory"),
    ("simpan konteks ini antar sesi", "memory"),
    ("what did we conclude about the port conflict", "memory"),
    ("apa keputusan kita soal port registry", "memory"),
    ("retrieve the memory about credential rotation", "memory"),
    ("ambil memori tentang audit keamanan", "memory"),
    ("prune memories that are no longer useful", "memory"),
    ("bersihkan memori yang sudah kedaluwarsa", "memory"),
    ("mark this memory as rejected", "memory"),
    ("ubah status validasi memori ini", "memory"),
    ("compress this memory to save space", "memory"),
    ("ringkas memori ini agar lebih hemat", "memory"),
    ("show my stored preferences", "memory"),
    ("tampilkan preferensi saya yang tersimpan", "memory"),
    ("how many memories exist in this namespace", "memory"),
    ("berapa jumlah memori di namespace ini", "memory"),

    # ------------------------------------------- knowledge (expanded)
    ("make this repository searchable by meaning", "knowledge"),
    ("buat repo ini bisa dicari berdasarkan makna", "knowledge"),
    ("harvest and chunk the source files", "knowledge"),
    ("potong dan indeks berkas sumber proyek", "knowledge"),
    ("find documents about sqlite wal concurrency", "knowledge"),
    ("cari dokumen yang membahas migrasi database", "knowledge"),
    ("what does our knowledge base say about embeddings", "knowledge"),
    ("apa isi basis pengetahuan soal vector search", "knowledge"),
    ("refresh the index after the files changed", "knowledge"),
    ("perbarui indeks karena berkas berubah", "knowledge"),
    ("drop the index for the old project", "knowledge"),
    ("buang indeks proyek yang sudah tidak dipakai", "knowledge"),
    ("hybrid retrieval over the indexed corpus", "knowledge"),
    ("gabungkan pencarian kata kunci dan semantik", "knowledge"),
    ("which files have been indexed so far", "knowledge"),
    ("berkas mana saja yang sudah terindeks", "knowledge"),
    ("answer this question using our internal documents", "knowledge"),
    ("jawab pertanyaan ini dari dokumen internal", "knowledge"),

    # ---------------------------------------------- skills (expanded)
    ("turn this workflow into a reusable skill", "skills"),
    ("jadikan alur kerja ini sebuah skill", "skills"),
    ("save this as a procedural memory pattern", "skills"),
    ("simpan pola prosedur ini supaya bisa dipakai ulang", "skills"),
    ("find a skill that matches this request", "skills"),
    ("temukan skill yang relevan dengan permintaan ini", "skills"),
    ("show me the prompt template of this skill", "skills"),
    ("tampilkan template prompt dari skill tersebut", "skills"),
    ("change the triggers of this skill", "skills"),
    ("ubah pemicu pada skill ini", "skills"),
    ("remove the skill we no longer use", "skills"),
    ("hapus skill yang tidak dipakai lagi", "skills"),
    ("import skill definitions from yaml files", "skills"),
    ("muat definisi skill dari berkas yaml", "skills"),
    ("which procedure should i follow for this", "skills"),
    ("prosedur mana yang tepat untuk tugas ini", "skills"),
    ("bump the version of this skill", "skills"),
    ("daftarkan ulang skill ini dengan versi baru", "skills"),

    # -------------------------------------------- document (expanded)
    ("read the contents of this invoice image", "document"),
    ("baca isi gambar faktur ini", "document"),
    ("turn this scanned letter into editable text", "document"),
    ("ubah surat hasil pindai menjadi teks", "document"),
    ("pull the tables out of this multi page pdf", "document"),
    ("ambil tabel dari pdf yang banyak halaman", "document"),
    ("what text is written on this form", "document"),
    ("teks apa yang tertulis pada formulir ini", "document"),
    ("extract handwriting from this disposition sheet", "document"),
    ("baca coretan dan disposisi pada lembar ini", "document"),
    ("process this pdf and keep the heading structure", "document"),
    ("proses pdf ini dan pertahankan struktur judul", "document"),
    ("recognize the characters in this photo", "document"),
    ("kenali karakter pada gambar dokumen ini", "document"),
    ("is this document a scan or digital text", "document"),
    ("apakah dokumen ini hasil scan atau teks digital", "document"),

    # ---------------------------------------------- bridge (expanded)
    ("email the summary to the distribution list", "bridge"),
    ("kirim ringkasan ke daftar distribusi lewat email", "bridge"),
    ("fetch the unread messages from my inbox", "bridge"),
    ("ambil pesan yang belum dibaca dari kotak masuk", "bridge"),
    ("notify me on telegram when this finishes", "bridge"),
    ("beri tahu saya di telegram saat selesai", "bridge"),
    ("summarize this with a language model", "bridge"),
    ("minta model bahasa meringkas teks ini", "bridge"),
    ("extract text using the cloud vision service", "bridge"),
    ("pakai layanan vision untuk mengekstrak teks", "bridge"),
    ("log in to the router and show the interface list", "bridge"),
    ("tampilkan daftar interface pada perangkat jaringan", "bridge"),
    ("run an arbitrary rest call against the router", "bridge"),
    ("jalankan perintah ssh untuk ekspor konfigurasi", "bridge"),
    ("check whether the tunnel to the router is up", "bridge"),
    ("cek status koneksi ke perangkat jaringan", "bridge"),
    ("send this notification to the chat channel", "bridge"),
    ("kirim pemberitahuan ke kanal chat", "bridge"),

    # --------------------------- core: reading files/config/logs (disambiguation)
    ("bacakan isi berkas konfigurasi ini", "core"),
    ("tampilkan isi file konfigurasi aplikasi", "core"),
    ("lihat isi berkas log terakhir", "core"),
    ("show me the contents of this config file", "core"),
    ("open the settings file and print it", "core"),
    ("buka berkas pengaturan lalu tampilkan isinya", "core"),
    ("read this environment file and show the keys", "core"),
    ("baca berkas json ini dan tampilkan isinya", "core"),
    ("file konfigurasi mana yang mengatur port", "core"),
    ("ubah isi berkas konfigurasi ini", "core"),
]


def texts_and_labels() -> Tuple[List[str], List[str]]:
    """Split the dataset into parallel (texts, labels) lists."""
    texts = [t for t, _ in LABELED_SAMPLES]
    labels = [label for _, label in LABELED_SAMPLES]
    return texts, labels


def dataset_stats() -> dict:
    """Per-class sample counts (useful for honest model reporting)."""
    counts: dict = {}
    for _, label in LABELED_SAMPLES:
        counts[label] = counts.get(label, 0) + 1
    return {"total": len(LABELED_SAMPLES), "per_class": counts}
