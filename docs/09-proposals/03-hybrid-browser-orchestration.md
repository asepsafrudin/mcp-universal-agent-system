Dokumentasi Proyek: Hybrid Browser Orchestration MCP Server
Integrasi agent-browser + Playwright dalam Arsitektur MCP
Versi: 1.0.0
Tanggal: Mei 2026
Stack: Node.js / TypeScript · Playwright MCP · agent-browser · Gemini Flash / Claude · Filesystem MCP


________________


DAFTAR ISI
1. PRD — Product Requirement Document
2. SRS — Software Requirements Specification
3. SDD — Software Design Document
4. UI Flow — Alur Interaksi & Orkestrasi
5. Task Breakdown — Rencana Implementasi


________________




________________


1. PRD — Product Requirement Document
1.1 Ringkasan Eksekutif
Latar Belakang
MCP Server yang ada saat ini telah beroperasi dengan baik menggunakan kombinasi Playwright (browser automation), Filesystem (baca/tulis file), dan LLM API (Gemini/Claude) sebagai tools utama. Playwright telah terbukti andal untuk skenario yang membutuhkan interaksi UI yang deterministik.


Namun, seiring bertambahnya kompleksitas task otomasi, Playwright menghadapi dua kendala struktural yang belum terselesaikan:


1. Inefisiensi token — setiap snapshot halaman dari Playwright MCP membawa seluruh accessibility tree DOM, mengonsumsi ribuan token per langkah, yang langsung berdampak pada biaya dan batas konteks LLM.
2. Kerapuhan terhadap perubahan UI — selector CSS/XPath yang digunakan Playwright bersifat brittle; ketika target website mengubah struktur DOM, automation gagal dan memerlukan intervensi manual.


agent-browser dari Vercel Labs hadir sebagai solusi komplementer: CLI berbasis Rust yang berkomunikasi dengan browser via CDP menggunakan semantic locators (role + label) dan representasi halaman yang sangat ringkas (200–400 token per snapshot). Dua tool ini bukan saingan — mereka memiliki trade-off yang saling menutupi.
Visi Produk
Membangun lapisan Hybrid Browser Orchestration di atas MCP Server yang sudah ada, sehingga setiap task otomasi browser dieksekusi oleh engine yang paling optimal sesuai karakteristik task tersebut, dengan keputusan routing dilakukan secara cerdas oleh LLM Orchestrator.
Tujuan Strategis
ID
	Tujuan
	Metrik Sukses
	G-01
	Mengurangi konsumsi token per sesi browser
	Penurunan ≥ 60% token untuk task yang dimigrasikan ke agent-browser
	G-02
	Meningkatkan resiliensi automation
	Tingkat keberhasilan task tetap ≥ 90% meski terjadi perubahan UI minor pada target
	G-03
	Zero-downtime pada kemampuan Playwright yang ada
	Seluruh tool Playwright existing tetap berfungsi tanpa modifikasi
	G-04
	Orkestrasi transparan bagi pengguna
	Pengguna tidak perlu menentukan engine — sistem memilih secara otomatis
	

________________


1.2 Pengguna & Konteks Penggunaan
Primary User: Developer / AI Agent yang memanggil tools via protokol MCP.


Konteks: MCP Server ini berperan sebagai browser automation backend untuk AI Agent (Claude, Gemini, atau agent lain). Agent mengirim instruksi natural language atau tool call terstruktur; MCP Server menerjemahkan dan mengeksekusi aksi browser, lalu mengembalikan hasil.


________________


1.3 Fitur Utama (Feature Requirements)
FR-01: Registrasi agent-browser sebagai MCP Tool Set
Menambahkan agent-browser sebagai kumpulan tools baru dalam MCP Server, setara dengan Playwright tools yang sudah ada, sehingga LLM dapat memanggil keduanya dalam satu sesi.


Acceptance Criteria:


* ab_navigate, ab_snapshot, ab_click, ab_type, ab_extract, ab_screenshot tersedia sebagai MCP tools
* Setiap tool mengembalikan output terstruktur (JSON) yang konsisten dengan format tools Playwright existing
* Daemon agent-browser diinisialisasi saat MCP Server start dan dikelola siklus hidupnya secara otomatis
FR-02: Hybrid Router — Pemilih Engine Otomatis
Sebuah tool khusus browser_route yang menerima deskripsi task dari LLM dan menentukan engine mana (Playwright atau agent-browser) yang paling tepat digunakan, berdasarkan matriks keputusan yang telah didefinisikan.


Acceptance Criteria:


* Router menganalisis minimal 5 sinyal: tipe aksi, kompleksitas DOM, kebutuhan screenshot visual, ada/tidaknya state yang perlu dipertahankan antar langkah, dan estimasi jumlah langkah
* Keputusan routing dapat di-override secara eksplisit oleh LLM jika diperlukan
* Alasan keputusan routing dikembalikan sebagai metadata dalam response
FR-03: Shared Session & State Bridge
Mekanisme berbagi state (cookies, localStorage, URL aktif) antara Playwright dan agent-browser dalam satu sesi kerja, sehingga perpindahan engine di tengah task tidak memulai ulang sesi dari nol.


Acceptance Criteria:


* Cookie export dari Playwright dapat diimpor ke agent-browser profile dan sebaliknya
* URL aktif saat engine switching dipertahankan
* Tool session_bridge_export dan session_bridge_import tersedia
FR-04: Fallback Mechanism
Jika engine utama yang dipilih Router gagal (error, timeout, element not found), sistem secara otomatis mencoba ulang dengan engine alternatif tanpa intervensi LLM.


Acceptance Criteria:


* Retry dengan engine alternatif terjadi dalam waktu ≤ 5 detik setelah deteksi kegagalan
* LLM diberi notifikasi bahwa fallback telah terjadi beserta alasannya
* Maksimal 1 kali fallback per tool call (tidak looping)
FR-05: Observability & Logging Terpadu
Seluruh aktivitas dari kedua engine dicatat dalam format log terpadu yang dapat dibaca oleh tool get_browser_log, termasuk: engine yang digunakan, durasi eksekusi, jumlah token yang dikonsumsi snapshot, dan status akhir.


