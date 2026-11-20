"""
Router untuk Sub-Modul Satria Bot (Ditjen Bina Bangda Kemendagri).
Mengelola:
1. Whitelist Guard Pejabat/ASN Ditjen Bina Bangda
2. SATRIA Archive Concierge (Preview PDF Sumber)
3. Legal Madya Handler (MAF Engine Track A / Track B)
4. Onboarding Proaktif & Verifikasi Mandiri NIP Pegawai Bangda
5. Fallback ke MAF Workflow Satria (run_satria_orchestrator)
"""

import asyncio
import os
from typing import Any
from rbac import USER_SEGMENTS
from .graph import run_satria_orchestrator


async def handle_satria_request(req: Any, timeout_sec: float = 90.0) -> str:
    """
    Handler utama untuk permintaan yang masuk ke Sub-Modul Satria Bot.
    """
    if (req.platform or "").lower() == "whatsapp":
        sender_phone = req.sender_id or req.user_id
        is_group = bool((req.group_name and req.group_name.strip()) or (req.user_id or "").endswith("@g.us"))
        text_lower = (req.message or "").lower().strip()
        is_explicit_satria = any(
            p in text_lower
            for p in [
                "!satria", "@satria", "tanya satria", "satria:",
                "!telaah", "!kaji", "telaah:", "kaji:",
                "!whitelist", "/whitelist", "!wl", "/wl",
            ]
        )
        is_explicit_groq = any(
            text_lower.startswith(p) or p in text_lower
            for p in ["!ai", "@groq", "groq", "!groq"]
        )

        # 1. KASUS CHAT PRIBADI (Private 1-on-1):
        if not is_group:
            try:
                try:
                    from integrations.whatsapp.whitelist_guard import get_whitelist_user, is_admin_user
                    from integrations.whatsapp.pdf_archive_concierge import (
                        is_pdf_archive_intent,
                        intent_pdf_archive_request,
                    )
                except ImportError:
                    import sys
                    from pathlib import Path
                    uu23_path = Path("/home/aseps/MCP/workspace/evaluasi-uu23-2014")
                    if str(uu23_path) not in sys.path:
                        sys.path.insert(0, str(uu23_path))
                    from serve.whitelist_guard import get_whitelist_user, is_admin_user
                    from serve.pdf_archive_concierge import (
                        is_pdf_archive_intent,
                        intent_pdf_archive_request,
                    )

                user = get_whitelist_user(sender_phone)
                is_admin = is_admin_user(sender_phone)

                # TASK-301: Prioritaskan SATRIA Archive Concierge (Preview PDF Sumber)
                if not req.media_path and is_pdf_archive_intent(sender_phone, req.message):
                    print(f"[Satria/ArchiveConcierge] 📄 Routing PDF archive request from {sender_phone}")
                    return await intent_pdf_archive_request(
                        sender_phone=sender_phone,
                        message_text=req.message,
                        sender_name=(user.get("full_name") if user else req.sender_name),
                    )

                legal_madya_handler = None
                try:
                    from integrations.whatsapp.legal_madya_handler import legal_madya_handler
                except ImportError:
                    pass

                if (user or is_admin) and legal_madya_handler:
                    if is_explicit_groq and not is_explicit_satria and not req.media_path:
                        print(
                            f"[Satria/Router] 🤖 Pejabat Whitelist {user['full_name'] if user else 'Admin'} "
                            f"meminta Groq General Assistant di chat pribadi"
                        )
                    else:
                        u_name = user["full_name"] if user else "Super Admin"
                        u_role = user["role"] if user else "SUPER_ADMIN"
                        print(f"[Satria/LegalMadya] 🏛️ Routing WhatsApp private chat from {u_name} ({u_role}) to SATRIA")
                        return await legal_madya_handler.handle_incoming_message(
                            sender_phone=sender_phone,
                            message_text=req.message,
                            media_path=req.media_path,
                            recipient_jid=req.user_id,
                        )
                else:
                    raw_seg = USER_SEGMENTS.get(sender_phone) or USER_SEGMENTS.get(req.user_id)
                    user_seg = raw_seg.get("segment") if isinstance(raw_seg, dict) else raw_seg
                    if user_seg == "keluarga":
                        print(f"[Satria/Router] 👨‍👩‍👧 Routing private chat from segment 'keluarga' ({sender_phone}) directly to Orchestrator")
                    else:
                        # Onboarding Proaktif & Verifikasi Mandiri Pegawai Bangda
                        from integrations.whatsapp.onboarding_manager import (
                            extract_nip_from_text,
                            verify_and_provision,
                            format_proactive_invitation,
                            stash_pending_query,
                            pop_pending_query,
                        )

                        if os.getenv("SATRIA_ACCESS_V2", "0") == "1":
                            from integrations.whatsapp.onboarding_manager import handle_onboarding_message

                            handled, reply = await handle_onboarding_message(
                                sender_phone, req.sender_name, req.message
                            )
                            if handled:
                                return reply

                        nip_candidate = extract_nip_from_text(req.message)
                        is_registration_attempt = bool(
                            nip_candidate
                            or any(p in text_lower for p in ["daftar", "registrasi", "verifikasi", "nip", "#"])
                        )

                        if is_registration_attempt:
                            print(f"[Satria/Onboarding] 🔍 Registration attempt from {sender_phone} ({req.sender_name})")
                            is_ok, reply_msg, emp_data = verify_and_provision(
                                sender_phone=sender_phone,
                                sender_name=req.sender_name,
                                message_text=req.message,
                            )
                            if is_ok and emp_data:
                                stashed_q = pop_pending_query(sender_phone)
                                if stashed_q:
                                    satria_ans = await legal_madya_handler.handle_incoming_message(
                                        sender_phone=sender_phone,
                                        message_text=stashed_q,
                                        media_path=req.media_path,
                                        recipient_jid=req.user_id,
                                    )
                                    return (
                                        f"{reply_msg}\n\n━━━━━━━━━━━━━━━━━━━━━━━━\n"
                                        f"📌 *Jawaban atas Pertanyaan Anda Sebelumnya:*\n\n{satria_ans}"
                                    )
                                return reply_msg
                            return reply_msg

                        print(f"[Satria/Onboarding] 📌 Stashing pending query and sending proactive invitation to {sender_phone}")
                        stash_pending_query(sender_phone, req.message)
                        return format_proactive_invitation(sender_phone, req.sender_name)
            except Exception as e:
                print(f"[Satria/Router] ℹ️ Fallback to standard Satria orchestrator: {e}")

        # 2. KASUS CHAT GRUP (Group Chat Kedinasan / Umum Non-GHS):
        else:
            try:
                try:
                    from integrations.whatsapp.whitelist_guard import get_whitelist_user, is_admin_user
                except ImportError:
                    import sys
                    from pathlib import Path
                    uu23_path = Path("/home/aseps/MCP/workspace/evaluasi-uu23-2014")
                    if str(uu23_path) not in sys.path:
                        sys.path.insert(0, str(uu23_path))
                    from serve.whitelist_guard import get_whitelist_user, is_admin_user

                legal_madya_handler = None
                try:
                    from integrations.whatsapp.legal_madya_handler import legal_madya_handler
                except ImportError:
                    pass

                user = get_whitelist_user(sender_phone)
                is_admin = is_admin_user(sender_phone)

                if (is_explicit_satria or req.media_path) and legal_madya_handler:
                    if user or is_admin:
                        u_name = user["full_name"] if user else "Super Admin"
                        print(f"[Satria/LegalMadya] 🏛️ Explicit SATRIA invoked in group '{req.group_name}' by {u_name}")
                        return await legal_madya_handler.handle_incoming_message(
                            sender_phone=sender_phone,
                            message_text=req.message,
                            media_path=req.media_path,
                            recipient_jid=req.user_id,
                        )
                    else:
                        return "⚠️ Fitur *SATRIA Ahli Madya* di grup ini hanya dapat dipicu oleh Pejabat Ditjen Bangda terdaftar."

                print(f"[Satria/GroupRouter] 🤖 Routing group message from {req.sender_name or sender_phone} in '{req.group_name}' to Satria MAF")
            except Exception as e:
                print(f"[Satria/GroupRouter] Error handling group router: {e}")

    return await asyncio.wait_for(
        run_satria_orchestrator(
            user_id=req.user_id,
            platform=req.platform,
            message=req.message,
            sender_id=req.sender_id,
            sender_name=req.sender_name,
            group_name=req.group_name,
            history=req.history,
            conversation_id=req.request_id,
        ),
        timeout=timeout_sec,
    )
