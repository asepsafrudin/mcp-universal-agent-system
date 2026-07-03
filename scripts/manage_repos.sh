#!/bin/bash

# MCP Unified Repository Manager (Hardened & Perfected Version)
# Digunakan untuk sinkronisasi, pull, push, status, dan pembersihan di Hub & Submodules.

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
    echo "Usage: ./manage_repos.sh [command] [options]"
    echo ""
    echo "Commands:"
    echo "  sync                 - Sinkronisasi seluruh submodule ke versi remote terbaru"
    echo "  pull                 - Ambil perubahan terbaru (git pull) untuk hub dan seluruh submodule"
    echo "  push [msg] [--force] - Commit dan push perubahan di submodules & hub"
    echo "                         - [msg]    : Custom commit message (optional)"
    echo "                         - --force  : Gunakan force-with-lease saat pushing"
    echo "  status               - Cek status git di hub dan seluruh submodule (termasuk ahead/behind)"
    echo "  init                 - Inisialisasi ulang submodule jika ada yang hilang"
    echo "  hygiene              - Bersihkan file sampah (*.pyc untracked, file typo, dll)"
    echo ""
}

# Fungsi untuk mendeteksi file besar sebelum commit
function check_large_files() {
    local max_size_mb=50
    local found_large=0
    log_info "Memeriksa file besar (> ${max_size_mb}MB)..."
    
    # Cari file besar di untracked & modified files
    # Tapi abaikan submodules dir agar tidak double check
    for file in $(git status --porcelain | grep -v '^[ MADRCU]' | awk '{print $2}'); do
        if [ -f "$file" ]; then
            local size_mb=$(du -m "$file" | cut -f1)
            if [ "$size_mb" -gt "$max_size_mb" ]; then
                log_warn "File besar terdeteksi: $file (${size_mb}MB)"
                found_large=1
            fi
        fi
    done
    
    if [ "$found_large" -eq 1 ]; then
        log_error "Proses dihentikan karena terdeteksi file besar yang dapat memicu kegagalan push ke GitHub."
        exit 1
    fi
}

