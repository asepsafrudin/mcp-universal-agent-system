import os
import shutil
import subprocess
import tempfile
from datetime import date, datetime
from typing import Optional, Union, Dict, Any
from docxtpl import DocxTemplate
from ..database import execute_query
from ..logging_config import setup_logging

logger = setup_logging("mailmerge")

TEMPLATE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
    "templates_doc", 
    "template_disposisi_native.docx"
)

def format_tgl(d) -> str:
    if not d:
        return "                     /               / 2026"
    if isinstance(d, str):
        try:
            d = date.fromisoformat(d.split("T")[0])
        except Exception:
            return str(d)
    
    bulan_indo = {
        1: "Januari", 2: "Februari", 3: "Maret", 4: "April", 5: "Mei", 6: "Juni",
        7: "Juli", 8: "Agustus", 9: "September", 10: "Oktober", 11: "November", 12: "Desember"
    }
    return f"{d.day:02d} {bulan_indo.get(d.month, '')} {d.year}"

def _safe_value(data: dict, key: str, default: str = "-") -> str:
    """Return a printable value from DB row, replacing None/blank with default."""
    val = data.get(key)
    if val is None:
        return default
    if isinstance(val, str) and not val.strip():
        return default
    return str(val).strip()

def get_disposisi_data(identifier: Union[int, str]) -> Dict[str, Any]:
    """
    Fetch disposition data by searching across:
    1. lembar_disposisi by id or unique_id
    2. surat_masuk_puu_eksternal by id or unique_id
    3. surat_masuk_puu_internal by unique_id or id
    """
    # 1. Try lembar_disposisi
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        rows = execute_query("SELECT * FROM lembar_disposisi WHERE id = %s", [int(identifier)])
        if rows:
            row = rows[0]
            return {
                "surat_dari": _safe_value(row, 'direktorat', '-'),
                "nomor_surat": _safe_value(row, 'nomor_surat', '-'),
                "tanggal_surat": format_tgl(row.get('tanggal_surat')),
                "tgl_diterima": format_tgl(row.get('tgl_diterima')),
                "no_agenda_ses": _safe_value(row, 'no_agenda_ses', '-'),
                "agenda_puu": _safe_value(row, 'agenda_puu', '-'),
                "perihal": _safe_value(row, 'perihal', '-'),
            }
    
    # Try unique_id on lembar_disposisi
    rows = execute_query("SELECT * FROM lembar_disposisi WHERE unique_id = %s", [str(identifier)])
    if rows:
        row = rows[0]
        return {
            "surat_dari": _safe_value(row, 'direktorat', '-'),
            "nomor_surat": _safe_value(row, 'nomor_surat', '-'),
            "tanggal_surat": format_tgl(row.get('tanggal_surat')),
            "tgl_diterima": format_tgl(row.get('tgl_diterima')),
            "no_agenda_ses": _safe_value(row, 'no_agenda_ses', '-'),
            "agenda_puu": _safe_value(row, 'agenda_puu', '-'),
            "perihal": _safe_value(row, 'perihal', '-'),
        }

    # 2. Try surat_masuk_puu_eksternal
    if isinstance(identifier, int) or (isinstance(identifier, str) and identifier.isdigit()):
        rows = execute_query("SELECT * FROM surat_masuk_puu_eksternal WHERE id = %s", [int(identifier)])
    else:
        rows = execute_query("SELECT * FROM surat_masuk_puu_eksternal WHERE unique_id = %s", [str(identifier)])
    if rows:
        row = rows[0]
        agenda_ses = _safe_value(row, 'no_agenda_dispo', '-')
        return {
            "surat_dari": _safe_value(row, 'dari_full') or _safe_value(row, 'dari', '-'),
            "nomor_surat": _safe_value(row, 'nomor_nd', '-'),
            "tanggal_surat": format_tgl(row.get('tanggal_surat')),
            "tgl_diterima": format_tgl(row.get('tanggal_diterima_puu')),
            "no_agenda_ses": agenda_ses,
            "agenda_puu": _safe_value(row, 'agenda_puu', agenda_ses),
            "perihal": _safe_value(row, 'hal', '-'),
        }

    # 3. Try surat_masuk_puu_internal
    rows = execute_query("SELECT * FROM surat_masuk_puu_internal WHERE unique_id = %s", [str(identifier)])
    if rows:
        row = rows[0]
        agenda_ses = _safe_value(row, 'no_agenda_dispo', '-')
        return {
            "surat_dari": _safe_value(row, 'dari_full') or _safe_value(row, 'dari', '-'),
            "nomor_surat": _safe_value(row, 'nomor_nd', '-'),
            "tanggal_surat": format_tgl(row.get('tanggal_surat')),
            "tgl_diterima": format_tgl(row.get('tanggal_diterima_puu')),
            "no_agenda_ses": agenda_ses,
            "agenda_puu": _safe_value(row, 'agenda_puu', agenda_ses),
            "perihal": _safe_value(row, 'hal', '-'),
        }

    raise ValueError(f"Data lembar disposisi tidak ditemukan untuk id: {identifier}")

