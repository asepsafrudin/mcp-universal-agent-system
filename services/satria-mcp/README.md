sa

# `services/satria-mcp` — Satria MCP Facade Server

Layanan perantara (*Facade*) antara **LibreChat** (`:3080`) dan ekosistem backend `/home/aseps/MCP` (`mcp-unified`, `JEV`, `MAF`, `Vane`, `docTR`, dan nantinya `mcp-ula` di Fase 2).

## Prinsip Desain

1. **Least Privilege**: Tool Zona Merah (`run_shell`, filesystem host, DDL/DML DB) tidak pernah didaftarkan di manifest.
2. **Isolasi Data Ritel (`Opsi A`)**: Fitur gratis `lacak_korespondensi` menyimpan dan mencari korespondensi **privat per `(tenant_id, user_id)`** di PostgreSQL `:5432` — sama sekali tidak mengakses data internal PUU/Sekretariat.
3. **Pemetaan Profil Rekursif Non-PII**: `kelola_profil_saya` memvalidasi skema ketat dan menolak NIK/NIP/kontak maupun pola *prompt injection*.
4. **Virtual Environment Terpusat**: Selalu gunakan `/home/aseps/MCP/.venv/`.

## Daftar 10 Tool Ritel

- **Zona Hijau (Free & Paid)**: `cari_regulasi`, `riset_cepat`, `baca_halaman_web`, `cek_kewenangan_daerah`, `lacak_korespondensi`, `kelola_profil_saya`, `cek_status_job`
- **Zona Kuning (Pro / Berbayar + Kuota)**: `analisis_naskah_hukum`, `riset_mendalam`, `ekstrak_dokumen`

## Uji & Lint (Fase 0)

```bash
/home/aseps/MCP/.venv/bin/ruff check services/satria-mcp
/home/aseps/MCP/.venv/bin/python -m pytest services/satria-mcp/tests -q
```
