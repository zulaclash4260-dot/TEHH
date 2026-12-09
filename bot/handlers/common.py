"""هندلرهای عمومی: شروع، منو، راهنما و پشتیبانی."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.types import CallbackQuery, Message

from ..config import settings
from ..db import session_scope, upsert_user
from ..services.subscriptions import subscription_summary
from ..ui import keyboards as kb
from ..ui import texts


async def render(user_id: int, name: str | None = None) -> tuple[str, object]:
    with session_scope() as db:
        user = upsert_user(db, user_id, None, name)
        sub, bots = subscription_summary(db, user_id)
        text = texts.welcome(user.first_name, settings.is_owner(user_id), sub)
    return text, kb.main_menu(settings.is_owner(user_id), bool(sub))


def register(app: Client) -> None:
    @app.on_message(filters.command("start") & filters.private)
    async def start(_: Client, message: Message) -> None:
        user = message.from_user
        with session_scope() as db:
            upsert_user(db, user.id, user.username, user.first_name)
        text, markup = await render(user.id, user.first_name)
        await message.reply_text(
            text, reply_markup=markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True
        )

    @app.on_message(filters.command("id") & filters.private)
    async def show_id(_: Client, message: Message) -> None:
        await message.reply_text(f"آیدی عددی شما: <code>{message.from_user.id}</code>", parse_mode=ParseMode.HTML)

    @app.on_callback_query(filters.regex(r"^menu:main$"))
    async def menu(_: Client, query: CallbackQuery) -> None:
        text, markup = await render(query.from_user.id, query.from_user.first_name)
        await query.message.edit_text(
            text, reply_markup=markup, parse_mode=ParseMode.HTML, disable_web_page_preview=True
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^help$"))
    async def help_cb(_: Client, query: CallbackQuery) -> None:
        await query.message.edit_text(
            texts.help_text(), reply_markup=kb.back_main(), parse_mode=ParseMode.HTML
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^support$"))
    async def support(_: Client, query: CallbackQuery) -> None:
        await query.message.edit_text(
            texts.support_text(), reply_markup=kb.back_main(), parse_mode=ParseMode.HTML
        )
        await query.answer()