def get_active_personnel_context() -> Dict[str, str]:
    """
    Fetch live personnel roster from master_puu tables.
    Automatically handles Tubel, interim mutations, and Plt temporary replacements.
    """
    defaults = {
        "ketua_puu": "FAISAL BAHARUDDIN, SH",
        "ketua_dokinfo": "SUKMA ADI NUGROHO, SH",
        "ketua_advokasi": "LUCIA HAPSARI ASRINING RINI, SH., MH",
        "list_anggota": "ROMI NUGRAHA, ST., MA\nDENNIS RAHMAT HIMAWAN, S.H\nDEDI KRISTI S. SIMATUPANG, SH\nASEP SAFRUDIN, S.Kom\nFANNIA, A.md\nAMIR SALIM, SE\nAHMAD SUBARJO",
        "penanggung_jawab": "LADY DIANA HANDAYANI, MH",
    }
    try:
        rows = execute_query("""
            SELECT 
                pegawai_id,
                nama_gelar, 
                peran_organisasi, 
                kode_tim, 
                status_operasional,
                status_sk,
                tampil_di_disposisi_cetak,
                pengganti_nama_gelar
            FROM v_master_puu_organisasi 
            WHERE is_active = TRUE
            ORDER BY peran_organisasi, pegawai_id;
        """)
        if not rows:
            return defaults

        def resolve_ketua(kode_tim: str, default_name: str) -> str:
            ketua_row = next((r for r in rows if r["peran_organisasi"] == "KETUA_TIM" and r.get("kode_tim") == kode_tim), None)
            if not ketua_row:
                return default_name
            # If on Tubel/Mutasi and has Plt
            if ketua_row.get("status_operasional") in ("TUGAS_BELAJAR", "MUTASI_PENDING_SK", "CUTI_PANJANG"):
                if ketua_row.get("pengganti_nama_gelar"):
                    return f"{ketua_row['pengganti_nama_gelar']} (Plt.)"
                return f"{ketua_row['nama_gelar']} (Non-Aktif)"
            return ketua_row["nama_gelar"]

        ketua_puu = resolve_ketua("TIM_PENYUSUN_PUU", defaults["ketua_puu"])
        ketua_dokinfo = resolve_ketua("TIM_DOKINFO", defaults["ketua_dokinfo"])
        ketua_advokasi = resolve_ketua("TIM_ADVOKASI", defaults["ketua_advokasi"])
        
        pj_row = next((r for r in rows if r["peran_organisasi"] == "PENANGGUNG_JAWAB"), None)
        if pj_row:
            if pj_row.get("status_operasional") in ("TUGAS_BELAJAR", "MUTASI_PENDING_SK") and pj_row.get("pengganti_nama_gelar"):
                pj = f"{pj_row['pengganti_nama_gelar']} (Plh. Penanggung Jawab)"
            else:
                raw_pj = pj_row["nama_gelar"]
                # Khusus untuk penulisan di Lembar Disposisi, cukup gunakan gelar MH saja
                if "LADY DIANA" in raw_pj.upper():
                    pj = "Lady Diana Handayani, MH"
                else:
                    pj = raw_pj
        else:
            pj = "Lady Diana Handayani, MH"
        
        # Only active members who have tampil_di_disposisi_cetak = True appear on the physical printed sheet
        anggota_list = [
            r["nama_gelar"] for r in rows 
            if r["peran_organisasi"] == "ANGGOTA" 
            and r.get("status_operasional") in ("AKTIF", "PLH_PLT", None)
            and r.get("tampil_di_disposisi_cetak") is not False
        ]
        resolved_anggota = [
            name.strip().upper()
            for name in (anggota_list if anggota_list else defaults["list_anggota"].splitlines())
            if name and name.strip()
        ]
        formatted_anggota = "\n".join(resolved_anggota)

        return {
            "ketua_puu": ketua_puu.upper(),
            "ketua_dokinfo": ketua_dokinfo.upper(),
            "ketua_advokasi": ketua_advokasi.upper(),
            "list_anggota": formatted_anggota,
            "anggota_items": resolved_anggota,
            "penanggung_jawab": pj.upper(),
        }
    except Exception as e:
        logger.warning("Error getting active personnel context, using defaults: %s", e)
        defaults["anggota_items"] = [x.upper() for x in defaults["list_anggota"].splitlines()]
        defaults["list_anggota"] = "\n".join(defaults["anggota_items"])
        defaults["ketua_puu"] = defaults["ketua_puu"].upper()
        defaults["ketua_dokinfo"] = defaults["ketua_dokinfo"].upper()
        defaults["ketua_advokasi"] = defaults["ketua_advokasi"].upper()
        defaults["penanggung_jawab"] = defaults["penanggung_jawab"].upper()
        return defaults

