"""پنل ادمین: آمار، دادن و لغو اشتراک، کاربران و استقرارها."""

from __future__ import annotations

from datetime import timedelta

from pyrogram import Client, filters
from pyrogram.enums import ParseMode
from pyrogram.types import CallbackQuery, Message
from sqlalchemy import func, select

from ..config import settings
from ..db import (
    active_subscription,
    cancel_subscriptions,
    grant_subscription,
    session_scope,
)
from ..models import AdminAction, Deployment, DeploymentStatus, Order, Subscription, User, utcnow
from ..services.subscriptions import bot_count, get_plan, list_plans
from ..ui import keyboards as kb
from ..ui import texts
from ..ui.emoji import em

# حالت انتظار برای ورودی ادمین: {admin_id: {"action": ..., "user_id": ...}}
ADMIN_STATE: dict[int, dict] = {}


def _log(db, admin_id: int, action: str, target: int | None, details: str) -> None:
    db.add(AdminAction(admin_id=admin_id, action=action, target_user_id=target, details=details[:400]))


def _stats(db) -> dict[str, int]:
    today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    return {
        "users": int(db.scalar(select(func.count(User.id))) or 0),
        "active_subs": int(
            db.scalar(
                select(func.count(Subscription.id)).where(
                    Subscription.status == "active", Subscription.expires_at > utcnow()
                )
            )
            or 0
        ),
        "running": int(
            db.scalar(
                select(func.count(Deployment.id)).where(
                    Deployment.status == DeploymentStatus.RUNNING.value
                )
            )
            or 0
        ),
        "orders_today": int(
            db.scalar(select(func.count(Order.id)).where(Order.created_at >= today)) or 0
        ),
    }


def _user_card(db, user_id: int) -> str | None:
    user = db.get(User, user_id)
    if user is None:
        return None
    return texts.admin_user_card(user, active_subscription(db, user_id), bot_count(db, user_id))


async def handle_admin_text(app: Client, message: Message) -> bool:
    """ورودی متنی ادمین (آیدی کاربر). True یعنی پیام مصرف شد."""
    admin_id = message.from_user.id
    if not settings.is_owner(admin_id):
        return False
    state = ADMIN_STATE.get(admin_id)
    if not state:
        return False

    text = (message.text or "").strip()
    if text == "/cancel":
        ADMIN_STATE.pop(admin_id, None)
        await message.reply_text("لغو شد.", reply_markup=kb.admin_back())
        return True
    if not text.isdigit():
        await message.reply_text("آیدی عددی معتبر بفرست یا /cancel بزن.")
        return True

    user_id = int(text)
    action = state.get("action")

    with session_scope() as db:
        card = _user_card(db, user_id)
        if card is None:
            await message.reply_text(
                f"کاربری با آیدی <code>{user_id}</code> پیدا نشد.", parse_mode=ParseMode.HTML
            )
            return True
        has_sub = active_subscription(db, user_id) is not None

    if action == "grant":
        ADMIN_STATE.pop(admin_id, None)
        with session_scope() as db:
            plans = list_plans(db, include_trial=True)
        await message.reply_text(
            card + "\n\nپلن را انتخاب کن:",
            reply_markup=kb.admin_plans_kb(user_id, plans),
            parse_mode=ParseMode.HTML,
        )
        return True

    ADMIN_STATE.pop(admin_id, None)
    await message.reply_text(
        card,
        reply_markup=kb.admin_user_kb(user_id, has_sub),
        parse_mode=ParseMode.HTML,
    )
    return True


