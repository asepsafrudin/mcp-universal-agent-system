---
name: port-registry-manager
description: SOP and tools to scan, verify, and register port allocations to prevent network conflicts.
---
# Port Registry Manager Skill

Skill ini membantu agen mengelola alokasi port di workspace MCP Unified untuk memastikan kepatuhan terhadap port registry terpusat.

## Kapan Harus Digunakan
Gunakan skill ini setiap kali Anda perlu:
1. Memulai, mengonfigurasi, atau men-deploy server web, bot, daemon, API gateway, atau instance database baru.
2. Memeriksa konflik port atau memverifikasi port mana saja yang sedang aktif.
3. Memperbarui registri port untuk menambah atau menghapus layanan.

## Langkah-Langkah Operasional

### 1. Audit Kepatuhan Port
Panggil MCP Tool `port_registry_audit` atau jalankan script audit secara langsung:
```bash
/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/port_registry_audit.py
```
Periksa output untuk memastikan tidak ada port aktif yang tidak terdaftar.

### 2. Mendaftarkan Layanan Baru
1. Periksa file [`config/port-registry.json`](../../../config/port-registry.json) untuk mengetahui port yang sudah terpakai.
2. Jika layanan belum terdaftar, cari port kosong pertama di rentang user-service (`8000–8999`).
3. Daftarkan port baru tersebut ke file [`config/port-registry.json`](../../../config/port-registry.json) sebelum menjalankan layanan.
4. Jalankan layanan pada port tersebut.
