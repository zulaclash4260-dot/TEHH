"""تنظیمات مرکزی پلتفرم؛ همه از متغیرهای محیطی خوانده می‌شود."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)


def _int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _list(name: str) -> list[int]:
    raw = os.getenv(name, "")
    out: list[int] = []
    for chunk in raw.replace(";", ",").split(","):
        chunk = chunk.strip()
        if chunk.isdigit():
            out.append(int(chunk))
    return out


@dataclass(frozen=True)
class Settings:
    bot_token: str = os.getenv("BOT_TOKEN", "").strip()
    api_id: int = _int("API_ID", 6)
    api_hash: str = os.getenv("API_HASH", "eb06d4abfb49dc3eeb1aeb98ae0f581e").strip()
    owner_ids: tuple[int, ...] = field(default_factory=lambda: tuple(_list("OWNER_ID")))

    secret_key: str = os.getenv("SECRET_KEY", "").strip()
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'platform.db'}")

    deploy_mode: str = os.getenv("DEPLOY_MODE", "simulate").strip().lower()
    deploy_root: Path = Path(os.getenv("DEPLOY_ROOT", str(BASE_DIR / "instances")))
    faoxima_repo: str = os.getenv(
        "FAOXIMA_REPO", "https://github.com/Mmd-Amir/Faoxima.git"
    ).strip()
    faoxima_template_dir: str = os.getenv("FAOXIMA_TEMPLATE_DIR", "").strip()
    platform_domain: str = os.getenv("PLATFORM_DOMAIN", "example.com").strip()
    traefik_network: str = os.getenv("TRAEFIK_NETWORK", "fxweb").strip()
    http_port_base: int = _int("HTTP_PORT_BASE", 18000)

    trial_days: int = _int("DEFAULT_TRIAL_DAYS", 7)
    trial_max_bots: int = _int("DEFAULT_TRIAL_MAX_BOTS", 1)
    support_username: str = os.getenv("SUPPORT_USERNAME", "").strip()
    premium_emoji: bool = os.getenv("PREMIUM_EMOJI", "1").strip() not in {"0", "false", "no"}

    @property
    def is_owner_configured(self) -> bool:
        return bool(self.owner_ids)

    def is_owner(self, user_id: int | None) -> bool:
        return user_id is not None and user_id in self.owner_ids


settings = Settings()
