"""Runner واقعی: هر کاربر یک استک docker compose جداگانه.

هر نمونه در پوشهٔ خودش کلون می‌شود، `.env` مخصوص خودش را دارد، پورت و
نام پروژهٔ یکتا می‌گیرد و nginx آن پشت Traefik سرو می‌شود. توکن فقط در
همان پوشه و به‌صورت رمزنگاری‌شده در دیتابیس پلتفرم ذخیره می‌شود.
"""

from __future__ import annotations

import json
import secrets
import shutil
import subprocess
import time
from pathlib import Path

from ..crypto import redact
from .base import BaseRunner, DeployResult, DeploySpec

NGINX_TEMPLATE = Path(__file__).resolve().parents[2] / "deploy" / "faoxima" / "nginx.conf.template"
AUTOCONFIG = Path(__file__).resolve().parents[2] / "deploy" / "faoxima" / "autoconfig.php"
FAOXIMA_ROOT = Path(__file__).resolve().parents[2].parent / "faoxima"


class DockerComposeRunner(BaseRunner):
    name = "docker"

    def __init__(self, cache_root: Path | None = None, build_timeout: int = 1800):
        self.cache_root = cache_root
        self.build_timeout = build_timeout

    # ---------- helpers ----------

    def _run(self, args: list[str], cwd: Path | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
        return subprocess.run(
            args,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    def _compose(self, spec: DeploySpec, *args: str, timeout: int = 600) -> subprocess.CompletedProcess:
        return self._run(
            [
                "docker",
                "compose",
                "-p",
                spec.project_name,
                "--project-directory",
                str(spec.instance_dir),
                *args,
            ],
            cwd=spec.instance_dir,
            timeout=timeout,
        )

    def _log(self, spec: DeploySpec, text: str) -> None:
        try:
            with (spec.instance_dir / "deploy.log").open("a", encoding="utf-8") as fh:
                fh.write(f"[{time.strftime('%H:%M:%S')}] {redact(text, spec.bot_token)}\n")
        except OSError:
            pass

    def _source_dir(self, spec: DeploySpec) -> Path:
        """کلون/کپی سورس فاکسیما (با کش مشترک برای صرفه‌جویی)."""
        if spec.template_dir and Path(spec.template_dir).is_dir():
            return Path(spec.template_dir)
        cache_root = self.cache_root or (spec.instance_dir.parent / "_cache")
        cache_root.mkdir(parents=True, exist_ok=True)
        cached = cache_root / "faoxima"
        if not (cached / "docker-compose.yml").is_file():
            if cached.exists():
                shutil.rmtree(cached, ignore_errors=True)
            result = self._run(
                ["git", "clone", "--depth", "1", spec.repo_url, str(cached)], timeout=600
            )
            if result.returncode != 0:
                raise RuntimeError(f"clone failed: {result.stderr.strip()[:300]}")
        return cached

    def _prepare(self, spec: DeploySpec) -> None:
        if spec.instance_dir.exists() and (spec.instance_dir / "docker-compose.yml").is_file():
            return
        spec.instance_dir.mkdir(parents=True, exist_ok=True)
        source = self._source_dir(spec)
        if source == spec.instance_dir:
            return
        if (source / "docker-compose.yml").is_file():
            cache_root = spec.instance_dir.parent / "_cache"
            if source.parent == cache_root:
                result = self._run(
                    ["git", "clone", "--depth", "1", str(source), str(spec.instance_dir)],
                    timeout=600,
                )
                if result.returncode == 0:
                    return
            shutil.copytree(source, spec.instance_dir, dirs_exist_ok=True)

        nginx_dir = spec.instance_dir / "nginx" / "conf.d"
        nginx_dir.mkdir(parents=True, exist_ok=True)
        (nginx_dir / "default.conf").write_text(
            NGINX_TEMPLATE.read_text(encoding="utf-8").replace("__DOMAIN__", spec.domain),
            encoding="utf-8",
        )
        (spec.instance_dir / "bots").mkdir(exist_ok=True)
        shutil.copy2(AUTOCONFIG, spec.instance_dir / "autoconfig.php")

        db_password = secrets.token_urlsafe(24)
        root_password = secrets.token_urlsafe(24)
        webhook_secret = secrets.token_hex(24)
        env = {
            "COMPOSE_PROJECT_NAME": spec.project_name,
            "DOMAIN": spec.domain,
            "PUBLIC_SCHEME": "https" if spec.tls else "http",
            "URL_PATH": "",
            "HTTP_PORT": str(spec.http_port),
            "HTTPS_PORT": "443",
            "MYSQL_ROOT_PASSWORD": root_password,
            "MYSQL_DATABASE": "faoxima",
            "MYSQL_USER": "faoxima",
            "MYSQL_PASSWORD": db_password,
            "DB_HOST": "db",
            "PUID": "33",
            "PGID": "33",
            "BOTS_DIR": str((spec.instance_dir / "bots").resolve()),
            "PMA_ENABLED": "0",
            "PMA_DISABLE_MIGRATION_DONE": "1",
            "TELEGRAM_BOT_TOKEN": spec.bot_token,
            "TELEGRAM_ADMIN_ID": spec.owner_telegram_id,
            "WEBHOOK_SECRET": webhook_secret,
            "TZ": "Asia/Tehran",
        }
        (spec.instance_dir / ".env").write_text(
            "\n".join(f"{k}={v}" for k, v in env.items()) + "\n", encoding="utf-8"
        )
        try:
            (spec.instance_dir / ".env").chmod(0o600)
        except OSError:
            pass
        (spec.instance_dir / "docker-compose.override.yml").write_text(
            self._override_yaml(spec), encoding="utf-8"
        )

    def _override_yaml(self, spec: DeploySpec) -> str:
        if not spec.tls:
            return f"""# ساخته‌شده توسط پلتفرم ربات‌ساز — دستی ویرایش نکنید
# حالت بدون دامنه: ربات روی پورت اختصاصی خودش با IP سرور بالا می‌آید
services:
  nginx:
    ports: !reset ["{spec.http_port}:80"]
    labels: !reset []
  certbot:
    profiles: ["tls"]
"""
        router = spec.project_name.replace("_", "-")
        return f"""# ساخته‌شده توسط پلتفرم ربات‌ساز — دستی ویرایش نکنید
services:
  nginx:
    ports: !reset []
    networks:
      default: {{}}
      web: {{}}
    labels:
      - traefik.enable=true
      - traefik.docker.network={spec.traefik_network}
      - traefik.http.routers.{router}.rule=Host(`{spec.domain}`)
      - traefik.http.routers.{router}.entrypoints=websecure
      - traefik.http.routers.{router}.tls.certresolver=letsencrypt
      - traefik.http.services.{router}.loadbalancer.server.port=80
  certbot:
    profiles: ["tls"]
networks:
  web:
    external: true
    name: {spec.traefik_network}
"""

    def _wait_app(self, spec: DeploySpec, timeout: int = 240) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            result = self._compose(spec, "ps", "--status", "running", "-q", "app", timeout=60)
            if result.returncode == 0 and result.stdout.strip():
                return True
            time.sleep(5)
        return False

    # ---------- API ----------

    def deploy(self, spec: DeploySpec) -> DeployResult:
        try:
            self._prepare(spec)
        except Exception as exc:  # noqa: BLE001 - پیام به کاربر داده می‌شود
            return DeployResult.failure(f"آماده‌سازی سورس ناموفق بود: {exc}")

        build = self._compose(spec, "build", "--pull", timeout=self.build_timeout)
        self._log(spec, f"build rc={build.returncode}\n{build.stderr[-4000:]}")
        if build.returncode != 0:
            return DeployResult.failure(f"build ناموفق: {build.stderr.strip()[-400:]}")

        up = self._compose(spec, "up", "-d", timeout=600)
        self._log(spec, f"up rc={up.returncode}\n{up.stderr[-4000:]}")
        if up.returncode != 0:
            return DeployResult.failure(f"اجرای کانتینرها ناموفق: {up.stderr.strip()[-400:]}")

        if not self._wait_app(spec):
            return DeployResult.failure("کانتینر اپ بالا نیامد (timeout)")

        payload = self._autoconfig(spec)
        if payload is None:
            return DeployResult.failure("اجرای نصب خودکار ناموفق بود")
        if not payload.get("ok"):
            return DeployResult.failure(
                f"{payload.get('stage', 'install')}: {payload.get('error', 'خطای نامشخص')}"
            )
        return DeployResult.success(
            bot_username=payload.get("bot_username"),
            webhook=payload.get("webhook"),
            message="استقرار کامل شد",
        )

    def _autoconfig(self, spec: DeploySpec) -> dict | None:
        last: dict | None = None
        for _ in range(6):
            result = self._compose(
                spec, "exec", "-T", "app", "php", "/var/www/faoxima/autoconfig.php", timeout=300
            )
            self._log(spec, f"autoconfig rc={result.returncode}\n{result.stdout[-2000:]}{result.stderr[-1000:]}")
            for line in reversed(result.stdout.strip().splitlines()):
                line = line.strip()
                if line.startswith("{"):
                    try:
                        last = json.loads(line)
                        break
                    except json.JSONDecodeError:
                        continue
            if last and last.get("ok"):
                return last
            if last and last.get("stage") in {"env", "validate", "getMe", "admin"}:
                return last
            time.sleep(10)
        return last

    def stop(self, spec: DeploySpec) -> DeployResult:
        result = self._compose(spec, "stop", timeout=180)
        return (
            DeployResult.success(message="متوقف شد")
            if result.returncode == 0
            else DeployResult.failure(result.stderr.strip()[-300:])
        )

    def start(self, spec: DeploySpec) -> DeployResult:
        result = self._compose(spec, "start", timeout=180)
        return (
            DeployResult.success(message="روشن شد")
            if result.returncode == 0
            else DeployResult.failure(result.stderr.strip()[-300:])
        )

    def restart(self, spec: DeploySpec) -> DeployResult:
        result = self._compose(spec, "restart", timeout=300)
        return (
            DeployResult.success(message="ری‌استارت شد")
            if result.returncode == 0
            else DeployResult.failure(result.stderr.strip()[-300:])
        )

    def logs(self, spec: DeploySpec, lines: int = 40) -> str:
        result = self._compose(spec, "logs", "--tail", str(lines), "--no-color", timeout=120)
        text = (result.stdout or "") + (result.stderr or "")
        return redact(text or "لاگی موجود نیست.", spec.bot_token)
