# Requires -RunAsAdministrator
<#
.SYNOPSIS
    Script untuk mengotomatisasi konfigurasi Windows Defender Firewall dan Hyper-V Firewall
    untuk web server yang berjalan di dalam WSL2 (Mirrored Mode).

.DESCRIPTION
    Script ini memeriksa hak akses administrator, mendaftarkan aturan masuk (Inbound Rules)
    pada tingkat Windows Host dan tingkat VM Hyper-V untuk port web server yang dibutuhkan (8082, 8090, 3000, 3001).
#>

$ports = @(8082, 8090, 3000, 3001)
$vmCreatorId = "{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}" # GUID WSL VM Creator statis

# 1. Pastikan script dijalankan sebagai Administrator
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Warning "Harap jalankan script ini sebagai Administrator di PowerShell!"
    Exit 1
}

Write-Host "=== Memulai Konfigurasi WSL2 Mirrored Mode Firewall ===" -ForegroundColor Cyan

# 2. Pastikan profil jaringan Wi-Fi/Ethernet adalah Private jika memungkinkan
Write-Host "`n1. Memeriksa Profil Jaringan..." -ForegroundColor Yellow
$connections = Get-NetConnectionProfile
foreach ($conn in $connections) {
    if ($conn.NetworkCategory -eq "Public") {
        Write-Host "Menemukan jaringan Public: $($conn.Name) (Interface: $($conn.InterfaceAlias))"
        # Optional: Set-NetConnectionProfile -InterfaceIndex $conn.InterfaceIndex -NetworkCategory Private
        Write-Host "Saran: Jika Anda berada di jaringan rumah/kantor yang aman, ubah kategori ke Private." -ForegroundColor Gray
    } else {
        Write-Host "Jaringan aman terdeteksi: $($conn.Name) ($($conn.NetworkCategory))" -ForegroundColor Green
    }
}

# 3. Konfigurasi Aturan Host (Windows Defender Firewall)
Write-Host "`n2. Mengonfigurasi Aturan Masuk Host (Windows Defender Firewall)..." -ForegroundColor Yellow
foreach ($port in $ports) {
    $ruleName = "Allow_WSL_Port_$port"
    $existing = Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue
    if ($existing) {
        Write-Host "Aturan host '$ruleName' sudah ada. Memastikan diaktifkan..." -ForegroundColor Gray
        Enable-NetFirewallRule -Name $ruleName
    } else {
        Write-Host "Membuat aturan host baru: Allow WSL Port $port" -ForegroundColor Green
        New-NetFirewallRule -Name $ruleName `
                            -DisplayName "Allow WSL Port $port" `
                            -Direction Inbound `
                            -Action Allow `
                            -Protocol TCP `
                            -LocalPort $port `
                            -Profile Private,Public `
                            -Description "Mengizinkan akses masuk untuk port WSL2 $port" | Out-Null
    }
}

# 4. Konfigurasi Aturan Hyper-V Firewall (WSL VM Layer)
Write-Host "`n3. Mengonfigurasi Aturan Hyper-V Firewall (WSL VM)..." -ForegroundColor Yellow
foreach ($port in $ports) {
    $hyperVRuleName = "WSL_Port_$port"
    $existingHyperV = Get-NetFirewallHyperVRule -Name $hyperVRuleName -ErrorAction SilentlyContinue
    if ($existingHyperV) {
        Write-Host "Aturan Hyper-V '$hyperVRuleName' sudah ada. Memastikan diaktifkan..." -ForegroundColor Gray
        Set-NetFirewallHyperVRule -Name $hyperVRuleName -Enabled True | Out-Null
    } else {
        Write-Host "Membuat aturan Hyper-V baru: WSL Port $port" -ForegroundColor Green
        New-NetFirewallHyperVRule -Name $hyperVRuleName `
                                  -DisplayName "Allow WSL Port $port" `
                                  -Direction Inbound `
                                  -Action Allow `
                                  -Protocol TCP `
                                  -LocalPorts $port `
                                  -VMCreatorId $vmCreatorId | Out-Null
    }
}

# 5. Opsional: Mengubah Default Inbound Action (jika diinginkan pengguna)
Write-Host "`n4. Memverifikasi Setelan VM Settings..." -ForegroundColor Yellow
$vmSetting = Get-NetFirewallHyperVVMSetting -Name $vmCreatorId -ErrorAction SilentlyContinue
if ($vmSetting) {
    Write-Host "DefaultInboundAction untuk WSL VM saat ini: $($vmSetting.DefaultInboundAction)" -ForegroundColor Gray
}

Write-Host "`n=== Konfigurasi Firewall Berhasil Selesai! ===" -ForegroundColor Green
Write-Host "Silakan jalankan web server di WSL Anda dan uji akses menggunakan IP LAN Windows Host." -ForegroundColor Green
