"""تست نقطهٔ ورود: ربات باید بعد از اتصال منتظر بماند و خطای اتصال را دوباره تلاش کند."""

from __future__ import annotations

import asyncio
import types

import bot.main as main_module


class FakeClient:
    def __init__(self) -> None:
        self.me = types.SimpleNamespace(username="stub_bot", id=1)
        self.started = False
        self.stopped = False

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.stopped = True


def test_serve_waits_until_stop_and_writes_heartbeat(monkeypatch, tmp_path):
    client = FakeClient()
    stop = asyncio.Event()
    ready = tmp_path / "bot-ready"

    monkeypatch.setattr(main_module, "build_client", lambda: client)
    monkeypatch.setattr(main_module, "register_handlers", lambda app: None)
    monkeypatch.setattr(main_module, "_stop_event", lambda: stop)
    monkeypatch.setattr(main_module, "READY_FILE", ready)

    stop.set()
    assert asyncio.run(main_module.serve()) == 0

    assert client.started and client.stopped
    assert ready.exists()


def test_start_with_retry_recovers_from_connection_error(monkeypatch):
    delays: list[int] = []

    async def fake_sleep(delay: float) -> None:
        delays.append(int(delay))

    monkeypatch.setattr(main_module.asyncio, "sleep", fake_sleep)

    attempts = 0

    class Flaky:
        async def start(self) -> None:
            nonlocal attempts
            attempts += 1
            if attempts < 3:
                raise ConnectionError("telegram unreachable")

    asyncio.run(main_module.start_with_retry(Flaky()))

    assert attempts == 3
    assert delays == [5, 10]
