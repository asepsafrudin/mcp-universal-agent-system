import asyncio
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

mcp_unified_path = REPO_ROOT / "core" / "mcp-unified"
if str(mcp_unified_path) not in sys.path:
    sys.path.append(str(mcp_unified_path))

from agents.profiles.legal.drafting.deontic_logic_verifier import DeonticLogicVerifier
from agents.profiles.legal.drafting.harmonization_gatekeeper import HarmonizationGatekeeper
from agents.profiles.legal.counsel.opinion_agent import LegalOpinionAgent, LegalIssue, RuleReference

def run_deep_analysis():
    raw_path = REPO_ROOT / "storage" / "raw_documents" / "Konsep_SEB_Kementan_Kemendagri_raw.txt"
    with open(raw_path, "r", encoding="utf-8") as f:
        text = f.read()

    # 1. Deontic Analysis pada klausul-klausul krusial
    clauses_to_test = [
        ("Klausul Alokasi APBD Gubernur", "Gubernur mengalokasikan anggaran penyediaan dan pemeliharaan sarana operasional penyuluhan pertanian untuk pelaksanaan penyuluhan pertanian di wilayahnya yang bersumber dari Anggaran Pendapatan dan Belanja Daerah sesuai dengan ketentuan peraturan perundang-undangan."),
        ("Klausul Pengelolaan Aset BPP & Non-Alih Fungsi", "Bupati/Wali Kota mengelola aset dan fungsi BPP dengan tidak mengalihfungsikan dan menjamin sarana dan prasarana BPP meliputi bangunan, lahan percontohan, sumber air bersih, listrik dan langganan daya, jaringan internet dan langganan data, meubelair, alat multimedia, perlengkapan penunjang penyuluhan, dan jasa tenaga keamanan."),
        ("Klausul Pengembalian Aset yang Dialihfungsikan", "Bupati/Wali Kota mengembalikan fungsi BPP untuk pelaksanaan Penyuluhan Pertanian dalam hal terdapat BPP yang telah dialihfungsikan."),
        ("Klausul Pengadaan Sarana Laptop & Kendaraan", "Bupati/Wali Kota menyediakan sarana operasional pelaksanaan penyuluhan pertanian berupa kendaraan, laptop/notebook, dan sarana lainnya yang digunakan oleh Penyuluh Pertanian ASN yang bersumber dari APBD."),
        ("Klausul Penilaian Kinerja ASN", "Bupati/Wali Kota menugaskan Kepala Dinas Kabupaten/Kota yang melaksanakan fungsi penyuluhan pertanian untuk memberikan rekomendasi penilaian kinerja terhadap Penyuluh Pertanian ASN yang bertugas di wilayahnya kepada Kepala Badan Penyuluhan dan Pengembangan Sumber Daya Manusia Pertanian.")
    ]

    deontic_results = []
    for name, clause in clauses_to_test:
        res = DeonticLogicVerifier.verify_clause(clause)
        deontic_results.append({
            "name": name,
            "clause": clause,
            "modality": res.primary_modality.value,
            "is_valid": res.is_valid,
            "findings": res.findings,
            "recommendation": res.recommendation,
            "ambiguous": res.ambiguous_terms
        })

    # Save results to json
    out_json = REPO_ROOT / "storage" / "reports" / "audit_seb_kementan_kemendagri_2026.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(deontic_results, f, indent=2)

    print("✅ Deep Deontic Analysis Complete! Saved to storage/reports/audit_seb_kementan_kemendagri_2026.json")
    for r in deontic_results:
        print(f"\n[{r['name']}]")
        print(f"  Modality: {r['modality']} | Valid: {r['is_valid']}")
        print(f"  Findings: {r['findings']}")
        print(f"  Ambiguous Terms: {r['ambiguous']}")

if __name__ == "__main__":
    run_deep_analysis()
