import json
from pathlib import Path

from bot.crypto import encrypt
from bot.db import grant_subscription, upsert_user
from bot.models import Deployment, Order, OrderStatus, Plan, Product
from bot.runner import get_runner, set_runner
from bot.runner.simulate import SimulatedRunner
from bot.services import deployments as dep_service
from bot.services import subscriptions as sub_service


def _setup(db, uid=777001):
    user = upsert_user(db, uid, "buyer", "Buyer")
    db.flush()
    grant_subscription(db, uid, db.query(Plan).filter(Plan.code == "basic").one())
    product = db.query(Product).filter(Product.slug == "faoxima").one()
    order = Order(
        user_id=uid,
        product_id=product.id,
        status=OrderStatus.AWAITING_CONFIRM.value,
        token_enc=encrypt("123456789:AAH-test-token-for-deployment-flow"),
        bot_username="fx_test_bot",
        owner_telegram_id="123456789",
    )
    db.add(order)
    db.flush()
    return user, product, order


def test_allocation_is_unique_per_user(db):
    user, _product, _order = _setup(db, 777010)
    first = dep_service.allocate(db, user.id)
    dep = Deployment(
        user_id=user.id,
        order_id=_order.id,
        product_slug="faoxima",
        project_name=str(first["project_name"]),
        instance_dir=str(first["instance_dir"]),
        domain=str(first["domain"]),
        http_port=int(first["http_port"]),
    )
    db.add(dep)
    db.flush()
    second = dep_service.allocate(db, user.id)
    assert second["project_name"] != first["project_name"]
    assert second["domain"] != first["domain"]
    assert second["http_port"] != first["http_port"]
    assert second["domain"].endswith(".bots.example.com")


def test_quota_blocks_second_bot_on_basic_plan(db):
    user, _product, order = _setup(db, 777020)
    dep_service.create_deployment(db, order)
    db.flush()
    ok, reason, used = sub_service.can_create_bot(db, user.id)
    assert ok is False
    assert reason == "quota_exceeded"
    assert used == 1


def test_deploy_writes_instance_and_marks_running(db, monkeypatch):
    set_runner(SimulatedRunner())
    user, product, order = _setup(db, 777030)
    dep = dep_service.create_deployment(db, order)
    db.flush()
    ok, message, _token = dep_service.deploy_sync(dep, order)
    db.flush()

    assert ok is True, message
    assert dep.status == "running"
    assert order.status == OrderStatus.ACTIVE.value
    assert dep.health == "ok"

    state = json.loads((Path(dep.instance_dir) / "simulated_state.json").read_text(encoding="utf-8"))
    assert state["domain"] == dep.domain
    assert state["webhook"] == f"https://{dep.domain}/index.php"
    assert (Path(dep.instance_dir) / "autoconfig.php").exists()

    logs = dep_service.deployment_logs(dep, order)
    assert "running" in logs


def test_stop_and_start_cycle(db):
    set_runner(SimulatedRunner())
    _user, _product, order = _setup(db, 777040)
    dep = dep_service.create_deployment(db, order)
    db.flush()
    assert dep_service.deploy_sync(dep, order)[0]

    ok, _ = dep_service.stop_deployment(dep, order)
    assert ok and dep.status == "stopped"
    ok, _ = dep_service.start_deployment(dep, order)
    assert ok and dep.status == "running"
    ok, _ = dep_service.restart_deployment(dep, order)
    assert ok and dep.status == "running"


def test_build_spec_uses_decrypted_token(db):
    _user, _product, order = _setup(db, 777050)
    dep = dep_service.create_deployment(db, order)
    db.flush()
    spec = dep_service.build_spec(dep, order)
    assert spec.bot_token == "123456789:AAH-test-token-for-deployment-flow"
    assert spec.owner_telegram_id == "123456789"
    assert spec.project_name == dep.project_name
    assert get_runner().name == "simulate"


def test_ip_mode_without_domain_uses_ip_and_port(db, monkeypatch):
    """بدون دامنه: آدرس ربات باید IP:PORT باشد و وب‌هوک روی http بسته شود."""
    from dataclasses import replace

    set_runner(SimulatedRunner())
    ip_settings = replace(dep_service.settings, platform_domain="", platform_ip="203.0.113.10")
    monkeypatch.setattr(dep_service, "settings", ip_settings)
    assert ip_settings.tls_enabled is False
    assert ip_settings.public_scheme == "http"

    _user, _product, order = _setup(db, 777060)
    dep = dep_service.create_deployment(db, order)
    db.flush()
    assert dep.domain == f"203.0.113.10:{dep.http_port}"

    ok, message, _token = dep_service.deploy_sync(dep, order)
    assert ok is True, message
    state = json.loads((Path(dep.instance_dir) / "simulated_state.json").read_text(encoding="utf-8"))
    assert state["webhook"] == f"http://{dep.domain}/index.php"


def test_ip_given_as_platform_domain_is_detected_as_ip_mode():
    """اگر کاربر IP را جای دامنه بگذارد، پلتفرم نباید دنبال SSL/زیردامنه برود."""
    from dataclasses import replace

    from bot.config import settings

    ip_settings = replace(settings, platform_domain="203.0.113.10", platform_ip="")
    assert ip_settings.tls_enabled is False
    assert ip_settings.public_ip == "203.0.113.10"
    assert ip_settings.public_url(ip_settings.bot_host("fx777061_1", 18001)) == "http://203.0.113.10:18001"

    domain_settings = replace(settings, platform_domain="bots.example.com", platform_ip="")
    assert domain_settings.tls_enabled is True
    assert domain_settings.public_url(domain_settings.bot_host("fx777061_1", 18001)) == (
        "https://fx777061_1.bots.example.com"
    )


def test_docker_override_in_ip_mode_publishes_port_instead_of_traefik(tmp_path):
    from bot.config import settings
    from bot.runner.base import DeploySpec
    from bot.runner.docker_compose import DockerComposeRunner

    runner = DockerComposeRunner(cache_root=tmp_path)
    spec = DeploySpec(
        deployment_id=1,
        user_id=1,
        project_name="fx777070_1",
        instance_dir=tmp_path / "fx777070_1",
        domain="203.0.113.10:18005",
        http_port=18005,
        bot_token="123456789:AAH-test-token-for-deployment-flow",
        owner_telegram_id="123456789",
        repo_url="https://github.com/Mmd-Amir/Faoxima.git",
        tls=False,
    )
    assert spec.base_url == "http://203.0.113.10:18005"

    override = runner._override_yaml(spec)
    assert "18005:80" in override
    assert "traefik" not in override
    assert settings.tls_enabled is True  # تنظیمات تست دست‌نخورده می‌ماند
