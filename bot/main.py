"""نقطهٔ ورود پلتفرم: راه‌اندازی Kurigram و ثبت هندلرها."""

from __future__ import annotations

import asyncio
import logging
import sys

from pyrogram import Client

from .config import settings
from .db import expire_stale_subscriptions, init_db, session_scope
from .handlers import admin, common, mybots, shop, subscription

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
log = logging.getLogger("platform")


def build_client() -> Client:
    return Client(
        name="platform_bot",
        api_id=settings.api_id,
        api_hash=settings.api_hash,
        bot_token=settings.bot_token,
        workers=8,
        sleep_threshold=30,
    )


def register_handlers(app: Client) -> None:
    for module in (common, shop, mybots, subscription, admin):
        module.register(app)
        log.info("handlers registered: %s", module.__name__.rsplit(".", 1)[-1])


async def maintenance_loop() -> None:
    while True:
        try:
            with session_scope() as db:
                expired = expire_stale_subscriptions(db)
            if expired:
                log.info("subscriptions expired: %s", expired)
        except Exception:  # noqa: BLE001 - حلقه نباید بمیرد
            log.exception("maintenance failed")
        await asyncio.sleep(3600)


def main() -> int:
    if not settings.bot_token:
        log.error("BOT_TOKEN تنظیم نشده است (.env را ببین).")
        return 1
    if not settings.is_owner_configured:
        log.warning("OWNER_ID خالی است؛ پنل ادمین برای هیچ‌کس باز نمی‌شود.")

    init_db()
    app = build_client()
    register_handlers(app)

    app.start()
    try:
        me = app.me
        log.info("bot @%s is up (id=%s)", me.username, me.id)
        app.loop.create_task(maintenance_loop())
        app.idle()
    except KeyboardInterrupt:
        log.info("stopped by user")
    finally:
        app.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
