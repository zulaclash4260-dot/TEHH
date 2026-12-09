"""قرارداد مشترک Runner‌ها."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DeploySpec:
    deployment_id: int
    user_id: int
    project_name: str
    instance_dir: Path
    domain: str
    http_port: int
    bot_token: str
    owner_telegram_id: str
    repo_url: str
    template_dir: str = ""
    traefik_network: str = "fxweb"
    tls: bool = True

    @property
    def base_url(self) -> str:
        """آدرس عمومی نمونه: با دامنه https، بدون دامنه http روی IP:PORT."""
        return f"{'https' if self.tls else 'http'}://{self.domain}"


@dataclass
class DeployResult:
    ok: bool
    message: str = ""
    bot_username: str | None = None
    webhook: str | None = None

    @classmethod
    def success(
        cls, bot_username: str | None = None, webhook: str | None = None, message: str = ""
    ) -> "DeployResult":
        return cls(ok=True, message=message, bot_username=bot_username, webhook=webhook)

    @classmethod
    def failure(cls, message: str) -> "DeployResult":
        return cls(ok=False, message=message)


class RunnerError(RuntimeError):
    pass


class BaseRunner(ABC):
    """رابط مشترک؛ هر پیاده‌سازی چرخهٔ عمر یک نمونه را مدیریت می‌کند."""

    name: str = "base"

    @abstractmethod
    def deploy(self, spec: DeploySpec) -> DeployResult:
        """نمونه را می‌سازد و بالا می‌آورد."""

    @abstractmethod
    def stop(self, spec: DeploySpec) -> DeployResult:
        """نمونه را متوقف می‌کند."""

    @abstractmethod
    def start(self, spec: DeploySpec) -> DeployResult:
        """نمونهٔ متوقف‌شده را دوباره بالا می‌آورد."""

    @abstractmethod
    def restart(self, spec: DeploySpec) -> DeployResult:
        """نمونه را ری‌استارت می‌کند."""

    @abstractmethod
    def logs(self, spec: DeploySpec, lines: int = 40) -> str:
        """آخرین خطوط لاگ نمونه."""