Acceptance Criteria:


* Log per-task menyertakan: timestamp, engine, tool_name, duration_ms, snapshot_tokens, status, error_message (jika ada)
* Tool get_browser_log mendukung filter by engine, by status, by time range
* Log disimpan ke filesystem via Filesystem MCP tool yang sudah ada


________________


1.4 Non-Functional Requirements
Kategori
	Requirement
	Performa
	agent-browser daemon boot ≤ 50ms; tool call overhead ≤ 100ms di luar waktu eksekusi browser
	Kompatibilitas
	Tidak mengubah interface tools Playwright yang sudah ada; backward compatible
	Keamanan
	Credential browser (jika ada) disimpan via environment variable, tidak dalam tool payload
	Keandalan
	Fallback mechanism aktif; tidak ada single point of failure yang menghentikan seluruh MCP Server
	Maintainability
	Penambahan tool baru ke agent-browser wrapper mengikuti pola yang konsisten dan terdokumentasi
	

________________




________________


2. SRS — Software Requirements Specification
2.1 Scope Sistem
Sistem yang dispesifikasikan adalah lapisan tambahan (additive layer) pada MCP Server yang sudah ada. Tidak ada komponen Playwright, Filesystem, atau LLM API yang dimodifikasi. Seluruh penambahan bersifat modular dan dapat diisolasi.


Dalam scope:


* Wrapper MCP tools untuk agent-browser CLI
* Hybrid Router logic
* Session Bridge mechanism
* Fallback handler
* Unified logging


Di luar scope:


* Modifikasi core Playwright tools yang ada
* Penggantian LLM provider
* Perubahan protokol MCP transport


________________


2.2 Definisi & Akronim
Term
	Definisi
	MCP
	Model Context Protocol — protokol standar untuk komunikasi antara LLM dan tools eksternal
	agent-browser (ab)
	CLI browser automation dari Vercel Labs berbasis Rust, menggunakan CDP dan semantic locators
	Playwright (pw)
	Framework browser automation Microsoft, diakses via Playwright MCP
	Daemon
	Proses agent-browser yang berjalan persisten di background untuk menghindari cold-start overhead
	Snapshot
	Representasi ringkas state halaman browser dalam format teks (ab: ~300 token, pw: ~3000+ token)
	Semantic Locator
	Cara menemukan elemen berdasarkan role ARIA dan label teks, bukan CSS selector
	Session Bridge
	Mekanisme ekspor/impor cookies dan state antar dua engine browser
	Hybrid Router
	Komponen yang memutuskan engine mana yang digunakan untuk setiap task
	

________________


2.3 Spesifikasi Fungsional Detail
2.3.1 agent-browser Tool Wrappers
Setiap tool berikut membungkus perintah agent-browser CLI dan mengeksposnya sebagai MCP tool.
ab_navigate
Input:


  url: string (required) — URL tujuan navigasi


  wait_for: "load" | "networkidle" | "domcontentloaded" (default: "load")


Output:


  success: boolean


  current_url: string


  page_title: string


  snapshot_tokens: number — estimasi token dari snapshot halaman


  duration_ms: number


Error codes:


  AB_NAV_TIMEOUT — halaman tidak load dalam 30 detik


  AB_NAV_BLOCKED — navigasi diblokir (e.g. CSP, firewall)
ab_snapshot
Input:


  format: "text" | "json" (default: "text")


  include_refs: boolean (default: true) — sertakan @eN element references


Output:


  snapshot: string — representasi teks/JSON halaman


  element_count: number


  token_estimate: number


  refs: Record<string, ElementRef> — mapping @eN ke elemen aktual


Error codes:


  AB_NO_PAGE — tidak ada halaman aktif
ab_click
Input:


  target: string — semantic locator (e.g. "button Login", "link Beranda") atau @eN ref


  strategy: "semantic" | "ref" | "text" (default: "semantic")


Output:


  success: boolean


  element_found: string — deskripsi elemen yang diklik


  duration_ms: number


Error codes:


  AB_ELEM_NOT_FOUND — elemen tidak ditemukan dengan locator yang diberikan


  AB_ELEM_OBSCURED — elemen ditemukan tapi tidak bisa diklik (tertutup overlay)
ab_type
Input:


  target: string — semantic locator atau @eN ref field input


  text: string — teks yang akan diketik


  clear_first: boolean (default: true) — kosongkan field sebelum mengetik


Output:


  success: boolean


  field_label: string


  chars_typed: number


Error codes:


  AB_FIELD_READONLY — field tidak bisa diedit


  AB_ELEM_NOT_FOUND
ab_extract
Input:


  query: string — deskripsi natural language data yang ingin diekstrak


  format: "text" | "json" | "table" (default: "json")


  scope: string | null — batasi ekstraksi ke area tertentu (optional)


Output:


  data: any — data yang diekstrak sesuai format


  confidence: number — 0.0–1.0 tingkat kepercayaan hasil ekstraksi


  source_elements: string[] — elemen-elemen yang menjadi sumber data


Error codes:


  AB_EXTRACT_EMPTY — tidak ada data ditemukan sesuai query
ab_screenshot
Input:


  path: string | null — path file output (null = return base64)


  full_page: boolean (default: false)


  element: string | null — screenshot area elemen spesifik saja


Output:


  success: boolean


  path: string | null


  base64: string | null


  dimensions: { width: number, height: number }


________________


2.3.2 Hybrid Router Specification
browser_route
Input:


  task_description: string — deskripsi task dalam natural language


  task_type: "navigate" | "fill_form" | "extract_data" | "screenshot" | 


             "multi_step" | "visual_verify" | "api_intercept"


  hint: "prefer_ab" | "prefer_pw" | "auto" (default: "auto")


Output:


  recommended_engine: "agent_browser" | "playwright"


  confidence: number — 0.0–1.0


  reasoning: string — penjelasan keputusan dalam 1–2 kalimat


  alternative_engine: "agent_browser" | "playwright"


  suggested_tools: string[] — urutan tools yang disarankan untuk task ini
