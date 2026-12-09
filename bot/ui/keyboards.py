"""کیبوردهای درون‌خطی با استایل رنگی و آیکون ایموجی پرمیوم."""

from __future__ import annotations

from pyrogram.enums import ButtonStyle
from pyrogram.types import InlineKeyboardButton as Btn
from pyrogram.types import InlineKeyboardMarkup as Markup

from ..models import Deployment, Plan, Product, Subscription
from . import texts
from .emoji import emoji_id

D = ButtonStyle.DEFAULT
P = ButtonStyle.PRIMARY
S = ButtonStyle.SUCCESS
X = ButtonStyle.DANGER


def btn(
    text: str,
    cb: str | None = None,
    url: str | None = None,
    style: ButtonStyle = D,
    icon: str | None = None,
) -> Btn:
    return Btn(
        text=text,
        callback_data=cb,
        url=url,
        style=style,
        icon_custom_emoji_id=emoji_id(icon) if icon else None,
    )


def main_menu(is_admin: bool, has_sub: bool) -> Markup:
    rows = [
        [btn("خرید محصول", "shop:list", style=S, icon="shop")],
        [
            btn("ربات‌های من", "my:list", icon="robot"),
            btn("اشتراک من", "sub:view", icon="star"),
        ],
        [
            btn(
                "تمدید اشتراک" if has_sub else "دریافت اشتراک",
                "sub:plans",
                style=P,
                icon="diamond",
            )
        ],
    ]
    rows.append([btn("راهنما", "help", icon="chat"), btn("پشتیبانی", "support", icon="support")])
    if is_admin:
        rows.append([btn("پنل ادمین", "admin:panel", style=X, icon="gear")])
    return Markup(rows)


def back_main() -> Markup:
    return Markup([[btn("بازگشت به منو", "menu:main", icon="wave")]])


def shop_products(products: list[Product]) -> Markup:
    rows = [[btn(p.title, f"shop:view:{p.slug}", style=P, icon="package")] for p in products]
    rows.append([btn("بازگشت", "menu:main", icon="wave")])
    return Markup(rows)


def product_actions(product: Product, can_buy: bool) -> Markup:
    if can_buy:
        main_row = [btn("خرید و ساخت", f"shop:buy:{product.slug}", style=S, icon="rocket")]
    else:
        main_row = [btn("دریافت اشتراک", "sub:plans", style=P, icon="diamond")]
    return Markup(
        [
            main_row,
            [btn("بازگشت به فروشگاه", "shop:list", icon="shop")],
        ]
    )


def ask_token_kb() -> Markup:
    return Markup([[btn("لغو خرید", "order:cancel", style=X, icon="cross")]])


def confirm_kb(order_id: int) -> Markup:
    return Markup(
        [
            [btn("تایید و ساخت", f"order:confirm:{order_id}", style=S, icon="check")],
            [btn("ویرایش اطلاعات", f"order:edit:{order_id}", style=P, icon="key")],
            [btn("لغو", f"order:abort:{order_id}", style=X, icon="cross")],
        ]
    )


def deploy_result(bot_username: str | None, deployment_id: int) -> Markup:
    rows = []
    if bot_username:
        rows.append(
            [btn("باز کردن ربات", url=f"https://t.me/{bot_username}", style=S, icon="robot")]
        )
    rows.append([btn("مدیریت ربات", f"bot:view:{deployment_id}", style=P, icon="chart")])
    rows.append([btn("منوی اصلی", "menu:main", icon="wave")])
    return Markup(rows)


def my_bots_kb(deployments: list[Deployment]) -> Markup:
    rows = [
        [
            btn(
                f"#{d.id} · {texts.status_fa(d.status)}",
                f"bot:view:{d.id}",
                style=P if d.status == "running" else D,
                icon="robot",
            )
        ]
        for d in deployments
    ]
    rows.append([btn("منوی اصلی", "menu:main", icon="wave")])
    return Markup(rows)


def bot_actions(dep: Deployment) -> Markup:
    rows = [[btn("دمای وضعیت / لاگ", f"bot:logs:{dep.id}", icon="chart")]]
    if dep.status == "running":
        row = [
            btn("توقف", f"bot:stop:{dep.id}", style=X, icon="red"),
            btn("ری‌استارت", f"bot:restart:{dep.id}", style=P, icon="clock"),
        ]
    elif dep.status in {"stopped", "failed"}:
        row = [btn("روشن کردن", f"bot:start:{dep.id}", style=S, icon="green")]
    else:
        row = []
    if row:
        rows.append(row)
    rows.append([btn("بازگشت به لیست", "my:list", icon="robot")])
    return Markup(rows)


def subscription_kb(sub: Subscription | None) -> Markup:
    rows = []
    if sub:
        rows.append([btn("تمدید اشتراک", "sub:plans", style=S, icon="diamond")])
    else:
        rows.append([btn("دیدن پلن‌ها", "sub:plans", style=S, icon="gift")])
    rows.append([btn("منوی اصلی", "menu:main", icon="wave")])
    return Markup(rows)


def plans_kb(plans: list[Plan]) -> Markup:
    rows = [
        [
            btn(
                f"{p.title} · {texts.money(p.price_stars)}",
                f"sub:pay:{p.id}",
                style=S,
                icon="card",
            )
        ]
        for p in plans
    ]
    rows.append([btn("بازگشت", "sub:view", icon="star")])
    return Markup(rows)


def admin_kb() -> Markup:
    return Markup(
        [
            [btn("آمار زنده", "admin:stats", style=P, icon="chart")],
            [
                btn("اشتراک دادن", "admin:grant", style=S, icon="gift"),
                btn("لغو اشتراک", "admin:cancel", style=X, icon="cross"),
            ],
            [btn("استقرارها", "admin:deploys", icon="robot")],
            [btn("جستجوی کاربر", "admin:find", icon="user")],
            [btn("منوی اصلی", "menu:main", icon="wave")],
        ]
    )


def admin_back() -> Markup:
    return Markup([[btn("پنل ادمین", "admin:panel", icon="gear")]])


def admin_plans_kb(user_id: int, plans: list[Plan]) -> Markup:
    rows = [
        [
            btn(
                f"{p.title} · {texts.fa(p.days)} روز",
                f"admin:grant:{user_id}:{p.id}",
                style=S,
                icon="diamond",
            )
        ]
        for p in plans
    ]
    rows.append([btn("انصراف", "admin:panel", style=X, icon="cross")])
    return Markup(rows)


def admin_user_kb(user_id: int, has_sub: bool) -> Markup:
    rows = []
    if has_sub:
        rows.append([btn("لغو اشتراک این کاربر", f"admin:cancel:{user_id}", style=X, icon="cross")])
    rows.append([btn("دادن اشتراک", f"admin:grantpick:{user_id}", style=S, icon="gift")])
    rows.append([btn("پنل ادمین", "admin:panel", icon="gear")])
    return Markup(rows)


def admin_cancel_confirm(user_id: int) -> Markup:
    return Markup(
        [
            [btn("بله، لغو کن", f"admin:cancelok:{user_id}", style=X, icon="cross")],
            [btn("نه", f"admin:user:{user_id}", style=P, icon="user")],
        ]
    )


def admin_deploys_kb(deployments: list[Deployment]) -> Markup:
    rows = [
        [btn(f"#{d.id} · {d.domain} · {texts.status_fa(d.status)}", f"bot:view:{d.id}")]
        for d in deployments[:20]
    ]
    rows.append([btn("پنل ادمین", "admin:panel", icon="gear")])
    return Markup(rows)
