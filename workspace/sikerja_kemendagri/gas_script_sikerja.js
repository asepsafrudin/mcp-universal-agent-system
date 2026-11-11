/**
 * Membuat menu khusus di Google Sheets saat file dibuka
 */
function onOpen() {
  var ui = SpreadsheetApp.getUi();
  ui.createMenu('🤖 Asisten AI (Groq)')
    .addItem('Proses Baris Kosong', 'prosesLaporanGroq')
    .addSeparator()
    .addItem('Uji Koneksi Groq', 'ujiKoneksiGroq')
    .addItem('Cek Model Tersedia (Available Models)', 'cekAvailableModelsGroq')
    .addToUi();
}

// ⚠️ MASUKKAN GROQ API KEY ANDA DI SINI
var GROQ_API_KEY = 'groq_api_key';

/**
 * FUNGSI PENGECEKAN: Mengambil dan menampilkan daftar model yang tersedia/aktif di Groq
 */
function cekAvailableModelsGroq() {
  var ui = SpreadsheetApp.getUi();
  var url = 'https://api.groq.com/openai/v1/models';

  var options = {
    "method": "get",
    "headers": {
      "Authorization": "Bearer " + GROQ_API_KEY
    },
    "muteHttpExceptions": true
  };

  try {
    var response = UrlFetchApp.fetch(url, options);
    var statusCode = response.getResponseCode();
    var responseText = response.getContentText();
    var json = JSON.parse(responseText);

    if (statusCode === 200 && json.data && json.data.length > 0) {
      // Ambil ID model dan urutkan secara alfabetis
      var modelList = json.data
        .filter(function(m) { return m.active !== false; }) // Filter model yang aktif
        .map(function(m) { return "• " + m.id; })
        .sort();

      Logger.log("Model tersedia (" + modelList.length + " model):\n" + modelList.join("\n"));

      // Tampilkan popup ringkasan ke user
      var pesan = "✅ DAFTAR MODEL AKTIF DI GROQ (" + modelList.length + " model ditemukan):\n\n" +
                  modelList.slice(0, 15).join("\n") +
                  (modelList.length > 15 ? "\n...dan " + (modelList.length - 15) + " model lainnya (cek Execution Log)." : "") +
                  "\n\nModel default yang digunakan script: llama-3.3-70b-versatile";

      ui.alert(pesan);
    } else {
      ui.alert("❌ GAGAL MENGAMBIL DAFTAR MODEL (Status " + statusCode + "):\n\n" + 
               (json.error ? json.error.message : responseText));
    }
  } catch (err) {
    ui.alert("❌ Terjadi Kesalahan:\n\n" + err.toString());
  }
}

/**
 * FUNGSI PENGUJIAN: Memastikan API Key Groq aktif dan berfungsi normal
 */
function ujiKoneksiGroq() {
  var ui = SpreadsheetApp.getUi();
  var url = 'https://api.groq.com/openai/v1/chat/completions';

  var payload = {
    "model": "openai/gpt-oss-120b",
    "messages": [
      {"role": "user", "content": "Jawab hanya dengan kata: 'Koneksi Groq Berhasil'."}
    ],
    "max_tokens": 20
  };

  var options = {
    "method": "post",
    "contentType": "application/json",
    "headers": {"Authorization": "Bearer " + GROQ_API_KEY},
    "payload": JSON.stringify(payload),
    "muteHttpExceptions": true
  };

  try {
    var response = UrlFetchApp.fetch(url, options);
    var statusCode = response.getResponseCode();
    var responseText = response.getContentText();
    var json = JSON.parse(responseText);

    if (statusCode === 200 && json.choices && json.choices.length > 0) {
      ui.alert("✅ KONEKSI BERHASIL!\n\nBalasan Groq: " + json.choices[0].message.content.trim());
    } else {
      ui.alert("❌ GAGAL (Status " + statusCode + "):\n\n" + (json.error ? json.error.message : responseText));
    }
  } catch (err) {
    ui.alert("❌ Kesalahan Script:\n\n" + err.toString());
  }
}

/**
 * FUNGSI UTAMA: Memproses baris laporan secara massal
 */
