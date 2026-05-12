#!/bin/bash

# MCP Unified Repository Manager
# Digunakan untuk sinkronisasi, pull, dan push seluruh ekosistem Hub & Submodules.

set -e

# Warna untuk output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

function log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

function log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

function log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

function log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

function show_help() {
    echo "Usage: ./manage_repos.sh [command]"
    echo ""
    echo "Commands:"
    echo "  sync    - Sinkronisasi seluruh submodule ke versi remote terbaru"
    echo "  pull    - Ambil perubahan terbaru (git pull) untuk hub dan seluruh submodule"
    echo "  push    - Push perubahan di seluruh submodule yang dimodifikasi, lalu push hub"
    echo "  status  - Cek status git di hub dan seluruh submodule"
    echo "  init    - Inisialisasi ulang submodule jika ada yang hilang"
    echo ""
}

case "$1" in
    sync)
        log_info "Memulai sinkronisasi submodule..."
        git submodule update --init --recursive --remote
        log_success "Seluruh submodule telah disinkronkan ke versi remote terbaru."
        ;;
    
    pull)
        log_info "Menarik perubahan terbaru untuk Hub (main)..."
        git pull origin main
        log_info "Menarik perubahan terbaru untuk seluruh submodule..."
        git submodule foreach 'git pull origin main || echo "Skip pull for $name"'
        log_success "Proses pull selesai."
        ;;
    
    push)
        log_info "Memeriksa perubahan di submodule..."
        git submodule foreach '
            if [ -n "$(git status --porcelain)" ]; then
                echo -e "${YELLOW}Ditemukan perubahan di $name. Memulai push...${NC}"
                git add .
                git commit -m "chore: auto-sync from hub manager" || true
                git push origin main
            else
                echo -e "${GREEN}$name bersih.${NC}"
            fi
        '
        log_info "Push perubahan pada Hub..."
        git add .
        git commit -m "chore: update submodule references" || true
        git push origin HEAD
        log_success "Seluruh perubahan telah di-push ke remote."
        ;;
    
    status)
        log_info "=== Status Repository Hub ==="
        git status -s
        echo ""
        log_info "=== Status Submodules ==="
        git submodule status
        echo ""
        git submodule foreach 'echo -e "${BLUE}>> Submodule: $name${NC}"; git status -s; echo ""'
        ;;
    
    init)
        log_info "Menginisialisasi submodule..."
        git submodule update --init --recursive
        log_success "Inisialisasi selesai."
        ;;
    
    *)
        show_help
        exit 1
        ;;
esac
