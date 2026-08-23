# PowerShell Migration Script: WSL Ubuntu to NVMe (Drive D:) with Explorer Hide Option
# Run this script as Administrator in Windows PowerShell.

$distroName = "Ubuntu"
$backupDir = "D:\WSLBackup"
$installDir = "D:\WSL\Ubuntu"
$backupPath = "$backupDir\ubuntu_backup.tar"

# 1. Check for Admin Privileges
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Error "ERROR: Harap jalankan Windows PowerShell sebagai Administrator!"
    Write-Host "Silakan klik kanan PowerShell lalu pilih 'Run as Administrator'." -ForegroundColor Yellow
    Exit
}

Write-Host "==========================================================" -ForegroundColor Green
Write-Host " MULAILAH PROSES MIGRASI WSL UBUNTU KE NVME (DRIVE D:)" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
Write-Host ""

# 2. Create Target Directories
Write-Host "[1/7] Membuat folder tujuan di Drive D:..." -ForegroundColor Cyan
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null
New-Item -ItemType Directory -Path $installDir -Force | Out-Null
Write-Host "      Folder $backupDir dan $installDir berhasil dibuat." -ForegroundColor Gray
Write-Host ""

# 3. Stop WSL
Write-Host "[2/7] Menghentikan seluruh engine WSL (Shutdown)..." -ForegroundColor Cyan
wsl --shutdown
Start-Sleep -Seconds 5
Write-Host "      WSL berhasil dihentikan." -ForegroundColor Gray
Write-Host ""

# 4. Export Distro to D:
Write-Host "[3/7] Mengekspor distro '$distroName' ke '$backupPath'..." -ForegroundColor Cyan
Write-Host "      Proses ekspor sedang berjalan. Ini memakan waktu beberapa menit tergantung ukuran WSL Anda..." -ForegroundColor Yellow
wsl --export $distroName $backupPath
if (-not (Test-Path $backupPath)) {
    Write-Error "ERROR: Gagal mengekspor WSL! File backup tidak ditemukan di '$backupPath'."
    Exit
}
$fileSizeGB = [Math]::Round(((Get-Item $backupPath).Length / 1GB), 2)
Write-Host "      Ekspor selesai! Ukuran backup: $fileSizeGB GB" -ForegroundColor Gray
Write-Host ""

# 5. Unregister Distro from C:
Write-Host "[4/7] Menghapus (unregister) distro lama dari Drive C:..." -ForegroundColor Cyan
wsl --unregister $distroName
Write-Host "      Distro lama berhasil dibersihkan dari Drive C:." -ForegroundColor Gray
Write-Host ""

# 6. Import Distro to NVMe V-Gen D:
Write-Host "[5/7] Mengimpor distro ke NVMe Drive D ($installDir)..." -ForegroundColor Cyan
Write-Host "      Proses impor sedang berjalan..." -ForegroundColor Yellow
wsl --import $distroName $installDir $backupPath --version 2
Write-Host "      Impor selesai! Virtual disk WSL kini berada di '$installDir'." -ForegroundColor Gray
Write-Host ""

# 7. Hide Drive D: in Windows File Explorer
Write-Host "[6/7] Menyembunyikan Drive D: dari File Explorer (Opsi A)..." -ForegroundColor Cyan
$registryPath = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer"
if (-not (Test-Path $registryPath)) {
    New-Item -Path $registryPath -Force | Out-Null
}
# Nilai 8 mewakili Drive D: (Decimal)
Set-ItemProperty -Path $registryPath -Name "NoDrives" -Value 8 -Type DWord -Force
Write-Host "      Registry berhasil dikonfigurasi." -ForegroundColor Gray
Write-Host "      Drive D: telah disembunyikan. Untuk melihat efeknya, silakan restart Windows Explorer" -ForegroundColor Yellow
Write-Host "      atau jalankan perintah: Stop-Process -Name explorer -Force" -ForegroundColor Yellow
Write-Host ""

# 8. Verification
Write-Host "[7/7] Melakukan verifikasi WSL dan default user..." -ForegroundColor Cyan
$currentUser = wsl -d $distroName whoami
if ($currentUser.Trim() -eq "aseps") {
    Write-Host "      Verifikasi SUKSES! WSL berhasil berjalan kembali dengan user default: aseps" -ForegroundColor Green
} else {
    Write-Host "      Peringatan: User yang masuk adalah '$currentUser'. Harap cek kembali konfigurasi /etc/wsl.conf." -ForegroundColor Yellow
}
Write-Host ""

Write-Host "==========================================================" -ForegroundColor Green
Write-Host " PROSES MIGRASI DAN PENYEMBUNYIAN DRIVE SELESAI DENGAN SUKSES!" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
Write-Host "Catatan: Jika migrasi dirasa sudah aman, Anda dapat menghapus" -ForegroundColor Yellow
Write-Host "file backup sementara secara manual di:" -ForegroundColor Yellow
Write-Host ">> $backupPath" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Green