Matriks Keputusan Router
Sinyal
	Bobot
	Kondisi → agent-browser
	Kondisi → Playwright
	Task type
	35%
	navigate, extract, fill_form sederhana
	visual_verify, api_intercept, multi_step kompleks
	Estimasi langkah
	20%
	≤ 5 langkah
	> 5 langkah berurutan dengan state
	Kebutuhan screenshot visual
	15%
	Tidak butuh screenshot
	Butuh screenshot perbandingan visual
	Ada AJAX/dynamic form
	15%
	Form statis atau sederhana
	Form dengan cascading dropdown, dynamic validation
	Sesi baru vs lanjutan
	15%
	Sesi baru / navigasi independen
	Melanjutkan sesi Playwright yang sudah aktif
	

Skor ≥ 0.6 → agent-browser. Skor < 0.6 → Playwright.


________________


2.3.3 Session Bridge Specification
session_bridge_export
Input:


  source_engine: "playwright" | "agent_browser"


  output_path: string | null — path file JSON (null = return inline)


Output:


  session_data:


    cookies: CookieObject[]


    url: string — URL aktif saat export


    user_agent: string


    timestamp: string — ISO 8601


  export_path: string | null
session_bridge_import
Input:


  target_engine: "playwright" | "agent_browser"


  session_data: SessionData | null — inline data


  session_path: string | null — atau dari path file


  navigate_to_url: boolean (default: true) — navigasi ke URL terakhir setelah import


Output:


  success: boolean


  cookies_imported: number


  current_url: string


  warnings: string[] — e.g. "3 cookies expired, skipped"


________________


2.3.4 Fallback Handler Specification
Fallback diimplementasikan sebagai middleware wrapper yang membungkus setiap tool call, bukan sebagai tool terpisah.


Alur fallback:


1. Tool call masuk → engine utama (sesuai Router) dieksekusi
2. Jika response dalam 30 detik tidak diterima ATAU error code kritis diterima → trigger fallback
3. Jika sesi aktif di engine utama → jalankan session_bridge_export → session_bridge_import ke engine alternatif
4. Ulangi tool call yang sama pada engine alternatif
5. Kembalikan hasil ke LLM beserta metadata: { fallback_triggered: true, original_engine, fallback_engine, reason }


Error code yang memicu fallback:


* AB_ELEM_NOT_FOUND setelah retry internal agent-browser
* PW_SELECTOR_FAILED dari Playwright
* TIMEOUT dari engine manapun
* HTTP 5xx dari halaman target (untuk navigate tools)


________________


2.3.5 Logging Specification
get_browser_log
Input:


  filter_engine: "agent_browser" | "playwright" | "all" (default: "all")


  filter_status: "success" | "error" | "fallback" | "all" (default: "all")


  limit: number (default: 50)


  from_timestamp: string | null — ISO 8601


Output:


  entries: LogEntry[]


  total_count: number


  summary:


    total_calls: number


    ab_calls: number


    pw_calls: number


    fallback_count: number


    avg_duration_ms: number


    total_tokens_saved: number — estimasi token yang dihemat vs semua-Playwright


LogEntry schema:


interface LogEntry {


  id: string               // UUID


  timestamp: string        // ISO 8601


  engine: "agent_browser" | "playwright"


  tool_name: string


  input_summary: string    // ringkasan parameter, bukan full payload


  duration_ms: number


  snapshot_tokens: number  // 0 jika bukan snapshot tool


  status: "success" | "error" | "fallback_triggered" | "fallback_executed"


  error_code: string | null


  error_message: string | null


  fallback_to: string | null


}


Log disimpan via Filesystem MCP ke path: ./logs/browser_hybrid_YYYY-MM-DD.jsonl


________________


2.4 Matriks Kebutuhan vs Komponen
Kebutuhan
	ab Wrappers
	Hybrid Router
	Session Bridge
	Fallback Handler
	Logger
	FR-01 Register Tools
	✓
	

	

	

	

	FR-02 Routing Otomatis
	

	✓
	

	

	

	FR-03 Shared State
	

	

	✓
	

	

	FR-04 Fallback
	

	

	✓
	✓
	

	FR-05 Observability
	

	

	

	

	✓
	

________________




________________


3. SDD — Software Design Document
3.1 Arsitektur Keseluruhan
┌─────────────────────────────────────────────────────────────────────┐


│                          LLM CLIENT                                  │


│              (Claude / Gemini / Agent lainnya)                       │


└──────────────────────────┬──────────────────────────────────────────┘


                           │  MCP Protocol (JSON-RPC / stdio)


                           ▼


┌─────────────────────────────────────────────────────────────────────┐


│                       MCP SERVER (existing)                          │


│                                                                      │


│  ┌─────────────────────────────────────────────────────────────┐    │


│  │                  HYBRID ORCHESTRATION LAYER (NEW)            │    │


│  │                                                              │    │


│  │  ┌──────────────┐  ┌────────────────┐  ┌────────────────┐  │    │


│  │  │ Hybrid Router │  │ Session Bridge │  │Fallback Handler│  │    │


│  │  └──────┬───────┘  └───────┬────────┘  └───────┬────────┘  │    │


│  │         │                  │                    │            │    │


│  │  ┌──────▼──────────────────▼────────────────────▼────────┐  │    │


│  │  │               Unified Logger                           │  │    │


│  │  └────────────────────────────────────────────────────────┘  │    │


│  └──────────────────────────────────────────────────────────────┘    │


│                                                                      │


│  ┌───────────────────────┐    ┌─────────────────────────────────┐   │


│  │  PLAYWRIGHT TOOLS     │    │   AGENT-BROWSER TOOLS (NEW)     │   │


│  │  (existing, unchanged)│    │                                 │   │


│  │  - pw_navigate        │    │  - ab_navigate                  │   │


│  │  - pw_click           │    │  - ab_snapshot                  │   │


│  │  - pw_fill            │    │  - ab_click                     │   │


│  │  - pw_screenshot      │    │  - ab_type                      │   │


│  │  - pw_evaluate        │    │  - ab_extract                   │   │


│  │  - ...                │    │  - ab_screenshot                │   │


│  └───────────┬───────────┘    └──────────────┬──────────────────┘   │


