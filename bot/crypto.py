"""رمزنگاری توکن ربات‌ها پیش از ذخیره در دیتابیس."""

from __future__ import annotations

import base64
import hashlib
import secrets

from cryptography.fernet import Fernet, InvalidToken

from .config import BASE_DIR, settings

_KEY_FILE = BASE_DIR / "data" / ".fernet.key"


def _derive_key(raw: str) -> bytes:
    digest = hashlib.sha256(raw.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _load_key() -> bytes:
    if settings.secret_key:
        return _derive_key(settings.secret_key)
    _KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    if _KEY_FILE.exists():
        return _KEY_FILE.read_bytes().strip()
    key = Fernet.generate_key()
    _KEY_FILE.write_bytes(key)
    try:
        _KEY_FILE.chmod(0o600)
    except OSError:
        pass
    return key


_cipher: Fernet | None = None


def _fernet() -> Fernet:
    global _cipher
    if _cipher is None:
        _cipher = Fernet(_load_key())
    return _cipher


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""


def mask_token(token: str) -> str:
    """نمایش امن توکن در پیام‌ها و لاگ‌ها."""
    if not token:
        return "—"
    parts = token.split(":", 1)
    if len(parts) == 2:
        return f"{parts[0][:4]}••••••••"
    return token[:4] + "••••••••"


def redact(text: str, secret: str) -> str:
    if secret and len(secret) > 6:
        return text.replace(secret, mask_token(secret))
    return text
