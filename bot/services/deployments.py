"""منطق استقرار: تخصیص دامنه/پورت، ساخت spec و اجرای Runner."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..crypto import decrypt, redact
from ..models import Deployment, DeploymentStatus, Order, OrderStatus
from ..runner import get_runner
from ..runner.base import DeploySpec
from .telegram import webhook_info

_SLUG_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"


def _slug_for(user_id: int, index: int) -> str:
    number = (user_id * 31 + index) % (36**5)
    slug = ""
    for _ in range(5):
        number, rem = divmod(number, 36)
        slug = _SLUG_ALPHABET[rem] + slug
    return f"{slug}-{index}"


def allocate(db: Session, user_id: int) -> dict[str, object]:
    """نام پروژه، دامنه و پورت یکتا برای استقرار جدید."""
    if not settings.tls_enabled and not settings.public_ip:
        raise RuntimeError(
            "نه دامنه و نه IP تنظیم شده؛ PLATFORM_DOMAIN (دامنه) یا PLATFORM_IP (آی‌پی سرور) را در .env بگذارید"
        )

    used_ports = {
        int(port)
        for port in db.scalars(select(Deployment.http_port)).all()
        if port is not None
    }
    port = settings.http_port_base
    while port in used_ports:
        port += 1

    count = db.scalar(
        select(func.count(Deployment.id)).where(Deployment.user_id == user_id)
    ) or 0
    index = int(count) + 1
    for attempt in range(0, 50):
        slug = _slug_for(user_id, index + attempt)
        host = settings.bot_host(slug, port)
        project = f"fx{user_id}_{index + attempt}"
        taken = db.scalar(select(Deployment.id).where(Deployment.project_name == project))
        taken_domain = db.scalar(select(Deployment.id).where(Deployment.domain == host))
        if not taken and not taken_domain:
            break
    else:  # pragma: no cover - عملاً رخ نمی‌دهد
        raise RuntimeError("ظرفیت تخصیص دامنه پر شده است")

    return {
        "project_name": project,
        "domain": host,
        "http_port": port,
        "instance_dir": settings.deploy_root / project,
    }


def create_deployment(db: Session, order: Order) -> Deployment:
    slot = allocate(db, order.user_id)
    dep = Deployment(
        user_id=order.user_id,
        order_id=order.id,
        product_slug=order.product.slug,
        project_name=str(slot["project_name"]),
        instance_dir=str(slot["instance_dir"]),
        domain=str(slot["domain"]),
        http_port=int(slot["http_port"]),
        status=DeploymentStatus.QUEUED.value,
    )
    db.add(dep)
    db.flush()
    order.status = OrderStatus.DEPLOYING.value
    return dep


def build_spec(dep: Deployment, order: Order) -> DeploySpec:
    return DeploySpec(
        deployment_id=dep.id,
        user_id=dep.user_id,
        project_name=dep.project_name,
        instance_dir=Path(dep.instance_dir),
        domain=dep.domain,
        http_port=dep.http_port,
        bot_token=decrypt(order.token_enc or ""),
        owner_telegram_id=order.owner_telegram_id or "",
        repo_url=order.product.repo_url,
        template_dir=settings.faoxima_template_dir,
        traefik_network=settings.traefik_network,
        tls=settings.tls_enabled,
    )


def deploy_sync(dep: Deployment, order: Order) -> tuple[bool, str, str | None]:
    """اجرای واقعی Runner؛ در thread جداگانه صدا زده می‌شود."""
    spec = build_spec(dep, order)
    dep.status = DeploymentStatus.BUILDING.value
    dep.updated_at = datetime.now(timezone.utc)
    result = get_runner().deploy(spec)
    if not result.ok:
        dep.status = DeploymentStatus.FAILED.value
        dep.last_error = redact(result.message, spec.bot_token)[:1000]
        dep.health = "failed"
        return False, dep.last_error, spec.bot_token

    hook = webhook_info(spec.bot_token)
    expected = f"{spec.base_url}/index.php"
    actual = str(hook.get("url") or "")
    if actual and actual != expected:
        dep.health = f"webhook mismatch: {actual[:120]}"
    else:
        dep.health = "ok"

    dep.status = DeploymentStatus.RUNNING.value
    dep.last_error = None
    dep.updated_at = datetime.now(timezone.utc)
    order.status = OrderStatus.ACTIVE.value
    return True, "ok", spec.bot_token


async def deploy_async(dep: Deployment, order: Order) -> tuple[bool, str]:
    ok, message, _token = await asyncio.to_thread(deploy_sync, dep, order)
    return ok, message


def stop_deployment(dep: Deployment, order: Order) -> tuple[bool, str]:
    result = get_runner().stop(build_spec(dep, order))
    if result.ok:
        dep.status = DeploymentStatus.STOPPED.value
    return result.ok, result.message


def start_deployment(dep: Deployment, order: Order) -> tuple[bool, str]:
    result = get_runner().start(build_spec(dep, order))
    if result.ok:
        dep.status = DeploymentStatus.RUNNING.value
    return result.ok, result.message


def restart_deployment(dep: Deployment, order: Order) -> tuple[bool, str]:
    result = get_runner().restart(build_spec(dep, order))
    if result.ok:
        dep.status = DeploymentStatus.RUNNING.value
    return result.ok, result.message


def deployment_logs(dep: Deployment, order: Order, lines: int = 40) -> str:
    return get_runner().logs(build_spec(dep, order), lines=lines)
