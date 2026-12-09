"""Runner شبیه‌سازی‌شده برای محیط توسعه و تست.

فایل‌های استقرار را واقعاً می‌نویسد تا خروجی قابل بازبینی باشد، ولی
کانتینری بالا نمی‌آورد.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from ..crypto import redact
from .base import BaseRunner, DeployResult, DeploySpec


class SimulatedRunner(BaseRunner):
    name = "simulate"

    def _write(self, spec: DeploySpec, extra: dict) -> None:
        spec.instance_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "deployment_id": spec.deployment_id,
            "user_id": spec.user_id,
            "bot_username": f"fx{spec.deployment_id}_bot",
            "domain": spec.domain,
            "http_port": spec.http_port,
            "webhook": f"https://{spec.domain}/index.php",
            **extra,
        }
        (spec.instance_dir / "simulated_state.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def deploy(self, spec: DeploySpec) -> DeployResult:
        spec.instance_dir.mkdir(parents=True, exist_ok=True)
        (spec.instance_dir / "autoconfig.php").write_text(
            "<?php // simulated deployment\n", encoding="utf-8"
        )
        self._write(spec, {"status": "running"})
        return DeployResult.success(
            bot_username=f"fx{spec.deployment_id}_bot",
            webhook=f"https://{spec.domain}/index.php",
            message="شبیه‌سازی استقرار (DEPLOY_MODE=simulate)",
        )

    def stop(self, spec: DeploySpec) -> DeployResult:
        self._write(spec, {"status": "stopped"})
        return DeployResult.success(message="متوقف شد (شبیه‌سازی)")

    def start(self, spec: DeploySpec) -> DeployResult:
        self._write(spec, {"status": "running"})
        return DeployResult.success(message="روشن شد (شبیه‌سازی)")

    def restart(self, spec: DeploySpec) -> DeployResult:
        self._write(spec, {"status": "running"})
        return DeployResult.success(message="ری‌استارت شد (شبیه‌سازی)")

    def logs(self, spec: DeploySpec, lines: int = 40) -> str:
        state = spec.instance_dir / "simulated_state.json"
        if state.exists():
            return redact(state.read_text(encoding="utf-8"), spec.bot_token)
        return "لاگی ثبت نشده است."

    def wipe(self, spec: DeploySpec) -> None:
        shutil.rmtree(spec.instance_dir, ignore_errors=True)