function prosesLaporanGroq() {
  var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
  var lastRow = sheet.getLastRow();

  if (lastRow < 2) {
    SpreadsheetApp.getUi().alert("Tidak ada data untuk diproses.");
    return;
  }

  var ui = SpreadsheetApp.getUi();
  var diproses = 0;
  var errorCount = 0;

  // Baca seluruh data kolom A sampai E sekaligus
  var rangeData = sheet.getRange(2, 1, lastRow - 1, 5);
  var values = rangeData.getValues();

  for (var idx = 0; idx < values.length; idx++) {
    var rowNumber = idx + 2;
    var uraianTugas = values[idx][0] ? values[idx][0].toString().trim() : "";
    var keterangan  = values[idx][3] ? values[idx][3].toString().trim() : "";
    var perbaikan   = values[idx][4] ? values[idx][4].toString().trim() : "";

    // Hanya proses baris yang memiliki 'Keterangan Pekerjaan' (Kolom D)
    if (keterangan !== "") {
      var butuhKolomA = (!uraianTugas || uraianTugas.indexOf("Error") !== -1);
      var butuhKolomE = (!perbaikan || perbaikan.indexOf("Error") !== -1);

      if (butuhKolomA || butuhKolomE) {
        var hasil = panggilGroqAI(keterangan, uraianTugas);

        if (hasil.error) {
          if (butuhKolomA) sheet.getRange(rowNumber, 1).setValue(hasil.error);
          if (butuhKolomE) sheet.getRange(rowNumber, 5).setValue(hasil.error);
          errorCount++;
        } else {
          if (butuhKolomA) sheet.getRange(rowNumber, 1).setValue(hasil.uraianTugas);
          if (butuhKolomE) sheet.getRange(rowNumber, 5).setValue(hasil.perbaikan);
          diproses++;
        }

        SpreadsheetApp.flush();
        Utilities.sleep(1500); // Jeda 1,5 detik per baris
      }
    }
  }

  if (errorCount > 0) {
    ui.alert('⚠️ Proses selesai dengan ' + errorCount + ' sel error. Silakan coba jalankan kembali nanti.');
  } else if (diproses > 0) {
    ui.alert('✅ Selesai! Berhasil memproses ' + diproses + ' baris data.');
  } else {
    ui.alert('✅ Semua baris data sudah terisi lengkap.');
  }
}

/**
 * Helper: Memanggil Groq API untuk menghasilkan Uraian Tugas & Perbaikan dalam format JSON
 * Telah disempurnakan dengan logika pemetaan tugas presisi dan standarisasi output.
 */