│              │                               │                       │


│  ┌───────────▼───────────┐    ┌──────────────▼──────────────────┐   │


│  │  FILESYSTEM TOOLS     │    │   LLM API TOOLS                 │   │


│  │  (existing, unchanged)│    │   (existing, unchanged)         │   │


│  └───────────────────────┘    └─────────────────────────────────┘   │


└──────────────────────────────────────────────────────────────────────┘


                    │                          │


          ┌─────────▼──────────┐    ┌──────────▼──────────┐


          │  Playwright Browser │    │  agent-browser Daemon│


          │  (Chromium/FF/WK)  │    │  (Rust, CDP, Chrome) │


          └────────────────────┘    └─────────────────────-┘


________________


3.2 Struktur Direktori Proyek
mcp-server/


├── src/


│   ├── tools/


│   │   ├── playwright/          ← EXISTING (tidak diubah)


│   │   │   ├── navigate.ts


│   │   │   ├── click.ts


│   │   │   └── ...


│   │   ├── agent-browser/       ← NEW


│   │   │   ├── index.ts         ← registrasi semua ab tools


│   │   │   ├── navigate.ts


│   │   │   ├── snapshot.ts


│   │   │   ├── click.ts


│   │   │   ├── type.ts


│   │   │   ├── extract.ts


│   │   │   └── screenshot.ts


│   │   ├── orchestration/       ← NEW


│   │   │   ├── index.ts         ← registrasi orchestration tools


│   │   │   ├── router.ts        ← Hybrid Router logic


│   │   │   ├── session-bridge.ts


│   │   │   ├── fallback-handler.ts


│   │   │   └── logger.ts


│   │   └── index.ts             ← registrasi semua tools (update)


│   ├── lib/


│   │   ├── ab-daemon.ts         ← NEW: daemon lifecycle manager


│   │   ├── ab-executor.ts       ← NEW: eksekutor perintah ab CLI


│   │   ├── token-estimator.ts   ← NEW: estimasi token dari snapshot


│   │   └── ...existing lib files


│   └── server.ts                ← EXISTING (minimal update: tambah import)


├── agent-browser.json           ← NEW: konfigurasi ab default


├── logs/                        ← NEW: direktori log (dibuat otomatis)


└── package.json                 ← update: tambah dependency


________________


3.3 Komponen Detail
3.3.1 ab-daemon.ts — Daemon Lifecycle Manager
/**


 * Mengelola siklus hidup proses agent-browser daemon.


 * Daemon dijalankan sekali saat MCP Server start dan dimatikan saat shutdown.


 * Semua ab tools berkomunikasi via daemon ini (bukan spawn CLI baru per call).


 */


export class AgentBrowserDaemon {


  private process: ChildProcess | null = null


  private ready: boolean = false


  private port: number


  constructor(port: number = 7777) {


    this.port = port


  }


  async start(): Promise<void>


  // Spawn `agent-browser daemon --port {port}`


  // Tunggu hingga daemon melaporkan ready (stdout parse)


  // Set this.ready = true


  // Register SIGTERM/SIGINT handler untuk graceful shutdown


  async stop(): Promise<void>


  // Kirim SIGTERM ke daemon process


  // Tunggu hingga process exit (max 5 detik)


  // Force SIGKILL jika timeout


  isReady(): boolean


  // Return this.ready


  getPort(): number


  // Return this.port


  async waitForReady(timeoutMs: number = 5000): Promise<void>


  // Poll isReady() setiap 100ms hingga ready atau timeout


}


// Singleton instance


export const daemon = new AgentBrowserDaemon()
3.3.2 ab-executor.ts — CLI Command Executor
/**


 * Wrapper eksekutor untuk menjalankan perintah agent-browser CLI


 * dan memparse output JSON-nya.


 */


export interface AbCommandResult {


  success: boolean


  output: any


  raw: string


  duration_ms: number


  error?: string


}


export async function execAbCommand(


  command: string,


  args: string[],


  options?: { timeout?: number }


): Promise<AbCommandResult>


// Jalankan: `agent-browser {command} {args.join(' ')} --json`


// Parse stdout sebagai JSON


// Capture stderr sebagai error message


// Hitung duration_ms


// Return AbCommandResult


export async function execAbCommandWithRetry(


  command: string,


  args: string[],


  maxRetries: number = 2


): Promise<AbCommandResult>


// Wrapper dengan retry logic


// Retry hanya untuk error TIMEOUT atau DAEMON_NOT_READY
3.3.3 router.ts — Hybrid Router
/**


 * Memutuskan engine terbaik untuk task yang diberikan.


 * Menggunakan scoring matrix berbasis sinyal-sinyal task.


 */


interface RouterInput {


  task_description: string


  task_type: TaskType


  hint: 'prefer_ab' | 'prefer_pw' | 'auto'


}


interface RouterOutput {


  recommended_engine: 'agent_browser' | 'playwright'


  confidence: number


  reasoning: string


  alternative_engine: 'agent_browser' | 'playwright'


  suggested_tools: string[]


}


// Scoring signals dengan bobot masing-masing


const SIGNAL_WEIGHTS = {


  task_type: 0.35,


  step_count: 0.20,


  needs_visual: 0.15,


  has_dynamic_form: 0.15,


  session_continuity: 0.15


}


// Skor per task_type untuk agent-browser (0.0 = PW wins, 1.0 = AB wins)


const TASK_TYPE_SCORES: Record<TaskType, number> = {


  navigate: 0.85,


  fill_form: 0.65,


  extract_data: 0.90,


  screenshot: 0.30,    // Playwright lebih kaya fitur visual


  multi_step: 0.40,    // Playwright lebih deterministik untuk chain panjang


  visual_verify: 0.15, // Playwright clearly wins


  api_intercept: 0.10  // Playwright clearly wins (route(), fulfill())


}


export async function routeTask(input: RouterInput): Promise<RouterOutput>


// 1. Jika hint !== 'auto', langsung return engine sesuai hint dengan confidence 1.0


// 2. Hitung weighted score dari semua sinyal


// 3. Terapkan threshold: score >= 0.6 → agent_browser


