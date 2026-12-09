"""فروشگاه و جریان خرید محصول (فاکسیما)."""

from __future__ import annotations

import asyncio

from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.types import CallbackQuery, Message
from sqlalchemy import select

from ..config import settings
from ..crypto import decrypt, encrypt, mask_token
from ..db import session_scope, upsert_user
from ..models import Order, OrderStatus, Product
from ..services import deployments as deploy_service
from ..services import subscriptions as sub_service
from ..services.telegram import validate_token
from ..ui import keyboards as kb
from ..ui import texts

def _product(db, slug: str) -> Product | None:
    return db.scalar(select(Product).where(Product.slug == slug, Product.is_active.is_(True)))


def _pending_order(db, user_id: int) -> Order | None:
    return db.scalar(
        select(Order)
        .where(
            Order.user_id == user_id,
            Order.status.in_(
                [
                    OrderStatus.AWAITING_TOKEN.value,
                    OrderStatus.AWAITING_ADMIN_ID.value,
                    OrderStatus.AWAITING_CONFIRM.value,
                ]
            ),
        )
        .order_by(Order.id.desc())
    )


async def _run_deploy(app: Client, deployment_id: int, order_id: int, chat_id: int) -> None:
    with session_scope() as db:
        from ..models import Deployment

        dep = db.get(Deployment, deployment_id)
        order = db.get(Order, order_id)
        if dep is None or order is None:
            return
        ok, _message = await deploy_service.deploy_async(dep, order)
        if ok:
            bot_username = order.bot_username
            body = texts.deploy_done(dep, bot_username)
            markup = kb.deploy_result(bot_username, dep.id)
        else:
            body = texts.deploy_failed(dep)
            markup = kb.back_main()

    try:
        await app.send_message(
            chat_id,
            body,
            reply_markup=markup,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except Exception:  # noqa: BLE001 - کاربر ممکن است ربات را بلاک کرده باشد
        pass


def register(app: Client) -> None:
    @app.on_callback_query(filters.regex(r"^shop:list$"))
    async def shop_list(_: Client, query: CallbackQuery) -> None:
        with session_scope() as db:
            products = db.scalars(
                select(Product).where(Product.is_active.is_(True)).order_by(Product.id)
            ).all()
        await query.message.edit_text(
            texts.shop_list(products),
            reply_markup=kb.shop_products(products),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^shop:view:(?P<slug>[a-z0-9_-]+)$"))
    async def shop_view(_: Client, query: CallbackQuery) -> None:
        slug = query.matches[0].group("slug")
        with session_scope() as db:
            product = _product(db, slug)
            if product is None:
                await query.answer("محصول پیدا نشد", show_alert=True)
                return
            ok, reason, used = sub_service.can_create_bot(db, query.from_user.id)
            sub, _bots = sub_service.subscription_summary(db, query.from_user.id)
            body = texts.product_card(product, sub, used)
        await query.message.edit_text(
            body,
            reply_markup=kb.product_actions(product, ok),
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        if not ok and reason == "quota_exceeded":
            await query.answer("ظرفیت ربات‌های پلن تو پر شده است.", show_alert=True)
        else:
            await query.answer()

    @app.on_callback_query(filters.regex(r"^shop:buy:(?P<slug>[a-z0-9_-]+)$"))
    async def shop_buy(_: Client, query: CallbackQuery) -> None:
        slug = query.matches[0].group("slug")
        user = query.from_user
        with session_scope() as db:
            upsert_user(db, user.id, user.username, user.first_name)
            product = _product(db, slug)
            if product is None:
                await query.answer("محصول پیدا نشد", show_alert=True)
                return
            ok, reason, _used = sub_service.can_create_bot(db, user.id)
            if not ok:
                message = (
                    "اول یک اشتراک فعال بگیر."
                    if reason == "no_subscription"
                    else "ظرفیت ربات‌های پلن تو پر شده؛ پلن را ارتقا بده."
                )
                await query.answer(message, show_alert=True)
                return
            order = _pending_order(db, user.id)
            if order is None:
                order = Order(
                    user_id=user.id,
                    product_id=product.id,
                    status=OrderStatus.AWAITING_TOKEN.value,
                )
                db.add(order)
                db.flush()
            else:
                order.product_id = product.id
                order.status = OrderStatus.AWAITING_TOKEN.value
                order.token_enc = None
                order.bot_username = None
                order.owner_telegram_id = None
                order.error = None
        await query.message.edit_text(
            texts.ask_token(product),
            reply_markup=kb.ask_token_kb(),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^order:(?P<action>cancel|abort):(?P<oid>\d+)$|^order:cancel$"))
    async def order_cancel(_: Client, query: CallbackQuery) -> None:
        with session_scope() as db:
            order = _pending_order(db, query.from_user.id)
            if order is not None:
                order.status = OrderStatus.CANCELLED.value
                order.token_enc = None
        await query.message.edit_text(
            "خرید لغو شد. هر وقت خواستی از «خرید محصول» دوباره شروع کن.",
            reply_markup=kb.back_main(),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^order:edit:(?P<oid>\d+)$"))
    async def order_edit(_: Client, query: CallbackQuery) -> None:
        with session_scope() as db:
            order = db.get(Order, int(query.matches[0].group("oid")))
            if order is None or order.user_id != query.from_user.id:
                await query.answer("سفارش پیدا نشد", show_alert=True)
                return
            order.status = OrderStatus.AWAITING_TOKEN.value
            order.token_enc = None
            order.bot_username = None
            order.owner_telegram_id = None
            product = order.product
        await query.message.edit_text(
            texts.ask_token(product), reply_markup=kb.ask_token_kb(), parse_mode=ParseMode.HTML
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^order:confirm:(?P<oid>\d+)$"))
    async def order_confirm(_: Client, query: CallbackQuery) -> None:
        user_id = query.from_user.id
        with session_scope() as db:
            order = db.get(Order, int(query.matches[0].group("oid")))
            if order is None or order.user_id != user_id:
                await query.answer("سفارش پیدا نشد", show_alert=True)
                return
            if order.status != OrderStatus.AWAITING_CONFIRM.value:
                await query.answer("این سفارش دیگر قابل تایید نیست.", show_alert=True)
                return
            ok, reason, _used = sub_service.can_create_bot(db, user_id)
            if not ok:
                await query.answer("اشتراک فعال یا ظرفیت کافی نداری.", show_alert=True)
                return
            dep = deploy_service.create_deployment(db, order)
            product = order.product
            dep_id, order_id = dep.id, order.id
            deploy_service.deploy_sync  # اطمینان از import
            body = texts.deploying(product)

        await query.message.edit_text(body, parse_mode=ParseMode.HTML)
        await query.answer("در صف ساخت قرار گرفت")
        asyncio.create_task(_run_deploy(app, dep_id, order_id, user_id))

    @app.on_message(filters.private & filters.text & ~filters.command(["start", "id"]))
    async def order_text(_: Client, message: Message) -> None:
        from .admin import handle_admin_text

        if await handle_admin_text(app, message):
            return

        user = message.from_user
        text = (message.text or "").strip()
        with session_scope() as db:
            order = _pending_order(db, user.id)

        if order is None:
            return

        if order.status == OrderStatus.AWAITING_TOKEN.value:
            if text.startswith("/"):
                return
            ok, result = await asyncio.to_thread(validate_token, text)
            try:
                await message.delete()
            except Exception:  # noqa: BLE001
                pass
            if not ok:
                await app.send_message(
                    user.id,
                    texts.token_invalid(str(result)),
                    reply_markup=kb.ask_token_kb(),
                    parse_mode=ParseMode.HTML,
                )
                return
            assert isinstance(result, dict)
            with session_scope() as db:
                order = db.get(Order, order.id)
                order.token_enc = encrypt(text)
                order.bot_username = result.get("username")
                order.status = OrderStatus.AWAITING_ADMIN_ID.value
            await app.send_message(
                user.id,
                texts.token_ok(str(result.get("username")), str(result.get("first_name"))),
                parse_mode=ParseMode.HTML,
            )
            return

        if order.status == OrderStatus.AWAITING_ADMIN_ID.value:
            if not text.isdigit() or not (5 <= len(text) <= 15):
                await app.send_message(
                    user.id, texts.admin_id_invalid(), parse_mode=ParseMode.HTML
                )
                return
            with session_scope() as db:
                order = db.get(Order, order.id)
                order.owner_telegram_id = text
                order.status = OrderStatus.AWAITING_CONFIRM.value
                masked = mask_token(decrypt(order.token_enc or ""))
                address = (
                    f"{order.bot_username}.{settings.platform_domain}"
                    if settings.tls_enabled
                    else f"{settings.public_ip} (پورت اختصاصی بعد از ساخت)"
                )
                body = texts.confirm(
                    order,
                    order.product,
                    address,
                    order.bot_username or "",
                    order.bot_username or "",
                    masked,
                )
                order_id = order.id
            await app.send_message(
                user.id, body, reply_markup=kb.confirm_kb(order_id), parse_mode=ParseMode.HTML
            )
            return
