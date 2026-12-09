"""متن‌های ربات — همه فارسی و محصول‌محور."""

from __future__ import annotations

from datetime import datetime, timezone

from ..config import settings
from ..models import Deployment, Order, Plan, Product, Subscription, User
from .emoji import em

BRAND = "ربات‌ساز"
TAGLINE = "ربات تلگرام خودت را در چند دقیقه بالا بیاور"

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def fa(value: object) -> str:
    return str(value).translate(_FA_DIGITS)


def money(stars: int) -> str:
    if stars <= 0:
        return "رایگان"
    return f"{fa(stars)} استارز"


def dt(value: datetime | None) -> str:
    if value is None:
        return "—"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return fa(value.strftime("%Y-%m-%d"))


def days_left(expires_at: datetime) -> int:
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return max(0, (expires_at - datetime.now(timezone.utc)).days)


def welcome(name: str | None, is_admin: bool, sub: Subscription | None) -> str:
    who = name or "دوست عزیز"
    if sub:
        status = (
            f"{em('green')} اشتراک فعال تا <b>{dt(sub.expires_at)}</b> "
            f"({fa(days_left(sub.expires_at))} روز مانده)"
        )
    else:
        status = f"{em('red')} اشتراک فعالی نداری"
    lines = [
        f"{em('wave')} سلام <b>{who}</b>،",
        f"به <b>{BRAND}</b> خوش آمدی — {TAGLINE}.",
        "",
        f"{em('diamond')} وضعیت: {status}",
        "",
        f"{em('key')} فقط توکن ربات و آیدی عددی خودت را می‌دهی؛ بقیه‌اش با ما.",
    ]
    if is_admin:
        lines += ["", f"{em('gear')} تو مدیر اصلی هستی؛ پنل ادمین پایین همین منو است."]
    return "\n".join(lines)


def shop_list(products: list[Product]) -> str:
    rows = [f"{em('shop')} <b>فروشگاه محصولات</b>", ""]
    for p in products:
        rows.append(f"{em('package')} <b>{p.title}</b>\n<blockquote>{p.tagline}</blockquote>")
    rows += ["", "یکی را انتخاب کن تا جزئیات و شرایطش را ببینی."]
    return "\n".join(rows)


def product_card(product: Product, sub: Subscription | None, bot_count: int) -> str:
    if sub:
        plan_line = (
            f"{em('green')} اشتراک: <b>{sub.plan.title}</b> — "
            f"ظرفیت {fa(bot_count)} از {fa(sub.plan.max_bots)} ربات"
        )
    else:
        plan_line = f"{em('red')} برای ساخت، اول یک اشتراک فعال لازم داری."
    return "\n".join(
        [
            f"{em('package')} <b>{product.title}</b>",
            f"<i>{product.tagline}</i>",
            "",
            product.description,
            "",
            f"{em('key')} <b>چی لازم داری:</b> توکن ربات (از BotFather) و آیدی عددی خودت.",
            f"{em('globe')} دامنه و وب‌هوک خودکار تنظیم می‌شود.",
            "",
            plan_line,
        ]
    )


def ask_token(product: Product) -> str:
    return "\n".join(
        [
            f"{em('key')} <b>مرحله ۱ از ۳ — توکن ربات</b>",
            "",
            "توکنی که BotFather داده را همین‌جا بفرست.",
            "شکلش این است: <code>123456789:AA...</code>",
            "",
            f"{em('clock')} پیام تو پس از پردازش از چت پاک می‌شود.",
        ]
    )


def token_invalid(reason: str) -> str:
    return "\n".join(
        [
            f"{em('cross')} <b>توکن پذیرفته نشد</b>",
            "",
            reason,
            "",
            "دوباره بفرست یا «لغو» را بزن.",
        ]
    )


def token_ok(bot_username: str, bot_name: str) -> str:
    return "\n".join(
        [
            f"{em('check')} ربات پیدا شد: <b>{bot_name}</b>",
            f"یوزرنیم: @{bot_username}",
            "",
            f"{em('user')} <b>مرحله ۲ از ۳ — آیدی عددی</b>",
            "آیدی عددی تلگرام خودت را بفرست (مثلاً <code>123456789</code>).",
            "این آیدی مدیر اصلی ربات جدید می‌شود و همه‌چیز را مدیریت می‌کند.",
        ]
    )


def admin_id_invalid() -> str:
    return "\n".join(
        [
            f"{em('cross')} آیدی عددی معتبر نیست.",
            "فقط رقم بفرست؛ مثلاً <code>123456789</code>.",
        ]
    )


