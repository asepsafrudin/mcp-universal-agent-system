# 04-browser-orchestrator — Arsitektur Browser Automation

## 🏗️ System Overview
Browser Orchestrator adalah sub-sistem di dalam Layer Core & Tools MCP Unified yang memberikan agen kemampuan untuk menavigasi, mengekstrak, dan berinteraksi dengan antarmuka web modern (SPA, Javascript-heavy, Captcha-protected).

Arsitekturnya dibangun dengan prinsip **Graceful Degradation** dan **Intelligent Routing**, menggunakan dua engine secara tandem:
1. **Playwright (Primary)**: Eksekusi sangat cepat, deterministik, bekerja di layer DOM.
2. **Agent-Browser (Fallback)**: Lambat namun tangguh, bekerja di layer visual/hybrid (OCR) untuk elemen yang dirender rumit atau terlindungi.

## 🔄 Alur Eksekusi (Workflow)
```mermaid
graph TD
    Request[Task: Browser Action] --> Router{Intelligent Router}
    Router -- Score Playwright > Agent --> PW[Playwright Adapter]
    Router -- Score Agent > Playwright --> AB[Agent-Browser Adapter]
    
    PW --> SuccessPW{Success?}
    SuccessPW -- Yes --> Result[Return TaskResult]
    SuccessPW -- Timeout/Hidden --> Fallback[Fallback Handler]
    Fallback --> AB
    
    AB --> SuccessAB{Success?}
    SuccessAB -- Yes --> Result
    SuccessAB -- No --> Error[Return Failure]
```

## 🧩 Komponen
- `core/browser/adapters/`: Berisi implementasi konkrit `playwright_adapter.py` dan `agent_browser_adapter.py`. Keduanya mewarisi `BaseBrowserAdapter`.
- `core/browser/router.py`: Menentukan engine awal secara dinamis berdasarkan kompleksitas selector (`spa_heavy`, `anti_bot`).
- `core/browser/fallback_handler.py`: Mekanisme perlindungan error.
- `tools/browser/`: Berisi 9 implementasi standar MCP Tool (navigate, action, extract, dll) yang memanggil komponen di atas.

## 🔗 Referensi
- **LTM Session**: LTM-BO-20260604