def register(app: Client) -> None:
    owner = filters.user(list(settings.owner_ids)) if settings.owner_ids else filters.user([])

    @app.on_callback_query(filters.regex(r"^admin:panel$") & owner)
    async def panel(_: Client, query: CallbackQuery) -> None:
        with session_scope() as db:
            stats = _stats(db)
        await query.message.edit_text(
            texts.admin_panel(stats), reply_markup=kb.admin_kb(), parse_mode=ParseMode.HTML
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^admin:stats$") & owner)
    async def stats(_: Client, query: CallbackQuery) -> None:
        with session_scope() as db:
            data = _stats(db)
        await query.message.edit_text(
            texts.admin_panel(data), reply_markup=kb.admin_kb(), parse_mode=ParseMode.HTML
        )
        await query.answer("به‌روز شد")

    @app.on_callback_query(filters.regex(r"^admin:grant$") & owner)
    async def grant_ask(_: Client, query: CallbackQuery) -> None:
        ADMIN_STATE[query.from_user.id] = {"action": "grant"}
        await query.message.edit_text(
            "آیدی عددی کاربر را بفرست تا اشتراک بدهی.\nبرای انصراف /cancel.",
            reply_markup=kb.admin_back(),
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^admin:cancel$") & owner)
    async def cancel_ask(_: Client, query: CallbackQuery) -> None:
        ADMIN_STATE[query.from_user.id] = {"action": "cancel"}
        await query.message.edit_text(
            "آیدی عددی کاربر را بفرست تا اشتراکش را لغو کنی.\nبرای انصراف /cancel.",
            reply_markup=kb.admin_back(),
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^admin:find$") & owner)
    async def find_ask(_: Client, query: CallbackQuery) -> None:
        ADMIN_STATE[query.from_user.id] = {"action": "find"}
        await query.message.edit_text(
            "آیدی عددی کاربر را بفرست.", reply_markup=kb.admin_back()
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^admin:user:(?P<uid>\d+)$") & owner)
    async def user_card(_: Client, query: CallbackQuery) -> None:
        user_id = int(query.matches[0].group("uid"))
        with session_scope() as db:
            card = _user_card(db, user_id)
            has_sub = active_subscription(db, user_id) is not None
        if card is None:
            await query.answer("کاربر پیدا نشد", show_alert=True)
            return
        await query.message.edit_text(
            card,
            reply_markup=kb.admin_user_kb(user_id, has_sub),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^admin:grantpick:(?P<uid>\d+)$") & owner)
    async def grant_pick(_: Client, query: CallbackQuery) -> None:
        user_id = int(query.matches[0].group("uid"))
        with session_scope() as db:
            plans = list_plans(db, include_trial=True)
        await query.message.edit_text(
            "پلن را انتخاب کن:",
            reply_markup=kb.admin_plans_kb(user_id, plans),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^admin:grant:(?P<uid>\d+):(?P<pid>\d+)$") & owner)
    async def grant_do(_: Client, query: CallbackQuery) -> None:
        user_id = int(query.matches[0].group("uid"))
        plan_id = int(query.matches[0].group("pid"))
        with session_scope() as db:
            user = db.get(User, user_id)
            plan = get_plan(db, plan_id)
            if user is None or plan is None:
                await query.answer("کاربر یا پلن پیدا نشد", show_alert=True)
                return
            sub = grant_subscription(
                db, user_id, plan, granted_by=query.from_user.id, note="اعطای دستی ادمین"
            )
            _log(db, query.from_user.id, "grant_subscription", user_id, f"{plan.code} → {sub.expires_at:%Y-%m-%d}")
            expires = sub.expires_at

        await query.message.edit_text(
            texts.admin_grant_done(user_id, plan, expires),
            reply_markup=kb.admin_user_kb(user_id, True),
            parse_mode=ParseMode.HTML,
        )
        await query.answer("اشتراک اعطا شد")
        try:
            await app.send_message(
                user_id,
                f"{em('check')} اشتراک «{plan.title}» برایت فعال شد.\n"
                f"اعتبار تا {texts.dt(expires)}.",
                parse_mode=ParseMode.HTML,
            )
        except Exception:  # noqa: BLE001
            pass

    @app.on_callback_query(filters.regex(r"^admin:cancel:(?P<uid>\d+)$") & owner)
    async def cancel_confirm(_: Client, query: CallbackQuery) -> None:
        user_id = int(query.matches[0].group("uid"))
        await query.message.edit_text(
            f"اشتراک <code>{user_id}</code> لغو شود؟ این کار بلافاصله اعمال می‌شود.",
            reply_markup=kb.admin_cancel_confirm(user_id),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()

    @app.on_callback_query(filters.regex(r"^admin:cancelok:(?P<uid>\d+)$") & owner)
    async def cancel_do(_: Client, query: CallbackQuery) -> None:
        user_id = int(query.matches[0].group("uid"))
        with session_scope() as db:
            count = cancel_subscriptions(db, user_id)
            for dep in db.scalars(
                select(Deployment).where(Deployment.user_id == user_id)
            ).all():
                dep.status = DeploymentStatus.STOPPED.value
            _log(db, query.from_user.id, "cancel_subscription", user_id, f"cancelled={count}")
        await query.message.edit_text(
            texts.admin_cancel_done(user_id, count),
            reply_markup=kb.admin_user_kb(user_id, False),
            parse_mode=ParseMode.HTML,
        )
        await query.answer("لغو شد")
        try:
            await app.send_message(
                user_id,
                "اشتراکت توسط پشتیبانی لغو شد. برای ادامه با پشتیبانی صحبت کن.",
            )
        except Exception:  # noqa: BLE001
            pass

    @app.on_callback_query(filters.regex(r"^admin:deploys$") & owner)
    async def deploys(_: Client, query: CallbackQuery) -> None:
        with session_scope() as db:
            rows = db.scalars(
                select(Deployment).order_by(Deployment.id.desc()).limit(20)
            ).all()
        if not rows:
            await query.answer("هنوز استقراری ثبت نشده", show_alert=True)
            return
        await query.message.edit_text(
            "استقرارهای اخیر:",
            reply_markup=kb.admin_deploys_kb(rows),
            parse_mode=ParseMode.HTML,
        )
        await query.answer()
