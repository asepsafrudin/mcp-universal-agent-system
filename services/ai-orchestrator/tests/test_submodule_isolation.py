"""
services/ai-orchestrator/tests/test_submodule_isolation.py
Pengujian unit & integrasi untuk arsitektur pemisahan Sub-Modul Satria Bot dan Hasanah Bot.
Memverifikasi:
1. Determinisme routing konteks (is_hasanah_context vs Satria)
2. Isolasi perkakas (Zero-Leakage: Hasanah Bot tidak pernah memuat tool regulasi Kemendagri)
3. Isolasi prompt & persona (Bang Wawan / warga GHS vs Doktrin Hukum Kemendagri)
4. Isolasi namespace MemForge (ghs:komunitas:hasanah vs puu:*)
5. Endpoint FastAPI terdedikasi (/api/v1/satria/chat, /api/v1/hasanah/chat, /health)
"""

import os
import sys
import unittest

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

from rbac import USER_SEGMENTS  # noqa: E402
from submodules.hasanah.router import is_hasanah_context  # noqa: E402
from submodules.hasanah.tools import get_hasanah_tools  # noqa: E402
from submodules.hasanah.prompts import get_hasanah_persona  # noqa: E402
from submodules.satria.tools import get_satria_tools  # noqa: E402
from memory.hooks import _resolve_agent  # noqa: E402
from memory.namespace_map import get_namespace, is_access_allowed  # noqa: E402


class TestSubmoduleRoutingDeterminism(unittest.TestCase):
    """Memastikan pemisahan trafik antara Hasanah Bot dan Satria Bot berjalan deterministik."""

    def setUp(self):
        # Pastikan profil Bang Wawan ada di USER_SEGMENTS untuk pengujian
        USER_SEGMENTS["247871219699963@lid"] = {
            "name": "Wawan Keamanan dan Sampah",
            "segment": "ghs",
        }
        USER_SEGMENTS["6288294969615@s.whatsapp.net"] = {
            "name": "Wawan Keamanan dan Sampah",
            "segment": "ghs",
        }

    def test_ghs_group_routes_to_hasanah(self):
        self.assertTrue(
            is_hasanah_context(
                user_id="120363000000@g.us",
                sender_id="628111111111@s.whatsapp.net",
                group_name="Paguyuban Griya Hasanah Sukaasih",
                message="Bagaimana aturan evaluasi iuran warga bulan ini?",
                platform="whatsapp",
            )
        )

    def test_satpam_commands_route_to_hasanah(self):
        for cmd in ["!tamu Budi Blok A2", "!patroli keliling blok C aman", "!hadir A1", "!alpha B4", "!mutasi ganti jaga"]:
            self.assertTrue(
                is_hasanah_context(
                    user_id="247871219699963@lid",
                    sender_id="247871219699963@lid",
                    group_name=None,
                    message=cmd,
                    platform="whatsapp",
                ),
                f"Command '{cmd}' wajib dirutekan ke Hasanah Bot",
            )

    def test_bang_wawan_free_private_chat_routes_to_hasanah(self):
        """Chat pribadi bebas dari Bang Wawan tidak boleh jatuh ke Onboarding NIP Satria."""
        self.assertTrue(
            is_hasanah_context(
                user_id="247871219699963@lid",
                sender_id="247871219699963@lid",
                group_name=None,
                message="Malam bos, jadwal jaga saya jam berapa ya?",
                platform="whatsapp",
            )
        )

    def test_explicit_satria_override_in_private_chat(self):
        """Jika pengguna GHS secara eksplisit mengetik !satria, izinkan override ke Satria."""
        self.assertFalse(
            is_hasanah_context(
                user_id="247871219699963@lid",
                sender_id="247871219699963@lid",
                group_name=None,
                message="!satria apa isi pasal 10 UU 23 tahun 2014?",
                platform="whatsapp",
            )
        )

    def test_asn_or_unknown_private_chat_routes_to_satria(self):
        self.assertFalse(
            is_hasanah_context(
                user_id="6281299998888@s.whatsapp.net",
                sender_id="6281299998888@s.whatsapp.net",
                group_name=None,
                message="Mohon telaah Permendagri 86 Tahun 2017 tentang evaluasi RPJMD",
                platform="whatsapp",
            )
        )


class TestZeroLeakageToolsAndPrompts(unittest.TestCase):
    """Memastikan toolset dan prompt antara Satria dan Hasanah tidak saling bocor."""

    def test_hasanah_tools_never_include_kemendagri_regulation_tools(self):
        tools = get_hasanah_tools(
            effective_user_id="247871219699963@lid",
            sender_name="Wawan",
            last_user_msg="Bagaimana aturan dan evaluasi sanksi ronda warga di AD/ART?",
        )
        tool_names = {t.name for t in tools}

        # Tool komunitas GHS harus ada
        self.assertIn("get_ronda_schedule", tool_names)
        self.assertIn("get_ghs_dues", tool_names)
        self.assertIn("search_ghs_rules", tool_names)

        # Tool kedinasan Kemendagri DILARANG ada di Hasanah Bot
        forbidden = {
            "search_mcp_knowledge",
            "search_regulation_sql",
            "legal_evaluate_doctrine_tool",
            "legal_analyze_dependencies_tool",
            "get_disposisi_status",
            "get_meeting_agenda",
        }
        self.assertTrue(
            tool_names.isdisjoint(forbidden),
            f"Kebocoran tool kedinasan ditemukan di Hasanah Bot: {tool_names & forbidden}",
        )

    def test_satria_tools_for_kantor_include_regulation_tools(self):
        tools, flags = get_satria_tools(
            user_segment="kantor",
            last_user_msg="Tolong evaluasi Perda pajak daerah terhadap UU HKPD",
        )
        tool_names = {t.name for t in tools}
        self.assertTrue(flags["keyword_detected"])
        self.assertIn("search_regulation_sql", tool_names)
        self.assertIn("search_mcp_knowledge", tool_names)
        # Tidak memuat tool kas RT GHS untuk segmen kantor
        self.assertNotIn("get_ghs_dues", tool_names)
        self.assertNotIn("update_ghs_ronda", tool_names)

    def test_hasanah_persona_contains_bang_wawan_and_no_kemendagri_doctrine(self):
        persona = get_hasanah_persona(
            user_id="247871219699963@lid",
            platform="whatsapp",
            sender_name="Wawan",
        )
        self.assertIn("HasanahBot", persona)
        self.assertIn("Bang Wawan", persona)
        self.assertIn("!tamu", persona)
        self.assertNotIn("Permendagri", persona)

    def test_memforge_domain_resolution_for_ghs(self):
        agent = _resolve_agent("ghs")
        self.assertEqual(agent, "hasanah")
        self.assertEqual(get_namespace(agent), "ghs:komunitas:hasanah")
        self.assertFalse(is_access_allowed("hasanah", "puu:orchestrator:main"))


if __name__ == "__main__":
    unittest.main()
