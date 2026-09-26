"""
oauth_manager.py — Manajemen Otorisasi OAuth 2.0, Izin Consent Medsos, dan Workflow Human-in-the-Loop.
"""

import os
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
import psycopg
from dotenv import load_dotenv

from .crypto_vault import encrypt_token, decrypt_token

logger = logging.getLogger("satria_oauth")

load_dotenv("/home/aseps/MCP/config/env/.env.workspace")
load_dotenv("/home/aseps/MCP/config/env/.env.secrets")

def _get_db_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        pg_user = os.getenv("POSTGRES_USER", "mcp_user")
        pg_pass = os.getenv("POSTGRES_PASSWORD", "")
        pg_host = os.getenv("POSTGRES_HOST", "127.0.0.1")
        pg_port = os.getenv("POSTGRES_PORT", "5433")
        pg_db   = os.getenv("POSTGRES_DB", "mcp_knowledge")
        url = f"postgresql://{pg_user}:{pg_pass}@{pg_host}:{pg_port}/{pg_db}"
    return url.replace("@localhost:", "@127.0.0.1:")

def register_social_consent(
    whatsapp_id: str,
    platform: str,
    account_handle: str,
    oauth_token: str,
    account_id: Optional[str] = None,
    account_type: str = "personal",
    oauth_refresh_token: Optional[str] = None,
    token_expires_at: Optional[datetime] = None,
    scopes: Optional[List[str]] = None,
    user_nip: Optional[str] = None,
    rbac_role: Optional[str] = None,
    consent_source: str = "whatsapp_oauth_flow"
) -> Dict[str, Any]:
    """
    Mendaftarkan atau memperbarui akun media sosial pengguna dengan persetujuan eksplisit.
    """
    token_enc = encrypt_token(oauth_token, user_id=whatsapp_id)
    refresh_enc = encrypt_token(oauth_refresh_token, user_id=whatsapp_id) if oauth_refresh_token else None
    scopes_list = scopes or ["read", "tweet.read", "tweet.write"]

    sql = """
        INSERT INTO public.user_social_credentials (
            whatsapp_id, user_nip, platform, account_handle, account_id, account_type,
            oauth_token_encrypted, oauth_refresh_token_encrypted, token_expires_at,
            scopes, consent_status, consent_given_at, consent_source, rbac_role_at_consent,
            updated_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s,
            %s, %s, %s,
            %s, 'ACTIVE', NOW(), %s, %s,
            NOW()
        )
        ON CONFLICT (whatsapp_id, platform, account_handle) DO UPDATE SET
            oauth_token_encrypted = EXCLUDED.oauth_token_encrypted,
            oauth_refresh_token_encrypted = EXCLUDED.oauth_refresh_token_encrypted,
            token_expires_at = EXCLUDED.token_expires_at,
            scopes = EXCLUDED.scopes,
            consent_status = 'ACTIVE',
            consent_given_at = NOW(),
            consent_revoked_at = NULL,
            updated_at = NOW()
        RETURNING id, whatsapp_id, platform, account_handle, account_type, consent_status;
    """
    with psycopg.connect(_get_db_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (
                whatsapp_id, user_nip, platform.lower(), account_handle, account_id, account_type,
                token_enc, refresh_enc, token_expires_at,
                scopes_list, consent_source, rbac_role
            ))
            row = cur.fetchone()
            conn.commit()
            return {
                "id": row[0],
                "whatsapp_id": row[1],
                "platform": row[2],
                "account_handle": row[3],
                "account_type": row[4],
                "consent_status": row[5]
            }