// 4. Generate reasoning string


// 5. Suggest ordered tool list sesuai task_type dan engine pilihan


// 6. Return RouterOutput
3.3.4 session-bridge.ts — State Transfer
/**


 * Menangani transfer session state antara Playwright dan agent-browser.


 * Menggunakan Filesystem MCP untuk menyimpan session snapshot sementara.


 */


interface SessionData {


  cookies: Cookie[]


  url: string


  user_agent: string


  timestamp: string


  source_engine: 'playwright' | 'agent_browser'


}


export async function exportFromPlaywright(


  page: Page,


  outputPath?: string


): Promise<SessionData>


// Ambil cookies via page.context().cookies()


// Ambil URL via page.url()


// Simpan ke file JSON via Filesystem tool jika outputPath diberikan


export async function exportFromAgentBrowser(


  outputPath?: string


): Promise<SessionData>


// Jalankan `agent-browser cookies export --json`


// Parse hasil sebagai SessionData


export async function importToPlaywright(


  sessionData: SessionData,


  page: Page


): Promise<{ cookies_imported: number; warnings: string[] }>


// Filter cookies yang expired


// Set cookies via page.context().addCookies()


// Navigate ke sessionData.url


// Return import summary


export async function importToAgentBrowser(


  sessionData: SessionData


): Promise<{ cookies_imported: number; warnings: string[] }>


// Tulis cookies ke temp JSON file


// Jalankan `agent-browser cookies import --file {path}`


// Navigate ke sessionData.url via ab_navigate


// Cleanup temp file
3.3.5 fallback-handler.ts — Middleware Fallback
/**


 * Higher-order function yang membungkus tool handler


 * dengan logika fallback otomatis.


 */


const FALLBACK_TRIGGER_CODES = new Set([


  'AB_ELEM_NOT_FOUND',


  'AB_NAV_TIMEOUT',


  'PW_SELECTOR_FAILED',


  'PW_TIMEOUT',


  'TIMEOUT'


])


export function withFallback<T>(


  primaryHandler: ToolHandler<T>,


  fallbackHandler: ToolHandler<T>,


  options?: {


    primaryEngine: Engine


    fallbackEngine: Engine


    transferSession?: boolean


  }


): ToolHandler<T & { _fallback_metadata?: FallbackMetadata }>


// Return wrapped handler yang:


// 1. Jalankan primaryHandler


// 2. Jika error code ada di FALLBACK_TRIGGER_CODES:


//    a. Jika transferSession: export session dari primaryEngine → import ke fallbackEngine


//    b. Jalankan fallbackHandler dengan input yang sama


//    c. Inject _fallback_metadata ke output


// 3. Jika primaryHandler sukses: return hasilnya langsung


// 4. Jika fallbackHandler juga gagal: throw error dengan konteks kedua kegagalan


________________


3.4 Dependency Baru
{


  "dependencies": {


    "agent-browser": "latest"


  }


}


Tidak ada dependency baru lain yang diperlukan. agent-browser CLI tersedia via npm dan berjalan sebagai external process. Semua dependency lain (TypeScript, MCP SDK, dll) sudah ada di project.


________________


3.5 Konfigurasi agent-browser
File agent-browser.json di root project:


{


  "headed": false,


  "profile": "./browser-data/ab-profile",


  "userAgent": "Mozilla/5.0 (compatible; MCP-HybridAgent/1.0)",


  "ignoreHttpsErrors": false,


  "timeout": 30000


}


________________


3.6 Decision Flow: Engine Selection
LLM memanggil tool


        │


        ▼


Tool menggunakan prefix?


  ab_* → agent-browser langsung


  pw_* → Playwright langsung


  browser_route → Hybrid Router


        │


        ▼ (jika browser_route)


Router scoring (5 sinyal)


        │


   score ≥ 0.6?


   ┌────┴────┐


  Ya        Tidak


   │          │


agent-browser  Playwright


   │          │


   └────┬─────┘


        │


   Eksekusi dengan Fallback Middleware


        │


    Sukses?


   ┌────┴────┐


  Ya        Tidak (error kritis)


   │          │


Return      Session Bridge transfer


hasil       → Retry engine alternatif


                │


            Return hasil + fallback_metadata


________________




________________


4. UI Flow — Alur Interaksi & Orkestrasi
Catatan: "UI" di sini merujuk pada alur interaksi antara LLM (sebagai user/client) dan MCP Server, bukan antarmuka grafis.
4.1 Flow 1: Task Navigasi + Ekstraksi (Happy Path via agent-browser)
LLM                          MCP Server                    agent-browser Daemon


 │                               │                                │


 │── browser_route ─────────────►│                                │


 │   task: "buka halaman X,      │                                │


 │   ambil daftar produk"        │                                │


 │   task_type: extract_data     │                                │


 │                               │── scoring (score=0.85) ──────►│


 │◄── recommended: ab ──────────│                                │


 │    suggested: [ab_navigate,   │                                │


 │    ab_extract]                │                                │


 │                               │                                │


 │── ab_navigate ───────────────►│                                │


 │   url: "https://target.com"   │── agent-browser navigate ─────►│


 │                               │◄── page loaded, 320 tokens ──│


 │◄── success, title, 320tok ───│                                │


 │                               │                                │


 │── ab_extract ────────────────►│                                │


 │   query: "daftar nama produk  │── agent-browser extract ──────►│


 │   dan harganya"               │◄── data JSON ─────────────────│


 │◄── data: [{nama,harga}...] ──│                                │


 │    confidence: 0.94           │                                │


 │                               │                                │


 │── get_browser_log ───────────►│                                │


 │◄── log: 2 calls, 320+180tok,  │                                │


 │    ~2800tok saved vs PW       │                                │