function panggilGroqAI(keteranganPekerjaan, uraianTugasExisting) {
  var url = 'https://api.groq.com/openai/v1/chat/completions';
  
  var daftarTugas = [
    "Memeriksa, mengagendakan, dan menyimpan surat masuk atau nota dinas di lingkungan badan",
    "Menyusun laporan operasional yang meliputi kinerja, pengeluaran, dan pencapaian tujuan",
    "Mengumpulkan, menganalisis, dan mengevaluasi data pelayanan operasional sesuai prosedur untuk menyusun laporan",
    "Meminta data dan informasi terkait program/rencana dan kegiatan",
    "Menentukan teknis penyusunan laporan pelaksanaan tugas",
    "Melakukan tata kelola layanan teknis sesuai dengan prosedur dan ketentuan yang berlaku",
    "Melaksanakan tugas kedinasan lain yang diberikan oleh atasan baik secara tertulis maupun lisan",
    "Melaksanakan tugas kedinasan lain sesuai perintah pimpinan"
  ];
  
  var listTugas = daftarTugas.map(function(t) { return "- " + t; }).join("\n");
  
  var systemPrompt = 
    "Anda adalah asisten kepegawaian Kementerian Dalam Negeri yang bertugas menyusun logbook kinerja (Sikerja) yang presisi.\n" +
    "Tugas Anda menerima 'Keterangan Pekerjaan' lalu menghasilkan output format JSON valid dengan 2 kunci:\n\n" +
    
    "1. 'uraian_tugas': Pilih SATU kalimat yang persis sama dari daftar tugas berikut:\n" + listTugas + "\n" +
    "   Aturan Pemetaan Uraian Tugas:\n" +
    "   - Undangan / Surat Masuk -> 'Memeriksa, mengagendakan, dan menyimpan surat masuk...'\n" +
    "   - Rapat Koordinasi / Menyiapkan bahan / Harmonisasi -> 'Mengumpulkan, menganalisis, dan mengevaluasi data pelayanan operasional...'\n" +
    "   - Nota Dinas / Pembahasan DIM RUU / Tugas spesifik lainnya -> 'Melaksanakan tugas kedinasan lain yang diberikan oleh atasan...'\n" +
    "   - Rekapitulasi / Laporan berkala -> 'Menyusun laporan operasional yang meliputi kinerja...'\n\n" +
    
    "2. 'perbaikan': Tulis ulang 'Keterangan Pekerjaan' menjadi kalimat aktif formal birokrasi (EYD) dengan aturan KETAT berikut:\n" +
    "   a. Pola Kalimat Berdasarkan Konteks:\n" +
    "      - Jika 'Nota Dinas...' -> Awali dengan 'Menyusun rancangan nota dinas perihal...'\n" +
    "      - Jika 'Undangan...' -> Awali dengan 'Memeriksa, mengagendakan, dan menyimpan surat masuk/undangan...'\n" +
    "      - Jika 'Pelaksanaan Rapat Koordinasi...' (Rakor besar/Renja/Antar Komponen) -> Awali dengan 'Menyiapkan bahan dalam rangka rapat koordinasi...'\n" +
    "      - Jika 'Pelaksanaan Rapat Harmonisasi / Pembahasan...' (Rapat teknis/RUU) -> Awali dengan 'Melaksanakan rapat...' atau 'Melaksanakan pembahasan...'\n" +
    "   b. Jabarkan Singkatan (WAJIB): Ubah singkatan menjadi kepanjangan resminya (Contoh: 'Kemendagri' -> 'Kementerian Dalam Negeri', 'Kemenkumham' -> 'Kementerian Hukum dan HAM', 'TA' -> 'Tahun Anggaran').\n" +
    "   c. Format Waktu & Tanda Kurung: Hilangkan tanda kurung. Ubah '(Hari Ke-1)' menjadi 'pada hari pertama', '(Hari Ke-2)' menjadi 'pada hari kedua', dst. Lebur tanggal di dalam kurung menjadi kalimat utuh di akhir.\n\n" +
    
    "CONTOH ACUAN (FEW-SHOT):\n" +
    "- Input: 'Nota Dinas Direktur SUPD IV ke Mendagri terkait Penyampaian Rancangan SE SPPG Satgas MBG'\n" +
    "  Output perbaikan: 'Menyusun rancangan nota dinas perihal penyampaian Rancangan Surat Edaran SPPG Satgas MBG kepada Menteri Dalam Negeri.'\n" +
    "- Input: 'Pelaksanaan Rapat Harmonisasi Rancangan PermenPANRB tentang Jabatan Fungsional (Kemenkumham)'\n" +
    "  Output perbaikan: 'Melaksanakan rapat harmonisasi rancangan PermenPANRB tentang Jabatan Fungsional bersama Kementerian Hukum dan HAM.'\n" +
    "- Input: 'Pelaksanaan Rapat Koordinasi Antar Komponen Kemendagri Penyusunan Rencana Kerja TA 2027 (Hari Ke-1)'\n" +
    "  Output perbaikan: 'Menyiapkan bahan dalam rangka rapat koordinasi antar komponen Kementerian Dalam Negeri dalam rangka penyusunan Rencana Kerja Tahun Anggaran 2027 pada hari pertama.'\n\n" +
    
    "OUTPUT HANYA JSON MURNI TANPA MARKDOWN (tanpa ```json): {\"uraian_tugas\": \"...\", \"perbaikan\": \"...\"}";

  var userMessage = "Keterangan Pekerjaan: " + keteranganPekerjaan;
  if (uraianTugasExisting && uraianTugasExisting.indexOf("Error") === -1 && uraianTugasExisting.trim() !== "") {
    userMessage += "\n(Catatan: Uraian Tugas sebelumnya adalah: " + uraianTugasExisting + ". Koreksi jika tidak sesuai dengan panduan pemetaan di atas.)";
  }

  var payload = {
    "model": "openai/gpt-oss-120b",
    "messages": [
      {"role": "system", "content": systemPrompt},
      {"role": "user", "content": userMessage}
    ],
    "response_format": {"type": "json_object"},
    "temperature": 0.1
  };

  var options = {
    "method": "post",
    "contentType": "application/json",
    "headers": {"Authorization": "Bearer " + GROQ_API_KEY},
    "payload": JSON.stringify(payload),
    "muteHttpExceptions": true
  };

  for (var attempt = 1; attempt <= 3; attempt++) {
    try {
      var res = UrlFetchApp.fetch(url, options);
      var code = res.getResponseCode();
      var json = JSON.parse(res.getContentText());

      if (code === 200 && json.choices && json.choices.length > 0) {
        var content = json.choices[0].message.content.trim();
        var parsed = JSON.parse(content);
        
        var uraianHasil = parsed.uraian_tugas || "Melaksanakan tugas kedinasan lain yang diberikan oleh atasan baik secara tertulis maupun lisan";
        var perbaikanHasil = parsed.perbaikan || keteranganPekerjaan;

        // =====================================================================
        // POST-PROCESSING GUARDRAIL (Pembersihan Spasi & Tanda Baca Akhir)
        // =====================================================================
        perbaikanHasil = perbaikanHasil.replace(/\s+/g, " ").trim();
        if (perbaikanHasil.length > 0) {
          perbaikanHasil = perbaikanHasil.charAt(0).toUpperCase() + perbaikanHasil.slice(1);
          if (!perbaikanHasil.endsWith(".")) {
            perbaikanHasil += ".";
          }
        }

        return {
          uraianTugas: uraianHasil,
          perbaikan: perbaikanHasil
        };
      } else if (code === 429) {
        Utilities.sleep(3000 * attempt);
      } else {
        return { error: "Error API: " + (json.error ? json.error.message : "Kode " + code) };
      }
    } catch (e) {
      Utilities.sleep(2000 * attempt);
    }
  }

  return { error: "Error: Timeout/Rate Limit. Coba lagi." };
}