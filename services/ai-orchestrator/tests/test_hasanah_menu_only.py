"""
tests/test_hasanah_menu_only.py
Menguji kebijakan menu-only HasanahBot:
- whitelist perintah/menu Japri,
- teks bebas diabaikan tanpa memanggil LLM,
- grup tidak terpengaruh (scope private),
- media/bukti bayar tetap diizinkan,
- command menu saat GHS tidak tersedia tidak dilempar ke LLM.
"""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

from rbac import USER_SEGMENTS  # noqa: E402
from submodules.hasanah import menu_policy  # noqa: E402
from submodules.hasanah import router as hasanah_router  # noqa: E402


PRIVATE_JID = "628111111111@s.whatsapp.net"
GROUP_JID = "120363000000@g.us"


def _req(message, *, group_name=None, user_id=PRIVATE_JID, media_path=None):
    return SimpleNamespace(
        user_id=user_id,
        sender_id=user_id,
        platform="whatsapp",
        message=message,
        sender_name="Tester",
        group_name=group_name,
        history=[],
        request_id="req-test",
        media_path=media_path,
    )


class TestMenuWhitelist(unittest.TestCase):
    def test_allowed_commands(self):
        commands = [
            "!menu",
            "!satpam",
            "!bantuan",
            "menu satpam",
            "panduan satpam",
            "!tamu Budi Santoso A2 B 1234 CD",
            "!patroli Blok A aman",
            "!mutasi ganti jaga",
            "!hadir A1",
            "!alpha B4",
            "!tahan A2",
            "!buka A2",
            "!hasanah cron list",
            "!hasanah cron test ronda",
            "!cron pause ronda",
            "!pindah ronda 2026-12-06 ke 2026-12-13 shift kerja",
            "!hasanah izin ronda 2026-12-06 sakit",
            "ronda saya",
            "giliran ronda",
            "!hasanah ronda saya",
            "jadwal ronda",
            "!hasanah jadwal ronda",
            "ronda malam ini",
            "SETUJU AUD-AB12",
            "TOLAK AUD-AB12 alasan",
            "JAWAB AUD-AB12 penjelasan",
            "KLAIM A2 Budi",
            "KLAIM A2 Siti Istri",
            "BERHENTI",
            "berhenti",
        ]
        for command in commands:
            self.assertTrue(menu_policy.is_menu_command(command), command)

    def test_free_text_is_not_menu(self):
        for text in ["halo", "tolong tagih iuran saya", "!hasanah", "apa kabar", "", "   ", "menu"]:
            self.assertFalse(menu_policy.is_menu_command(text), repr(text))


class TestMenuCheckDecision(unittest.TestCase):
    """Preflight gateway: routing submodule + keputusan supresi."""

    GHS_JID = "247871219699963@lid"
    NON_GHS_JID = "6281299998888@s.whatsapp.net"

    def setUp(self):
        USER_SEGMENTS[self.GHS_JID] = {"name": "Wawan", "segment": "ghs"}

    def _check(self, **overrides):
        payload = {
            "user_id": self.GHS_JID,
            "sender_id": self.GHS_JID,
            "group_name": None,
            "message": "halo apa kabar",
            "platform": "whatsapp",
            "media_path": None,
        }
        payload.update(overrides)
        with patch.dict(
            os.environ,
            {"HASANAH_MENU_ONLY": "1", "HASANAH_MENU_ONLY_SCOPE": "private"},
            clear=False,
        ):
            return hasanah_router.evaluate_menu_check(**payload)

    def test_ghs_private_free_text_suppressed(self):
        result = self._check()
        self.assertEqual(result["submodule"], "hasanah")
        self.assertTrue(result["suppress"])
        self.assertEqual(result["reason"], "menu_only_free_text")

    def test_ghs_private_menu_command_not_suppressed(self):
        result = self._check(message="!menu")
        self.assertEqual(result["submodule"], "hasanah")
        self.assertFalse(result["suppress"])
        self.assertEqual(result["reason"], "menu_command")

    def test_non_ghs_private_free_text_routes_satria(self):
        result = self._check(user_id=self.NON_GHS_JID, sender_id=self.NON_GHS_JID)
        self.assertEqual(result["submodule"], "satria")
        self.assertFalse(result["suppress"])

    def test_explicit_satria_override_not_suppressed(self):
        result = self._check(message="!satria apa isi pasal 10 UU 23/2014?")
        self.assertEqual(result["submodule"], "satria")
        self.assertFalse(result["suppress"])

    def test_ghs_group_free_text_not_suppressed(self):
        result = self._check(
            user_id=GROUP_JID,
            sender_id=self.GHS_JID,
            group_name="Griya Hasanah Sukaasih",
        )
        self.assertEqual(result["submodule"], "hasanah")
        self.assertFalse(result["suppress"])
        self.assertEqual(result["reason"], "menu_only_off")

    def test_media_not_suppressed(self):
        result = self._check(media_path="/tmp/bukti.jpg")
        self.assertFalse(result["suppress"])
        self.assertEqual(result["reason"], "media")

    def test_menu_only_off_not_suppressed(self):
        with patch.dict(
            os.environ,
            {"HASANAH_MENU_ONLY": "0", "HASANAH_MENU_ONLY_SCOPE": "private"},
            clear=False,
        ):
            result = hasanah_router.evaluate_menu_check(
                user_id=self.GHS_JID,
                sender_id=self.GHS_JID,
                group_name=None,
                message="halo",
                platform="whatsapp",
                media_path=None,
            )
        self.assertFalse(result["suppress"])
        self.assertEqual(result["reason"], "menu_only_off")