4.2 Flow 2: Form Kompleks dengan Fallback ke Playwright
LLM                          MCP Server                    Playwright


 │                               │                              │


 │── browser_route ─────────────►│                              │


 │   task: "isi form registrasi  │                              │


 │   dengan cascading dropdown"  │                              │


 │   task_type: fill_form        │                              │


 │                               │                              │


 │◄── recommended: ab ──────────│  (score=0.65, form sederhana)│


 │    confidence: 0.65           │                              │


 │                               │                              │


 │── ab_click ──────────────────►│                              │


 │   target: "select Provinsi"   │── agent-browser click ──────►X (elem not found)


 │                               │                              │


 │                               │  [FALLBACK TRIGGERED]        │


 │                               │── session_bridge_export ─────│


 │                               │── session_bridge_import ─────►│


 │                               │                              │


 │◄── success + fallback_meta ──│── pw_click ─────────────────►│


 │    { fallback: true,          │◄── success ─────────────────│


 │      original: ab,            │                              │


 │      fallback: pw,            │                              │


 │      reason: AB_ELEM_NOT_FOUND}│                             │


 │                               │                              │


 │ (LLM lanjutkan dengan pw_*)  │                              │


 │── pw_select ─────────────────►│── Playwright select ─────────►│


 │◄── success ──────────────────│◄── selected ────────────────│
4.3 Flow 3: API Interception (Playwright Exclusive)
LLM                          MCP Server                    Playwright


 │                               │                              │


 │── browser_route ─────────────►│                              │


 │   task_type: api_intercept    │                              │


 │                               │                              │


 │◄── recommended: playwright ──│  (score=0.10, PW wins clear) │


 │    confidence: 0.95           │                              │


 │    reasoning: "API intercept  │                              │


 │    membutuhkan route() yang   │                              │


 │    hanya tersedia di PW"      │                              │


 │                               │                              │


 │── pw_intercept ──────────────►│── page.route() ──────────────►│


 │   url_pattern: "/api/v1/*"    │◄── setup complete ──────────│


 │                               │                              │


 │── pw_navigate ───────────────►│── page.goto() ───────────────►│


 │                               │◄── + captured XHR log ──────│


 │◄── navigation + XHR log ─────│                              │
4.4 Flow 4: Multi-Step Workflow dengan Engine Switching
LLM


 │


 │ [Task: Login → ambil data → screenshot laporan → download file]


 │


 ▼


browser_route → score analysis:


  Login (session): PW recommended (0.55)


  Ambil data: ab recommended (0.90)


  Screenshot: PW recommended (0.25)


  Download: ab recommended (0.75)


 │


 │── pw_navigate (login page) ──────────────────────────────────► Playwright


 │── pw_fill (username) ──────────────────────────────────────── Playwright


 │── pw_fill (password) ──────────────────────────────────────── Playwright


 │── pw_click (submit) ───────────────────────────────────────── Playwright


 │◄── logged in


 │


 │── session_bridge_export (from pw) ─────────────────────────── MCP Server


 │── session_bridge_import (to ab) ───────────────────────────── MCP Server


 │


 │── ab_navigate (dashboard URL) ─────────────────────────────── agent-browser


 │── ab_extract ("semua data tabel laporan bulan ini") ─────────  agent-browser


 │◄── data: [...] (280 token)


 │


 │── session_bridge_export (from ab) ─────────────────────────── MCP Server


 │── session_bridge_import (to pw) ────────────────────────────── MCP Server


 │


 │── pw_screenshot (full page laporan) ────────────────────────── Playwright


 │◄── screenshot.png


 │


 ▼


 Task selesai. Log: 4 pw calls + 2 ab calls, session bridges: 2


________________


4.5 Konvensi Naming Tools
Prefix
	Engine
	Contoh
	ab_
	agent-browser (langsung)
	ab_navigate, ab_click
	pw_
	Playwright (langsung)
	pw_navigate, pw_click
	browser_route
	Hybrid Router
	browser_route
	session_bridge_
	Session Bridge
	session_bridge_export
	get_browser_log
	Logger
	get_browser_log
	

LLM bebas memilih prefix langsung (ab_ atau pw_) jika sudah tahu engine yang diinginkan, atau menggunakan browser_route untuk keputusan otomatis.


________________




________________


5. Task Breakdown — Rencana Implementasi
5.1 Overview Timeline
Fase
	Nama
	Durasi Estimasi
	Output
	Fase 0
	Setup & Persiapan
	1–2 hari
	Environment siap, agent-browser terinstall
	Fase 1
	ab Tool Wrappers
	3–4 hari
	6 tools ab berfungsi via MCP
	Fase 2
	Hybrid Router
	2–3 hari
	browser_route tool aktif
	Fase 3
	Session Bridge
	2–3 hari
	Transfer state antar engine
	Fase 4
	Fallback Handler
	2 hari
	Auto-fallback berjalan
	Fase 5
	Logging & Observability
	1–2 hari
	get_browser_log dan log files
	Fase 6
	Integration Testing
	2–3 hari
	Seluruh flow teruji end-to-end
	Total
	

	13–19 hari kerja
	

	

________________


5.2 Detail Task per Fase
FASE 0 — Setup & Persiapan
TASK-000: Audit MCP Server existing


  - Catat semua tools Playwright yang sudah ada (nama, input, output schema)


  - Catat versi Node.js, TypeScript, dan MCP SDK


  - Identifikasi pola tool registration yang digunakan (untuk konsistensi)


  Status: [ ] Todo


  Estimasi: 2 jam


TASK-001: Install agent-browser


  - npm install -g agent-browser


  - agent-browser install (download Chrome CDP binary)


  - Verifikasi: agent-browser --version


  - Verifikasi: agent-browser open https://example.com (headed mode, test)


  Status: [ ] Todo


  Estimasi: 30 menit


TASK-002: Buat agent-browser.json


  - Konfigurasi default: headless, profile path, timeout


  - Sesuaikan dengan environment (path absolut untuk profile)


  Status: [ ] Todo


  Estimasi: 15 menit


TASK-003: Buat struktur direktori


  - src/tools/agent-browser/


  - src/tools/orchestration/


  - src/lib/ (jika belum ada)


  - logs/


  Status: [ ] Todo


  Estimasi: 10 menit