def get_active_social_credential(whatsapp_id: str, platform: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Mengambil daftar kredensial aktif pengguna untuk platform tertentu atau semua platform.
    """
    sql = """
        SELECT id, whatsapp_id, user_nip, platform, account_handle, account_id, account_type,
               scopes, consent_status, allowed_actions, oauth_token_encrypted
        FROM public.user_social_credentials
        WHERE whatsapp_id = %s AND consent_status = 'ACTIVE'
    """
    params = [whatsapp_id]
    if platform:
        sql += " AND platform = %s"
        params.append(platform.lower())
    
    with psycopg.connect(_get_db_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            results = []
            for r in rows:
                results.append({
                    "id": r[0],
                    "whatsapp_id": r[1],
                    "user_nip": r[2],
                    "platform": r[3],
                    "account_handle": r[4],
                    "account_id": r[5],
                    "account_type": r[6],
                    "scopes": r[7],
                    "consent_status": r[8],
                    "allowed_actions": r[9],
                    "has_token": bool(r[10])
                })
            return results

def revoke_social_consent(whatsapp_id: str, platform: str, account_handle: Optional[str] = None) -> bool:
    """
    Mencabut izin persetujuan akun media sosial (Right to Revoke).
    """
    sql = """
        UPDATE public.user_social_credentials
        SET consent_status = 'REVOKED',
            consent_revoked_at = NOW(),
            updated_at = NOW()
        WHERE whatsapp_id = %s AND platform = %s
    """
    params = [whatsapp_id, platform.lower()]
    if account_handle:
        sql += " AND account_handle = %s"
        params.append(account_handle)

    with psycopg.connect(_get_db_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            conn.commit()
            return cur.rowcount > 0

def create_post_draft(
    whatsapp_id: str,
    platform: str,
    draft_content: str,
    topic_category: str = "Umum",
    media_urls: Optional[List[str]] = None,
    credential_id: Optional[int] = None,
    target_account_handle: Optional[str] = None
) -> Dict[str, Any]:
    """
    Menyimpan draf postingan baru yang menunggu persetujuan (*Human-in-the-Loop*).
    """
    sql = """
        INSERT INTO public.social_media_post_drafts (
            credential_id, whatsapp_id, platform, topic_category,
            draft_content, media_urls, target_account_handle, approval_status
        ) VALUES (
            %s, %s, %s, %s,
            %s, %s, %s, 'PENDING_APPROVAL'
        )
        RETURNING id, whatsapp_id, platform, topic_category, draft_content, approval_status, created_at;
    """
    with psycopg.connect(_get_db_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (
                credential_id, whatsapp_id, platform.lower(), topic_category,
                draft_content, media_urls, target_account_handle
            ))
            row = cur.fetchone()
            conn.commit()
            return {
                "draft_id": row[0],
                "whatsapp_id": row[1],
                "platform": row[2],
                "topic_category": row[3],
                "draft_content": row[4],
                "approval_status": row[5],
                "created_at": row[6]
            }

def get_pending_drafts(whatsapp_id: str) -> List[Dict[str, Any]]:
    """
    Mengambil daftar draf postingan yang menunggu persetujuan pengguna.
    """
    sql = """
        SELECT id, platform, topic_category, draft_content, target_account_handle, created_at
        FROM public.social_media_post_drafts
        WHERE whatsapp_id = %s AND approval_status = 'PENDING_APPROVAL'
        ORDER BY id DESC LIMIT 5;
    """
    with psycopg.connect(_get_db_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (whatsapp_id,))
            rows = cur.fetchall()
            return [{
                "draft_id": r[0],
                "platform": r[1],
                "topic_category": r[2],
                "draft_content": r[3],
                "target_account_handle": r[4],
                "created_at": r[5]
            } for r in rows]

def update_draft_status(
    draft_id: int,
    status: str,
    approved_by: Optional[str] = None,
    rejection_reason: Optional[str] = None,
    platform_post_id: Optional[str] = None,
    platform_post_url: Optional[str] = None,
    error_message: Optional[str] = None
) -> bool:
    """
    Memperbarui status draf setelah disetujui, ditolak, atau berhasil dipublikasikan.
    """
    sql = """
        UPDATE public.social_media_post_drafts
        SET approval_status = %s,
            approved_by = COALESCE(%s, approved_by),
            approved_at = CASE WHEN %s = 'APPROVED' THEN NOW() ELSE approved_at END,
            published_at = CASE WHEN %s = 'PUBLISHED' THEN NOW() ELSE published_at END,
            rejection_reason = COALESCE(%s, rejection_reason),
            platform_post_id = COALESCE(%s, platform_post_id),
            platform_post_url = COALESCE(%s, platform_post_url),
            error_message = COALESCE(%s, error_message)
        WHERE id = %s
    """
    with psycopg.connect(_get_db_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (
                status, approved_by, status, status, rejection_reason,
                platform_post_id, platform_post_url, error_message, draft_id
            ))
            conn.commit()
            return cur.rowcount > 0
