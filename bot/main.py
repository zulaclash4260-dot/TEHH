"""نقطهٔ ورود پلتفرم: راه‌اندازی Kurigram و ثبت هندلرها."""

from __future__ import annotations

import asyncio
import logging
import os
import signal
import sys
import time
from pathlib import Path

from pyrogram import Client

from .config import settings
from .db import expire_stale_subscriptions, init_db, session_scope
from .handlers import admin, common, mybots, shop, subscription

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
log = logging.getLogger("platform")

# فایلی که هر ۳۰ ثانیه تازه می‌شود؛ healthcheck داکر از روی آن می‌فهمد
# ربات واقعاً زنده است، نه فقط اینکه پروسه بالاست.
READY_FILE = Path(os.environ.get("BOT_READY_FILE", "/tmp/bot-ready"))
HEARTBEAT_SECONDS = 30
MAINTENANCE_SECONDS = 3600


def build_client() -> Client:
    return Client(
        name="platform_bot",
        api_id=settings.api_id,
        api_hash=settings.api_hash,
        bot_token=settings.bot_token,
        workers=8,
        sleep_threshold=30,
        # نشست در حافظه: فایل .session در لایهٔ کانتینر نه لازم است نه مطلوب
        in_memory=True,
    )


def register_handlers(app: Client) -> None:
    for module in (common, shop, mybots, subscription, admin):
        module.register(app)
        log.info("handlers registered: %s", module.__name__.rsplit(".", 1)[-1])


def touch_ready() -> None:
    try:
        READY_FILE.parent.mkdir(parents=True, exist_ok=True)
        READY_FILE.write_text(str(int(time.time())), encoding="utf-8")
    except OSError:
        log.debug("could not write %s", READY_FILE, exc_info=True)


async def start_with_retry(app: Client) -> None:
    """اتصال به تلگرام با تلاش دوباره؛ یک قطعی کوتاه نباید کانتینر را بکشد."""
    delay = 5
    while True:
        try:
            await app.start()
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - هر خطای اتصال باید دوباره تلاش شود
            log.error(
                "اتصال به تلگرام برقرار نشد (%s: %s)؛ %s ثانیه دیگر تلاش می‌شود",
                type(exc).__name__,
                exc,
                delay,
            )
            await asyncio.sleep(delay)
            delay = min(delay * 2, 60)


async def maintenance_loop() -> None:
    while True:
        try:
            with session_scope() as db:
                expired = expire_stale_subscriptions(db)
            if expired:
                log.info("subscriptions expired: %s", expired)
        except Exception:  # noqa: BLE001 - حلقه نباید بمیرد
            log.exception("maintenance failed")
        await asyncio.sleep(MAINTENANCE_SECONDS)


async def heartbeat_loop() -> None:
    while True:
        touch_ready()
        await asyncio.sleep(HEARTBEAT_SECONDS)


def _stop_event() -> asyncio.Event:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()

    def request_stop(*_: object) -> None:
        log.info("stop signal received; shutting down")
        stop.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, request_stop)
        except NotImplementedError:  # ویندوز
            signal.signal(sig, request_stop)
    return stop


async def serve() -> int:
    init_db()
    app = build_client()
    register_handlers(app)

    await start_with_retry(app)
    me = app.me
    log.info("bot @%s is up (id=%s)", me.username, me.id)

    touch_ready()
    tasks = [
        asyncio.create_task(maintenance_loop(), name="maintenance"),
        asyncio.create_task(heartbeat_loop(), name="heartbeat"),
    ]
    try:
        await _stop_event().wait()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await app.stop()
        log.info("bot stopped")
    return 0


def main() -> int:
    if not settings.bot_token:
        log.error("BOT_TOKEN تنظیم نشده است (.env را ببین).")
        return 1
    if not settings.is_owner_configured:
        log.warning("OWNER_ID خالی است؛ پنل ادمین برای هیچ‌کس باز نمی‌شود.")

    try:
        return asyncio.run(serve())
    except KeyboardInterrupt:
        log.info("stopped by user")
        return 0


if __name__ == "__main__":
    sys.exit(main())
