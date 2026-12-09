from __future__ import annotations

from ..config import settings
from .base import BaseRunner
from .docker_compose import DockerComposeRunner
from .simulate import SimulatedRunner

_runner: BaseRunner | None = None


def get_runner() -> BaseRunner:
    global _runner
    if _runner is None:
        _runner = (
            DockerComposeRunner(cache_root=settings.deploy_root / "_cache")
            if settings.deploy_mode == "docker"
            else SimulatedRunner()
        )
    return _runner


def set_runner(runner: BaseRunner) -> None:
    """برای تست‌ها و سوییچ زمان اجرا."""
    global _runner
    _runner = runner