def generate_disposisi_docx(identifier: Union[int, str]) -> str:
    """Read DB, fill template, and save to /tmp."""
    if not os.path.exists(TEMPLATE_PATH):
        raise FileNotFoundError(f"Template docx tidak ditemukan di: {TEMPLATE_PATH}")

    data = get_disposisi_data(identifier)
    personnel = get_active_personnel_context()
    
    # Render template
    doc = DocxTemplate(TEMPLATE_PATH)
    
    # Both sets of key aliases to ensure compatibility with all template iterations
    context = {
        # Standard master template keys
        "surat_dari": data["surat_dari"],
        "nomor_surat": data["nomor_surat"],
        "tanggal_surat": data["tanggal_surat"],
        "tgl_diterima": data["tgl_diterima"],
        "no_agenda_ses": data["no_agenda_ses"],
        "agenda_puu": data["agenda_puu"],
        "perihal": data["perihal"],
        # Aliases for internal compatibility
        "direktorat": data["surat_dari"],
        "nomor_nd": data["nomor_surat"],
        "hal": data["perihal"],
        # Dynamic live organizational roster
        "ketua_puu": personnel["ketua_puu"],
        "ketua_dokinfo": personnel["ketua_dokinfo"],
        "ketua_advokasi": personnel["ketua_advokasi"],
        "list_anggota": personnel["list_anggota"],
        "anggota_items": personnel["anggota_items"],
        "penanggung_jawab": personnel["penanggung_jawab"],
    }
    
    doc.render(context)

    safe_agenda = str(data.get("agenda_puu") or data.get("no_agenda_ses") or identifier).replace("/", "_").replace(" ", "_")
    safe_agenda = "".join(ch for ch in safe_agenda if ch.isalnum() or ch in ("_", "-")) or "doc"
    with tempfile.NamedTemporaryFile(prefix=f"Disposisi_{safe_agenda}_", suffix=".docx", delete=False) as tmp:
        output_filename = tmp.name
    doc.save(output_filename)
    logger.info("Generated dynamic disposisi DOCX: %s", output_filename)
    return output_filename


def generate_disposisi_pdf(identifier: Union[int, str]) -> str:
    """Render disposisi DOCX and convert it to an A5 PDF in /tmp for inline browser preview."""
    soffice_bin = shutil.which("soffice") or "/usr/bin/soffice"
    if not os.path.exists(soffice_bin):
        raise RuntimeError("LibreOffice (soffice) tidak tersedia untuk konversi PDF")

    docx_path = generate_disposisi_docx(identifier)
    out_dir = tempfile.gettempdir()
    base_name = os.path.splitext(os.path.basename(docx_path))[0]
    pdf_path = os.path.join(out_dir, f"{base_name}.pdf")

    try:
        proc = subprocess.run(
            [soffice_bin, "--headless", "--convert-to", "pdf", "--outdir", out_dir, docx_path],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0 or not os.path.exists(pdf_path):
            raise RuntimeError(f"Konversi PDF gagal (exit={proc.returncode}): {proc.stderr or proc.stdout}")
        logger.info("Generated dynamic disposisi PDF: %s", pdf_path)
        return pdf_path
    finally:
        try:
            if os.path.exists(docx_path):
                os.unlink(docx_path)
        except OSError:
            pass