class TestMenuOnlyGate(unittest.IsolatedAsyncioTestCase):
    async def _call(self, req, *, backend_reply=None, llm_reply="JAWABAN LLM"):
        with patch.object(
            hasanah_router,
            "dispatch_to_ghs_backend",
            new=AsyncMock(return_value=backend_reply),
        ), patch.object(
            hasanah_router,
            "run_hasanah_orchestrator",
            new=AsyncMock(return_value=llm_reply),
        ) as llm:
            result = await hasanah_router.handle_hasanah_request(req)
        return result, llm

    async def test_private_free_text_suppressed(self):
        env = {"HASANAH_MENU_ONLY": "1", "HASANAH_MENU_ONLY_SCOPE": "private"}
        with patch.dict(os.environ, env, clear=False):
            result, llm = await self._call(_req("halo apa kabar"), backend_reply=None)
        self.assertEqual(result, "")
        llm.assert_not_awaited()

    async def test_private_menu_command_handled_by_ghs(self):
        env = {"HASANAH_MENU_ONLY": "1", "HASANAH_MENU_ONLY_SCOPE": "private"}
        with patch.dict(os.environ, env, clear=False):
            result, llm = await self._call(_req("!menu"), backend_reply="MENU GHS")
        self.assertEqual(result, "MENU GHS")
        llm.assert_not_awaited()

    async def test_group_free_text_still_uses_llm(self):
        env = {"HASANAH_MENU_ONLY": "1", "HASANAH_MENU_ONLY_SCOPE": "private"}
        with patch.dict(os.environ, env, clear=False):
            result, llm = await self._call(
                _req("halo grup", group_name="Griya Hasanah", user_id=GROUP_JID),
                backend_reply=None,
            )
        self.assertEqual(result, "JAWABAN LLM")
        llm.assert_awaited_once()

    async def test_scope_all_also_suppresses_group_free_text(self):
        env = {"HASANAH_MENU_ONLY": "1", "HASANAH_MENU_ONLY_SCOPE": "all"}
        with patch.dict(os.environ, env, clear=False):
            result, llm = await self._call(
                _req("halo grup", group_name="Griya Hasanah", user_id=GROUP_JID),
                backend_reply=None,
            )
        self.assertEqual(result, "")
        llm.assert_not_awaited()

    async def test_menu_only_off_uses_llm(self):
        env = {"HASANAH_MENU_ONLY": "0", "HASANAH_MENU_ONLY_SCOPE": "private"}
        with patch.dict(os.environ, env, clear=False):
            result, llm = await self._call(_req("halo"), backend_reply=None)
        self.assertEqual(result, "JAWABAN LLM")
        llm.assert_awaited_once()

    async def test_media_is_never_suppressed(self):
        env = {"HASANAH_MENU_ONLY": "1", "HASANAH_MENU_ONLY_SCOPE": "private"}
        with patch.dict(os.environ, env, clear=False):
            result, llm = await self._call(
                _req("bukti transfer", media_path="/tmp/bukti.jpg"),
                backend_reply=None,
            )
        self.assertEqual(result, "JAWABAN LLM")
        llm.assert_awaited_once()

    async def test_menu_command_with_ghs_unavailable_gets_honest_error(self):
        env = {"HASANAH_MENU_ONLY": "1", "HASANAH_MENU_ONLY_SCOPE": "private"}
        with patch.dict(os.environ, env, clear=False):
            result, llm = await self._call(_req("!menu"), backend_reply=None)
        self.assertEqual(result, menu_policy.PESAN_MENU_TIDAK_TERSEDIA)
        llm.assert_not_awaited()

    async def test_ignored_from_ghs_propagates(self):
        env = {"HASANAH_MENU_ONLY": "1", "HASANAH_MENU_ONLY_SCOPE": "private"}
        with patch.dict(os.environ, env, clear=False):
            result, llm = await self._call(_req("!menu"), backend_reply="")
        self.assertEqual(result, "")
        llm.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