TASK-004: Setup TypeScript path alias (jika diperlukan)


  - Tambahkan @ab-tools/* dan @orchestration/* ke tsconfig.json


  Status: [ ] Todo


  Estimasi: 15 menit


________________


FASE 1 — agent-browser Tool Wrappers
TASK-101: Implementasi ab-daemon.ts


  - AgentBrowserDaemon class


  - start(), stop(), isReady(), waitForReady()


  - Singleton export


  - Hook ke server.ts startup/shutdown (minimal update)


  Status: [ ] Todo


  Estimasi: 3 jam


  Depends on: TASK-001, TASK-002


TASK-102: Implementasi ab-executor.ts


  - execAbCommand() dengan JSON output parsing


  - execAbCommandWithRetry() dengan retry logic


  - Error normalization (map stderr → error codes)


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-101


TASK-103: Implementasi ab_navigate tool


  - Input schema (url, wait_for)


  - Eksekusi via ab-executor


  - Output mapping ke format standar


  - Error code mapping


  Status: [ ] Todo


  Estimasi: 1.5 jam


  Depends on: TASK-102


TASK-104: Implementasi ab_snapshot tool


  - Input schema (format, include_refs)


  - Token estimation dari panjang output


  - Output: snapshot text + refs map


  Status: [ ] Todo


  Estimasi: 1.5 jam


  Depends on: TASK-102


TASK-105: Implementasi ab_click tool


  - Input schema (target, strategy)


  - Support semantic locator dan @eN ref


  - Clear error message saat element not found


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-102


TASK-106: Implementasi ab_type tool


  - Input schema (target, text, clear_first)


  - Verify field terisi setelah typing via snapshot


  Status: [ ] Todo


  Estimasi: 1.5 jam


  Depends on: TASK-102


TASK-107: Implementasi ab_extract tool


  - Input schema (query, format, scope)


  - Confidence scoring dari response agent-browser


  - Structured output (text / JSON / table)


  Status: [ ] Todo


  Estimasi: 2.5 jam


  Depends on: TASK-102


TASK-108: Implementasi ab_screenshot tool


  - Input schema (path, full_page, element)


  - Conditional: return base64 atau save ke path


  - Integrasi dengan Filesystem tool untuk save


  Status: [ ] Todo


  Estimasi: 1.5 jam


  Depends on: TASK-102


TASK-109: Registrasi semua ab tools ke index.ts


  - Update src/tools/index.ts untuk include agent-browser tools


  - Pastikan tidak konflik dengan tool naming existing


  Status: [ ] Todo


  Estimasi: 30 menit


  Depends on: TASK-103 s/d TASK-108


TASK-110: Unit test Fase 1


  - Test setiap tool dengan mock ab-executor


  - Test error handling dan edge cases


  - Test daemon startup/shutdown


  Status: [ ] Todo


  Estimasi: 3 jam


  Depends on: TASK-109


________________


FASE 2 — Hybrid Router
TASK-201: Implementasi scoring engine di router.ts


  - SIGNAL_WEIGHTS dan TASK_TYPE_SCORES constants


  - Fungsi calculateScore(signals) → number


  - Fungsi extractSignals(input) → Signals object


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-109


TASK-202: Implementasi routeTask() function


  - Handle hint override (prefer_ab / prefer_pw)


  - Generate reasoning string dari dominant signals


  - Generate suggested_tools list berdasarkan engine dan task_type


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-201


TASK-203: Implementasi browser_route MCP tool


  - Wrap routeTask() sebagai MCP tool


  - Input/output schema sesuai SRS 2.3.2


  - Integrasikan Logger (log setiap routing decision)


  Status: [ ] Todo


  Estimasi: 1 jam


  Depends on: TASK-202


TASK-204: Unit test Router


  - Test setiap task_type → expected engine


  - Test hint override


  - Test edge case: semua sinyal conflicting


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-203


________________


FASE 3 — Session Bridge
TASK-301: Implementasi exportFromPlaywright()


  - Ekstrak cookies dari Playwright context


  - Ekstrak URL aktif


  - Serialize ke SessionData format


  Status: [ ] Todo


  Estimasi: 1.5 jam


  Depends on: TASK-109 (akses ke Playwright instance)


TASK-302: Implementasi exportFromAgentBrowser()


  - Jalankan ab cookies export command


  - Parse ke SessionData format


  Status: [ ] Todo


  Estimasi: 1.5 jam


  Depends on: TASK-102


TASK-303: Implementasi importToPlaywright()


  - Filter expired cookies


  - Set cookies via Playwright addCookies()


  - Navigate ke URL dari SessionData


  - Return summary


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-301


TASK-304: Implementasi importToAgentBrowser()


  - Tulis cookies ke temp file


  - Import via ab CLI


  - Navigate ke URL


  - Cleanup temp file


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-302


TASK-305: Expose session_bridge_export dan session_bridge_import sebagai MCP tools


  - Input/output schema sesuai SRS 2.3.3


  - Gunakan Filesystem tool untuk simpan/baca session file


  Status: [ ] Todo


  Estimasi: 1.5 jam


  Depends on: TASK-301 s/d TASK-304


TASK-306: Integration test Session Bridge


  - Test transfer PW → ab: login di PW, verify sesi valid di ab


  - Test transfer ab → PW: navigasi di ab, verify URL terbuka di PW


  - Test cookie filtering (expired cookies di-skip)


  Status: [ ] Todo


  Estimasi: 3 jam


  Depends on: TASK-305


________________


FASE 4 — Fallback Handler
TASK-401: Implementasi withFallback() higher-order function


  - Wrap primary handler dengan try-catch


  - Detect FALLBACK_TRIGGER_CODES


  - Conditional session bridge transfer


  - Execute fallback handler


  - Inject _fallback_metadata ke output


  Status: [ ] Todo


  Estimasi: 3 jam


  Depends on: TASK-305


TASK-402: Apply withFallback() ke ab tools yang relevan


  - ab_navigate → fallback ke pw_navigate


  - ab_click → fallback ke pw_click


  - ab_type → fallback ke pw_fill


  - ab_extract → fallback ke pw_evaluate + LLM extraction


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-401


TASK-403: Apply withFallback() ke pw tools yang relevan (opsional)


  - pw_click → fallback ke ab_click (jika PW selector gagal)


  - Aktifkan hanya setelah Fase 6 testing selesai


  Status: [ ] Todo


  Estimasi: 1.5 jam


  Depends on: TASK-402


TASK-404: Test Fallback Handler


  - Simulasikan AB_ELEM_NOT_FOUND → verify fallback ke PW terjadi


  - Simulasikan timeout → verify fallback terjadi dalam 5 detik


  - Verify session state terbawa ke engine fallback


  - Verify fallback_metadata ada di response


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-403


________________


FASE 5 — Logging & Observability
TASK-501: Implementasi UnifiedLogger class


  - LogEntry schema sesuai SRS 2.3.5


  - Metode: log(entry), query(filters)


  - Buffer in-memory + flush ke file via Filesystem tool


  - Auto-rotate file harian (YYYY-MM-DD.jsonl)


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-109


TASK-502: Inject logger ke semua ab tools


  - Setiap tool call mencatat: timestamp, engine, tool_name, duration, tokens, status


  Status: [ ] Todo


  Estimasi: 1 jam


  Depends on: TASK-501


TASK-503: Inject logger ke Router dan Fallback Handler


  - Catat setiap routing decision


  - Catat setiap fallback event


  Status: [ ] Todo


  Estimasi: 30 menit


  Depends on: TASK-501


TASK-504: Implementasi get_browser_log MCP tool


  - Input: filter_engine, filter_status, limit, from_timestamp


  - Output: entries + summary (termasuk total_tokens_saved)


  - Token saved = estimasi (tokens dari ab snapshot) vs (kalkulasi jika semua pakai PW)


  Status: [ ] Todo


  Estimasi: 2 jam


  Depends on: TASK-501 s/d TASK-503


TASK-505: Test Logging


  - Verifikasi format JSONL valid


  - Verifikasi filter bekerja


  - Verifikasi token_saved kalkulasi akurat


  Status: [ ] Todo


  Estimasi: 1 jam


  Depends on: TASK-504


________________


FASE 6 — Integration Testing & Hardening
TASK-601: End-to-end test Flow 1 (ab happy path)


  - Navigasi + ekstraksi data via agent-browser


  - Verifikasi token count signifikan lebih rendah vs Playwright


  Status: [ ] Todo


  Estimasi: 2 jam


TASK-602: End-to-end test Flow 2 (fallback ke PW)


  - Simulasikan form dengan elemen yang agent-browser tidak bisa resolve


  - Verifikasi fallback ke Playwright terjadi seamlessly


  - Verifikasi LLM menerima fallback_metadata


  Status: [ ] Todo


  Estimasi: 2 jam


TASK-603: End-to-end test Flow 3 (Playwright exclusive)


  - API interception task via Playwright


  - Verifikasi Router score mengarah ke PW dengan confidence tinggi


  Status: [ ] Todo


  Estimasi: 1.5 jam


TASK-604: End-to-end test Flow 4 (multi-engine workflow)


  - Login PW → transfer session → data extraction AB → transfer → screenshot PW


  - Verifikasi session bridge tidak mengganggu state


  Status: [ ] Todo


  Estimasi: 3 jam


TASK-605: Performance benchmark


  - Jalankan 10 task identik: 5 via ab, 5 via PW


  - Catat: duration_ms, token count per snapshot, total token per task


  - Verifikasi ab menghemat ≥ 60% token sesuai target G-01


  Status: [ ] Todo


  Estimasi: 2 jam


TASK-606: Error handling hardening


  - Test daemon crash recovery


  - Test MCP Server restart (daemon restart otomatis)


  - Test concurrent tool calls


  Status: [ ] Todo


  Estimasi: 2 jam


TASK-607: Update dokumentasi inline (JSDoc)


  - Setiap tool handler memiliki JSDoc dengan deskripsi, param, return, throws


  Status: [ ] Todo


  Estimasi: 2 jam


TASK-608: Verifikasi backward compatibility


  - Jalankan seluruh tool Playwright existing tanpa modifikasi


  - Pastikan tidak ada breaking change


  Status: [ ] Todo


  Estimasi: 1 jam


________________


5.3 Dependency Graph
TASK-000, 001, 002, 003, 004  (Fase 0, parallel)


         │


         ▼


TASK-101 → 102 → 103,104,105,106,107,108 (parallel) → 109 → 110


                                                        │


                              ┌─────────────────────────┤


                              │                         │


                        TASK-201→202→203→204     TASK-501→502,503→504→505


                              │


                        TASK-301,302→303,304→305→306


                              │


                        TASK-401→402→403→404


                              │


                        TASK-601→602→603→604→605→606→607→608


________________


5.4 Definition of Done
Sebuah task dianggap selesai jika:


1. Kode — Implementasi sesuai spesifikasi SDD, tidak ada TypeScript error
2. Test — Unit/integration test passing, coverage ≥ 80% untuk logic kritis
3. Log — Tool memanggil logger dengan benar; entry muncul di get_browser_log
4. Backward compat — Playwright tools existing tetap berfungsi normal
5. Review — Kode di-review (self-review minimal: baca ulang dengan fresh eyes)


________________


5.5 Risiko & Mitigasi
ID
	Risiko
	Probabilitas
	Dampak
	Mitigasi
	R-01
	agent-browser daemon crash di production
	Medium
	High
	Implementasi auto-restart di ab-daemon.ts + health check setiap 30 detik
	R-02
	Cookie format incompatible antara PW dan ab
	Medium
	Medium
	Implementasi cookie normalization layer di session-bridge.ts
	R-03
	agent-browser tidak support fitur yang dibutuhkan target site
	Low
	High
	Fallback handler + log warning untuk pattern yang sering fallback
	R-04
	Router salah routing (confidence rendah tapi tetap salah)
	Medium
	Low
	Override hint tersedia; LLM dapat koreksi dengan prefix langsung ab_* / pw_*
	R-05
	Performa daemon menurun setelah banyak sesi
	Low
	Medium
	Restart daemon periodik via scheduled task atau setelah N sessions
	

________________




Dokumen ini merupakan living document. Update setiap kali ada keputusan teknis yang berubah dari spesifikasi ini.


________________




END OF DOCUMENT