def confirm(
    order: Order,
    product: Product,
    domain: str,
    bot_name: str,
    bot_username: str,
    token_masked: str,
) -> str:
    return "\n".join(
        [
            f"{em('check')} <b>مرحله ۳ از ۳ — تایید نهایی</b>",
            "",
            "<b>این اطلاعات دقیقاً در ربات نصب می‌شود:</b>",
            "",
            f"<blockquote>"
            f"{em('package')} محصول: <b>{product.title}</b>\n"
            f"{em('robot')} ربات: {bot_name} (@{bot_username})\n"
            f"{em('key')} توکن: <code>{token_masked}</code>\n"
            f"{em('user')} آیدی مدیر: <code>{order.owner_telegram_id}</code>\n"
            f"{em('globe')} آدرس: <code>{domain}</code>"
            f"</blockquote>",
            "",
            "اگر درست است «تایید و ساخت» را بزن؛ اگر نه، «ویرایش».",
        ]
    )


def deploying(product: Product) -> str:
    return "\n".join(
        [
            f"{em('rocket')} <b>ساخت شروع شد</b>",
            "",
            f"کانتینر اختصاصی {product.title} برای تو بالا می‌آید.",
            f"{em('clock')} معمولاً ۱ تا ۳ دقیقه طول می‌کشد.",
            "",
            "نتیجه را همین‌جا خبرت می‌کنم.",
        ]
    )


def deploy_done(dep: Deployment, bot_username: str | None) -> str:
    lines = [
        f"{em('check')} <b>ربات تو آماده است</b>",
        "",
        f"{em('globe')} آدرس: <code>{settings.public_url(dep.domain)}</code>",
        f"{em('chart')} وضعیت: <b>{status_fa(dep.status)}</b>",
    ]
    if bot_username:
        lines.append(f"{em('robot')} ربات: @{bot_username}")
    lines += [
        "",
        f"{em('sparkle')} داده‌ها و تنظیمات این ربات فقط در کانتینر خودت است.",
    ]
    return "\n".join(lines)


def deploy_failed(dep: Deployment) -> str:
    err = (dep.last_error or "").strip()[:400]
    return "\n".join(
        [
            f"{em('cross')} <b>ساخت ربات ناموفق بود</b>",
            "",
            "اشتراکت مصرف نشده و می‌توانی دوباره تلاش کنی.",
            "",
            f"<blockquote>{err or 'خطای نامشخص'}</blockquote>",
        ]
    )


def status_fa(status: str) -> str:
    return {
        "queued": "در صف",
        "building": "در حال ساخت",
        "running": "در حال اجرا",
        "stopped": "متوقف",
        "failed": "ناموفق",
        "active": "فعال",
        "expired": "منقضی",
        "cancelled": "لغو شده",
        "deploying": "در حال استقرار",
    }.get(status, status)


def my_bots(deployments: list[Deployment]) -> str:
    if not deployments:
        return "\n".join(
            [
                f"{em('robot')} <b>ربات‌های من</b>",
                "",
                "هنوز رباتی نساخته‌ای.",
                f"{em('shop')} از «خرید محصول» شروع کن.",
            ]
        )
    rows = [f"{em('robot')} <b>ربات‌های من</b>", ""]
    for dep in deployments:
        rows.append(
            f"{em('package')} <b>#{fa(dep.id)}</b> — {dep.domain}\n"
            f"وضعیت: <b>{status_fa(dep.status)}</b>"
        )
    rows += ["", "برای مدیریت، یکی را انتخاب کن."]
    return "\n".join(rows)


def bot_card(dep: Deployment) -> str:
    return "\n".join(
        [
            f"{em('robot')} <b>ربات #{fa(dep.id)}</b>",
            "",
            f"{em('package')} محصول: {dep.product_slug}",
            f"{em('globe')} آدرس: <code>{settings.public_url(dep.domain)}</code>",
            f"{em('chart')} وضعیت: <b>{status_fa(dep.status)}</b>",
            f"{em('clock')} ساخته‌شده: {dt(dep.created_at)}",
        ]
    )


