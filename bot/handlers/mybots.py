"""مدیریت ربات‌های ساخته‌شدهٔ کاربر (و ادمین)."""

from __future__ import annotations

import asyncio

from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.types import CallbackQuery
from sqlalchemy import select

from ..config import settings
from ..db import session_scope
from ..models import Deployment, Order
from ..services import deployments as deploy_service
from ..ui import keyboards as kb
from ..ui import texts


def _fetch(db, dep_id: int, user_id: int) -> tuple[Deployment, Order] | None:
    dep = db.get(Deployment, dep_id)
    if dep is None:
        return None
    if dep.user_id != user_id and not settings.is_owner(user_id):
        return None
    order = db.get(Order, dep.order_id)
    if order is None:
        return None
    return dep, order


def register(app: Client) -> None:
    @app.on_callback_query(filters.regex(r"^my:list$"))
    async def my_list(_: Client, query: CallbackQuery) -> None:
        with session_scope() as db:
            rows = db.scalars(
                select(Deployment)
                .where(Deployment.user_id == query.from_user.id)
                .order_by(Deployment.id.desc())
            ).all()
        await query.message.edit_text(
            texts.my_bots(rows),
            reply_markup=kb.my_bots_kb(rows),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^bot:view:(?P<did>\d+)$"))
    async def bot_view(_: Client, query: CallbackQuery) -> None:
        dep_id = int(query.matches[0].group("did"))
        with session_scope() as db:
            pair = _fetch(db, dep_id, query.from_user.id)
            if pair is None:
                await query.answer("در دسترس نیست", show_alert=True)
                return
            dep, _order = pair
            body = texts.bot_card(dep)
            markup = kb.bot_actions(dep)
        await query.message.edit_text(body, reply_markup=markup, parse_mode=ParseMode.HTML)
        await query.answer()

    @app.on_callback_query(filters.regex(r"^bot:logs:(?P<did>\d+)$"))
    async def bot_logs(_: Client, query: CallbackQuery) -> None:
        dep_id = int(query.matches[0].group("did"))
        await query.answer("در حال خواندن لاگ…")
        with session_scope() as db:
            pair = _fetch(db, dep_id, query.from_user.id)
            if pair is None:
                await query.answer("در دسترس نیست", show_alert=True)
                return
            dep, order = pair
            logs = await asyncio.to_thread(deploy_service.deployment_logs, dep, order, 30)
        body = (
            f"<b>وضعیت:</b> {texts.status_fa(dep.status)}\n"
            f"<b>سلامت:</b> {dep.health or '—'}\n\n"
            f"<pre>{logs[-2800:]}</pre>"
        )
        await query.message.edit_text(body, parse_mode=ParseMode.HTML, reply_markup=kb.bot_actions(dep))

    async def _power(query: CallbackQuery, action: str) -> None:
        dep_id = int(query.matches[0].group("did"))
        with session_scope() as db:
            pair = _fetch(db, dep_id, query.from_user.id)
            if pair is None:
                await query.answer("در دسترس نیست", show_alert=True)
                return
            dep, order = pair
            func = {
                "stop": deploy_service.stop_deployment,
                "start": deploy_service.start_deployment,
                "restart": deploy_service.restart_deployment,
            }[action]
            ok, message = await asyncio.to_thread(func, dep, order)
            body = texts.bot_card(dep)
            markup = kb.bot_actions(dep)
        await query.message.edit_text(body, reply_markup=markup, parse_mode=ParseMode.HTML)
        await query.answer(message if ok else f"ناموفق: {message}", show_alert=not ok)

    @app.on_callback_query(filters.regex(r"^bot:stop:(?P<did>\d+)$"))
    async def stop(_: Client, query: CallbackQuery) -> None:
        await _power(query, "stop")

    @app.on_callback_query(filters.regex(r"^bot:start:(?P<did>\d+)$"))
    async def start(_: Client, query: CallbackQuery) -> None:
        await _power(query, "start")

    @app.on_callback_query(filters.regex(r"^bot:restart:(?P<did>\d+)$"))
    async def restart(_: Client, query: CallbackQuery) -> None:
        await _power(query, "restart")
