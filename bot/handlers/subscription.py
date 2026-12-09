"""اشتراک: مشاهده، خرید با Telegram Stars و فعال‌سازی خودکار."""

from __future__ import annotations

from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.types import CallbackQuery, LabeledPrice, Message, PreCheckoutQuery
from sqlalchemy import select

from ..db import grant_subscription, session_scope
from ..models import Payment, Plan
from ..services.subscriptions import get_plan, list_plans, subscription_summary
from ..ui import keyboards as kb
from ..ui import texts

PAYLOAD_PREFIX = "plan"


def _payload(plan_id: int, user_id: int) -> str:
    return f"{PAYLOAD_PREFIX}:{plan_id}:{user_id}"


def register(app: Client) -> None:
    @app.on_callback_query(filters.regex(r"^sub:view$"))
    async def view(_: Client, query: CallbackQuery) -> None:
        with session_scope() as db:
            sub, bots = subscription_summary(db, query.from_user.id)
        await query.message.edit_text(
            texts.subscription_card(sub, bots),
            reply_markup=kb.subscription_kb(sub),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^sub:plans$"))
    async def plans(_: Client, query: CallbackQuery) -> None:
        with session_scope() as db:
            rows = list_plans(db, include_trial=False)
        if not rows:
            await query.answer("فعلاً پلنی برای فروش نیست.", show_alert=True)
            return
        await query.message.edit_text(
            texts.plans_list(rows),
            reply_markup=kb.plans_kb(rows),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^sub:pay:(?P<pid>\d+)$"))
    async def pay(_: Client, query: CallbackQuery) -> None:
        plan_id = int(query.matches[0].group("pid"))
        with session_scope() as db:
            plan = get_plan(db, plan_id)
            if plan is None or not plan.is_active or plan.price_stars <= 0:
                await query.answer("این پلن قابل خرید نیست.", show_alert=True)
                return
            db.add(
                Payment(
                    user_id=query.from_user.id,
                    plan_id=plan.id,
                    stars=plan.price_stars,
                    status="pending",
                )
            )
            title, description, stars = plan.title, f"{plan.days} روز · تا {plan.max_bots} ربات", plan.price_stars

        await app.send_invoice(
            chat_id=query.from_user.id,
            title=title,
            description=description,
            payload=_payload(plan_id, query.from_user.id),
            currency="XTR",
            prices=[LabeledPrice(label=title, amount=stars)],
        )
        await query.answer("فاکتور ارسال شد")

    @app.on_pre_checkout_query()
    async def pre_checkout(_: Client, query: PreCheckoutQuery) -> None:
        await query.answer(ok=True)

    @app.on_message(filters.successful_payment)
    async def paid(_: Client, message: Message) -> None:
        payment = message.successful_payment
        payload = payment.invoice_payload or ""
        parts = payload.split(":")
        if len(parts) != 3 or parts[0] != PAYLOAD_PREFIX:
            await message.reply_text("پرداخت ثبت شد ولی پلن شناسایی نشد؛ با پشتیبانی تماس بگیر.")
            return
        plan_id, user_id = int(parts[1]), int(parts[2])
        if user_id != message.from_user.id:
            await message.reply_text("این پرداخت به حساب شما تعلق ندارد.")
            return

        with session_scope() as db:
            plan = db.get(Plan, plan_id)
            if plan is None:
                await message.reply_text("پلن پیدا نشد؛ با پشتیبانی تماس بگیر.")
                return
            sub = grant_subscription(
                db,
                user_id,
                plan,
                note=f"خرید با Stars ({plan.price_stars})",
            )
            payment_row = db.scalar(
                select(Payment)
                .where(Payment.user_id == user_id, Payment.plan_id == plan_id)
                .order_by(Payment.id.desc())
            )
            if payment_row is not None:
                payment_row.status = "paid"
                payment_row.telegram_charge_id = payment.telegram_payment_charge_id
            expires = sub.expires_at

        await message.reply_text(
            texts.payment_success(plan, sub),
            reply_markup=kb.subscription_kb(sub),
            parse_mode=ParseMode.HTML,
        )
        _ = expires