def subscription_card(sub: Subscription | None, bots: int) -> str:
    if not sub:
        return "\n".join(
            [
                f"{em('star')} <b>اشتراک من</b>",
                "",
                "اشتراک فعالی نداری.",
                f"{em('diamond')} با یک پلن، ربات‌هایت را همیشه روشن نگه دار.",
            ]
        )
    left = days_left(sub.expires_at)
    return "\n".join(
        [
            f"{em('star')} <b>اشتراک من</b>",
            "",
            f"{em('diamond')} پلن: <b>{sub.plan.title}</b>",
            f"{em('calendar')} شروع: {dt(sub.started_at)}",
            f"{em('clock')} پایان: <b>{dt(sub.expires_at)}</b> ({fa(left)} روز مانده)",
            f"{em('robot')} ظرفیت ربات: {fa(bots)} از {fa(sub.plan.max_bots)}",
        ]
    )


def plans_list(plans: list[Plan]) -> str:
    rows = [f"{em('gift')} <b>پلن‌های اشتراک</b>", ""]
    for p in plans:
        rows.append(
            f"{em('diamond')} <b>{p.title}</b> — {money(p.price_stars)}\n"
            f"<blockquote>{fa(p.days)} روز · تا {fa(p.max_bots)} ربات</blockquote>"
        )
    return "\n".join(rows)


def payment_success(plan: Plan, sub: Subscription) -> str:
    return "\n".join(
        [
            f"{em('check')} <b>اشتراک فعال شد</b>",
            "",
            f"{em('diamond')} {plan.title}",
            f"{em('calendar')} اعتبار تا <b>{dt(sub.expires_at)}</b>",
            "",
            f"{em('rocket')} حالا از «خرید محصول» رباتت را بساز.",
        ]
    )


def admin_panel(stats: dict[str, int]) -> str:
    return "\n".join(
        [
            f"{em('gear')} <b>پنل ادمین</b>",
            "",
            f"{em('user')} کاربران: <b>{fa(stats['users'])}</b>",
            f"{em('star')} اشتراک فعال: <b>{fa(stats['active_subs'])}</b>",
            f"{em('robot')} استقرار فعال: <b>{fa(stats['running'])}</b>",
            f"{em('clock')} سفارش امروز: <b>{fa(stats['orders_today'])}</b>",
            "",
            "دستور بده.",
        ]
    )


def admin_user_card(user: User, sub: Subscription | None, bots: int) -> str:
    handle = f"@{user.username}" if user.username else "بدون یوزرنیم"
    sub_line = (
        f"{em('green')} اشتراک فعال تا {dt(sub.expires_at)} ({sub.plan.title})، {fa(bots)} ربات"
        if sub
        else f"{em('red')} اشتراک فعال ندارد"
    )
    return "\n".join(
        [
            f"{em('user')} <b>{user.first_name or 'کاربر'}</b> — {handle}",
            f"آیدی: <code>{user.id}</code>",
            sub_line,
            f"{em('calendar')} عضویت: {dt(user.created_at)}",
        ]
    )


def admin_cancel_done(user_id: int, count: int) -> str:
    return "\n".join(
        [
            f"{em('check')} اشتراک کاربر <code>{user_id}</code> لغو شد.",
            f"{em('red')} تعداد اشتراک لغوشده: {fa(count)}",
            "",
            "ربات‌های کاربر تا پایان چرخه فعلی متوقف می‌شوند.",
        ]
    )


def admin_grant_done(user_id: int, plan: Plan, expires) -> str:
    return "\n".join(
        [
            f"{em('check')} اشتراک اعطا شد",
            "",
            f"{em('user')} کاربر: <code>{user_id}</code>",
            f"{em('diamond')} پلن: {plan.title}",
            f"{em('calendar')} اعتبار تا <b>{dt(expires)}</b>",
        ]
    )


def help_text() -> str:
    return "\n".join(
        [
            f"{em('chat')} <b>راهنما</b>",
            "",
            f"{em('shop')} <b>خرید محصول</b> — انتخاب محصول آماده (فعلاً فاکسیما) و ساخت ربات با توکن خودت.",
            f"{em('robot')} <b>ربات‌های من</b> — وضعیت، لاگ، روشن/خاموش کردن ربات‌های ساخته‌شده.",
            f"{em('star')} <b>اشتراک من</b> — پلن، تاریخ انقضا و تمدید.",
            f"{em('support')} <b>پشتیبانی</b> — پیام مستقیم به ما.",
            "",
            "سوالی بود، همین‌جا بپرس.",
        ]
    )


def support_text() -> str:
    handle = settings.support_username or "پشتیبانی"
    return "\n".join(
        [
            f"{em('support')} <b>پشتیبانی</b>",
            "",
            f"برای گفتگو با تیم پشتیبانی: <b>{handle}</b>",
            "",
            "وقتی پیام می‌دهی، آیدی عددی‌ات را هم بفرست تا سریع‌تر بررسی شود.",
        ]
    )