case "$1" in
    sync)
        log_info "Memulai sinkronisasi submodule..."
        git submodule update --init --recursive --remote
        log_success "Seluruh submodule telah disinkronkan ke versi remote terbaru."
        ;;
    
    pull)
        # Deteksi branch saat ini untuk hub
        HUB_BRANCH=$(git rev-parse --abbrev-ref HEAD)
        log_info "Menarik perubahan terbaru untuk Hub (${HUB_BRANCH})...."
        git pull origin "$HUB_BRANCH" || log_warn "Gagal melakukan pull pada Hub."
        
        log_info "Menarik perubahan terbaru untuk seluruh submodule..."
        git submodule foreach '
            SUB_BRANCH=$(git rev-parse --abbrev-ref HEAD)
            echo -e "${BLUE}>> Pulling $name (${SUB_BRANCH})...${NC}"
            git pull origin "$SUB_BRANCH" || echo -e "${YELLOW}Skip pull for $name${NC}"
        '
        log_success "Proses pull selesai."
        ;;
    
    hygiene)
        log_info "Menjalankan pembersihan workspace (Workspace Hygiene)..."
        # Hapus file typo
        rm -f mcp-unified/=1.8.0 mcp-unified/=5.0.0
        # Bersihkan pycache untracked
        find . -name "__pycache__" -type d | grep -v "/.venv/" | while read -r dir; do
            if [ -d "$dir" ] && [ -z "$(git ls-files "$dir")" ]; then
                log_info "Menghapus untracked cache: $dir"
                rm -rf "$dir"
            fi
        done
        log_success "Pembersihan selesai."
        ;;

    push)
        COMMIT_MSG="chore: auto-sync from hub manager"
        FORCE_FLAG=""
        
        # Parse arguments
        shift
        while [ "$#" -gt 0 ]; do
            case "$1" in
                --force)
                    FORCE_FLAG="--force-with-lease"
                    ;;
                *)
                    COMMIT_MSG="$1"
                    ;;
            esac
            shift
        done
        
        # Jalankan hygiene dan cek file besar sebelum memproses
        $0 hygiene
        check_large_files
        
        log_info "Memeriksa perubahan di submodule..."
        git submodule foreach "
            if [ -n \"\$(git status --porcelain)\" ]; then
                SUB_BRANCH=\$(git rev-parse --abbrev-ref HEAD)
                echo -e \"\${YELLOW}Ditemukan perubahan di \$name (\$SUB_BRANCH). Memulai push...\${NC}\"
                # Cek apakah ada file besar di dalam submodule
                for f in \$(git status --porcelain | awk '{print \$2}'); do
                    if [ -f \"\$f\" ]; then
                        s_mb=\$(du -m \"\$f\" | cut -f1)
                        if [ \"\$s_mb\" -gt 50 ]; then
                            echo -e \"\${RED}[ERROR] File besar \$f (\${s_mb}MB) ditemukan di \$name! Pushing dibatalkan.\${NC}\"
                            exit 1
                        fi
                    fi
                done
                git add -A
                git commit -m \"$COMMIT_MSG\" || true
                git push origin \"\$SUB_BRANCH\"
            else
                echo -e \"\${GREEN}\$name bersih.\${NC}\"
            fi
        "
        
        HUB_BRANCH=$(git rev-parse --abbrev-ref HEAD)
        log_info "Push perubahan pada Hub (Branch: $HUB_BRANCH)..."
        git add -A
        git commit -m "$COMMIT_MSG" || true
        
        if [ -n "$FORCE_FLAG" ]; then
            log_warn "Menggunakan force push ($FORCE_FLAG)..."
            git push origin "$HUB_BRANCH" "$FORCE_FLAG"
        else
            git push origin "$HUB_BRANCH"
        fi
        
        log_success "Seluruh perubahan telah di-push ke remote."
        
        # Pemicu otomatis pembaruan LTM
        if [ -f "scripts/save_git_push_status_to_ltm.py" ]; then
            log_info "Menjalankan pembaruan LTM otomatis..."
            python3 scripts/save_git_push_status_to_ltm.py || log_warn "Gagal memperbarui LTM."
        fi
        ;;
    
    status)
        log_info "=== Status Repository Hub ==="
        HUB_BRANCH=$(git rev-parse --abbrev-ref HEAD)
        echo "Branch: $HUB_BRANCH"
        # Cek jika ada commit ahead/behind
        git fetch origin --quiet || true
        UPSTREAM=$(git rev-parse --abbrev-ref --symbolic-full-name @{u} 2>/dev/null || echo "origin/$HUB_BRANCH")
        if git rev-parse "$UPSTREAM" >/dev/null 2>&1; then
            LOCAL=$(git rev-parse @)
            REMOTE=$(git rev-parse "$UPSTREAM")
            BASE=$(git merge-base @ "$UPSTREAM" 2>/dev/null || echo "")
            
            if [ "$LOCAL" = "$REMOTE" ]; then
                echo -e "Status Remote: ${GREEN}Up-to-date${NC}"
            elif [ "$LOCAL" = "$BASE" ]; then
                echo -e "Status Remote: ${YELLOW}Behind remote (perlu pull)${NC}"
            elif [ "$REMOTE" = "$BASE" ]; then
                echo -e "Status Remote: ${BLUE}Ahead of remote (perlu push)${NC}"
            else
                echo -e "Status Remote: ${RED}Diverged (berbeda history)${NC}"
            fi
        else
            echo -e "Status Remote: ${YELLOW}Tidak melacak remote branch${NC}"
        fi
        git status -s
        echo ""
        
        log_info "=== Status Submodules ==="
        git submodule status
        echo ""
        git submodule foreach '
            SUB_BRANCH=$(git rev-parse --abbrev-ref HEAD)
            echo -e "${BLUE}>> Submodule: $name ($SUB_BRANCH)${NC}"
            git status -s
            echo ""
        '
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
