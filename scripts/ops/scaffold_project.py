#!/usr/bin/env python3
"""scaffold_project.py — Smart Off-Prompt Scaffolder untuk The Factory

Menghasilkan proyek baru di `workspace/<name>` berbasis arketipe di `templates/archetypes/`,
mengalokasikan port bebas dari `config/port-registry.json`, menghubungkan symlink storage,
dan menerbitkan akta kelahiran `PROJECT.md`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = REPO_ROOT / "templates" / "archetypes"
WORKSPACE_DIR = REPO_ROOT / "workspace"
PORT_REGISTRY_PATH = REPO_ROOT / "config" / "port-registry.json"


def get_allocated_ports() -> set[int]:
    if not PORT_REGISTRY_PATH.is_file():
        return set()
    with open(PORT_REGISTRY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return {item["port"] for item in data.get("allocations", []) if "port" in item}


def find_next_free_port(start: int = 8092, end: int = 8999) -> int:
    allocated = get_allocated_ports()
    for port in range(start, end + 1):
        if port not in allocated:
            return port
    raise RuntimeError(f"Tidak ada port bebas tersisa di rentang {start}–{end}!")


def register_port(port: int, service_name: str, project_path: Path, description: str):
    with open(PORT_REGISTRY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Check if already registered
    for a in data.get("allocations", []):
        if a.get("port") == port:
            return

    new_entry = {
        "port": port,
        "protocol": "tcp",
        "service": f"workspace-{service_name}",
        "owner": "aseps",
        "path": str(project_path),
        "description": description
    }
    data.setdefault("allocations", []).append(new_entry)
    data["allocations"] = sorted(data["allocations"], key=lambda x: x.get("port", 0))
    data["last_updated"] = datetime.now().strftime("%Y-%m-%d")

    with open(PORT_REGISTRY_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def scaffold(name: str, title: str, archetype: str, port_arg: str, dry_run: bool = False, force: bool = False) -> dict:
    # 1. Validasi nama
    if not re.match(r"^[a-z0-9-_]+$", name):
        raise ValueError(f"Nama proyek '{name}' tidak valid! Gunakan karakter huruf kecil, angka, atau tanda hubung (-).")

    archetype_dir = TEMPLATES_DIR / archetype
    if not archetype_dir.is_dir():
        available = [d.name for d in TEMPLATES_DIR.iterdir() if d.is_dir()]
        raise ValueError(f"Arketipe '{archetype}' tidak ditemukan! Pilihan: {available}")

    target_dir = WORKSPACE_DIR / name
    if target_dir.exists() and not force:
        raise FileExistsError(f"Direktori target '{target_dir}' sudah ada! Gunakan --force untuk menimpa.")

    # 2. Alokasi Port
    if port_arg.lower() == "auto":
        port = find_next_free_port()
    else:
        port = int(port_arg)
        allocated = get_allocated_ports()
        if port in allocated and not force:
            raise ValueError(f"Port {port} sudah terdaftar di config/port-registry.json!")

    if dry_run:
        return {
            "status": "dry-run",
            "name": name,
            "title": title,
            "archetype": archetype,
            "target_dir": str(target_dir),
            "allocated_port": port
        }

    # 3. Salin arketipe
    if target_dir.exists() and force:
        shutil.rmtree(target_dir)

    target_dir.mkdir(parents=True, exist_ok=True)

    replacements = {
        "{{PROJECT_NAME}}": name,
        "{{PROJECT_TITLE}}": title,
        "{{PORT}}": str(port)
    }

    text_extensions = {".json", ".ts", ".tsx", ".js", ".jsx", ".html", ".css", ".py", ".md", ".txt", ".yml", ".yaml", ""}

    for root, dirs, files in os.walk(archetype_dir):
        rel_root = Path(root).relative_to(archetype_dir)
        dest_root = target_dir / rel_root
        dest_root.mkdir(parents=True, exist_ok=True)

        for file in files:
            src_file = Path(root) / file
            dest_file = dest_root / file

            if src_file.suffix.lower() in text_extensions or src_file.name in {"Makefile", "Dockerfile"}:
                try:
                    content = src_file.read_text(encoding="utf-8")
                    for placeholder, val in replacements.items():
                        content = content.replace(placeholder, val)
                    dest_file.write_text(content, encoding="utf-8")
                except UnicodeDecodeError:
                    shutil.copy2(src_file, dest_file)
            else:
                shutil.copy2(src_file, dest_file)

    # 4. Buat Symlink Storage (Invariant #14)
    storage_symlink = target_dir / "storage"
    if not storage_symlink.exists():
        storage_target = Path("..") / "storage"
        storage_symlink.symlink_to(storage_target)

    # 5. Terbitkan PROJECT.md
    project_md_content = f"""# PROJECT: {title}

**ID Proyek:** {name}  
**Dibuat Oleh:** The Factory Scaffolder (TASK-313)  
**Tanggal:** {datetime.now().strftime("%Y-%m-%d")}  
**Arketipe:** {archetype}  
**Port Jaringan:** {port} (Terdaftar di config/port-registry.json)  
**Systemd Service:** mcp-workspace-{name}.service  

---

## 🏗️ Spesifikasi Teknis
- **Lokasi:** `workspace/{name}`
- **Shared Storage:** `storage -> ../storage` (Invariant Storage Isolation)
- **MCP Tool Scope:** `mcp-core`, `mcp-office`, `mcp-knowledge`

## 🚀 Panduan Eksekusi
- **Development**: Jalankan service pada port `{port}`
- **Quality Gate**: Lolos linter dan build check tanpa error

---
*Akta kelahiran resmi The Factory Architecture — Ditjen Bina Pembangunan Daerah*
"""
    (target_dir / "PROJECT.md").write_text(project_md_content, encoding="utf-8")

    # 6. Daftarkan Port di Registry
    register_port(
        port=port,
        service_name=name,
        project_path=target_dir,
        description=f"{title} (The Factory Archetype: {archetype})"
    )

    return {
        "status": "success",
        "name": name,
        "title": title,
        "archetype": archetype,
        "target_dir": str(target_dir),
        "allocated_port": port,
        "project_md": str(target_dir / "PROJECT.md")
    }


def main():
    parser = argparse.ArgumentParser(description="The Factory Project Scaffolder")
    parser.add_argument("--name", required=True, help="Nama identifier proyek (huruf kecil, misal: sipd-evaluasi)")
    parser.add_argument("--title", help="Judul proyek (default: nama di-kapitalisasi)")
    parser.add_argument("--archetype", default="dashboard-react-ts", help="Arketipe cetakan (default: dashboard-react-ts)")
    parser.add_argument("--port", default="auto", help="Port jaringan spesifik atau 'auto' (default: auto)")
    parser.add_argument("--dry-run", action="store_true", help="Uji coba tanpa membuat berkas")
    parser.add_argument("--force", action="store_true", help="Timpa direktori target jika sudah ada")

    args = parser.parse_args()
    title = args.title or args.name.replace("-", " ").replace("_", " ").title()

    try:
        res = scaffold(
            name=args.name,
            title=title,
            archetype=args.archetype,
            port_arg=args.port,
            dry_run=args.dry_run,
            force=args.force
        )
        print(json.dumps(res, indent=2))
        if res.get("status") == "success":
            print(f"\n✅ Proyek berhasil diproduksi di: {res['target_dir']}")
            print(f"📡 Port Alokasi   : {res['allocated_port']}")
            print(f"📄 Akta Kelahiran : {res['project_md']}")
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
