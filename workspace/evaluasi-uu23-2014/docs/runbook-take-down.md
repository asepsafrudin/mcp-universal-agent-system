# Runbook Take-Down — Kanal Publik UU 23/2014

**Status:** AKTIF untuk eksposur 2026-10-23 11:16 WIB → **2026-10-29 11:16 WIB**
(diperpanjang 2026-10-23 demi uji coba multi-pengguna)
**Terkait:** TASK-266, TASK-270

---

## 1. Ringkasan aset

| Komponen | Nilai |
|---|---|
| Hostname | `https://uu23.supd2.net/` |
| Tunnel | `evaluasi-uu23` (`1dc11898-64e8-4cb4-94a8-3d5e480d543b`) |
| Access app | `Evaluasi UU 23/2014 — Rapat` (`41609e5b-…`) |
| Policy | **bypass** (gerbang Satria aktif) |
| App publik | `evaluasi-uu23-public.service` (127.0.0.1:8086) |
| Access API | `evaluasi-uu23-access.service` (127.0.0.1:8106) |
| Unit tunnel | `evaluasi-uu23-tunnel.service` |
| Timer take-down | `evaluasi-uu23-takedown.timer` |
| Skrip | `scripts/take_down_uu23.py` |

## 2. Take-down otomatis

Timer berjalan pada **2026-10-29 11:16 WIB** dan menjalankan
`scripts/take_down_uu23.py`, yang:

1. `systemctl --user disable --now` unit tunnel, publik, dan access;
2. mengubah policy Cloudflare Access menjadi **deny-all**;
3. mencabut semua sesi akses dan menghapus OTP yang tersisa;
4. menulis bukti ke `storage/reports/takedown-uu23-<timestamp>.{json,md}`.

Verifikasi timer:

```bash
systemctl --user list-timers | grep uu23
systemctl --user status evaluasi-uu23-takedown.timer
journalctl --user -u evaluasi-uu23-takedown.service -n 50
```

## 3. Take-down manual (bila timer gagal)

```bash
systemctl --user disable --now evaluasi-uu23-tunnel.service evaluasi-uu23-public.service evaluasi-uu23-access.service
ss -tuln | grep -E '8086|8106'            # harus kosong
systemctl --user is-active evaluasi-uu23-tunnel.service evaluasi-uu23-public.service evaluasi-uu23-access.service
curl -sS -o /dev/null -w '%{http_code}\n' --max-time 15 https://uu23.supd2.net/
```

Lalu set policy Access menjadi deny-all (dashboard Cloudflare atau API), dan
simpan keluaran perintah di `storage/reports/`.

`scripts/take_down_uu23.py` idempoten: menjalankannya ulang aman dan tetap
menulis bukti baru.

## 4. Bukti minimum

- Waktu eksekusi.
- Status unit (harus `inactive`).
- `ss -tuln` tanpa `:8086` dan `:8106`.
- Status tunnel (harus `inactive`/down).
- Respons hostname (302 Access atau error; **bukan** halaman aplikasi).
- Policy Access (harus `deny`).
- Sesi akses (harus 0 aktif) dan OTP (harus kosong).
- Untuk pembersihan lanjutan: `satria_access_admin.py purge --apply`.

## 5. Re-aktivasi (bila diperlukan)

1. Ubah policy Access kembali ke **allow** untuk `asepsafrudin@gmail.com`.
2. `systemctl --user enable --now evaluasi-uu23-public.service evaluasi-uu23-tunnel.service`
3. Tunggu tunnel `healthy`, lalu verifikasi:
   - `curl -I https://uu23.supd2.net/` → 302 Access;
   - `scripts/verify_public_routes.py --public http://127.0.0.1:8086 --internal http://127.0.0.1:8085` → 21/21.

## 6. PIC

- Pemilik/approver: `asepsafrudin@gmail.com`
- Eksekutor take-down: operator kanal (TBD)
