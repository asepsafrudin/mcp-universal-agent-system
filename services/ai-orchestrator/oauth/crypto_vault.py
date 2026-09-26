"""
crypto_vault.py — Enkripsi dan Dekripsi Token OAuth Medsos menggunakan AES-256-GCM.
Menjamin kepatuhan UU No. 27/2022 (PDP) dengan Zero Raw Token Exposure.
"""

import os
import base64
import hashlib
from typing import Optional
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# Kunci master diambil dari .env.secrets atau di-derive dari SECRET_KEY sistem
_MASTER_SECRET = os.getenv("OAUTH_MASTER_ENCRYPTION_KEY") or os.getenv("SECRET_KEY") or "satria_bangda_mcp_secure_master_vault_2026"

def _derive_key(salt: str = "satria_salt_2026") -> bytes:
    """Derivasi kunci 256-bit (32 bytes) menggunakan SHA-256."""
    seed = f"{_MASTER_SECRET}:{salt}".encode("utf-8")
    return hashlib.sha256(seed).digest()

def encrypt_token(plain_token: str, user_id: str = "") -> str:
    """
    Enkripsi token OAuth plaintext menggunakan AES-256-GCM.
    Menghasilkan string Base64 yang berisi nonce + ciphertext + tag.
    """
    if not plain_token:
        return ""
    
    key = _derive_key(salt=user_id or "satria_default")
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)  # 96-bit nonce standar GCM
    
    ciphertext = aesgcm.encrypt(nonce, plain_token.encode("utf-8"), None)
    payload = nonce + ciphertext
    return base64.b64encode(payload).decode("utf-8")

def decrypt_token(encrypted_token_b64: str, user_id: str = "") -> str:
    """
    Dekripsi ciphertext Base64 menjadi plaintext token asli.
    """
    if not encrypted_token_b64:
        return ""
    
    try:
        key = _derive_key(salt=user_id or "satria_default")
        aesgcm = AESGCM(key)
        payload = base64.b64decode(encrypted_token_b64.encode("utf-8"))
        
        nonce = payload[:12]
        ciphertext = payload[12:]
        
        decrypted_bytes = aesgcm.decrypt(nonce, ciphertext, None)
        return decrypted_bytes.decode("utf-8")
    except Exception as e:
        raise ValueError(f"Gagal mendekripsi token kredensial: {e}")
