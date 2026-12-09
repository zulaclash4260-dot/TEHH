"""ایموجی‌های پرمیوم تلگرام.

هر کلید یک ایموجی معمولی (برای کلاینت‌های بدون پشتیبانی) و یک
custom_emoji_id معتبر دارد. با PREMIUM_EMOJI=0 همه‌چیز به ایموجی ساده
برمی‌گردد.
"""

from __future__ import annotations

from ..config import settings

# key: (fallback, custom_emoji_id)
EMOJI: dict[str, tuple[str, str]] = {
    "wave": ("👋", "5994750571041525522"),
    "shop": ("🛒", "5258024802010026053"),
    "star": ("⭐", "5258039825805624495"),
    "diamond": ("💎", "5963312935148195483"),
    "robot": ("🤖", "5931415565955503486"),
    "gear": ("⚙️", "5341715473882955310"),
    "check": ("✅", "5776375003280838798"),
    "cross": ("❌", "5778527486270770928"),
    "package": ("📦", "5924720918826848520"),
    "rocket": ("🚀", "5445284980978621387"),
    "support": ("📞", "5897567714674741148"),
    "chat": ("💬", "5886666250158870040"),
    "gift": ("🎁", "6032937473162614352"),
    "clock": ("⏳", "5451732530048802485"),
    "user": ("👤", "5771887475421090729"),
    "bell": ("🔔", "5909201569898827582"),
    "chart": ("📊", "5877485980901971030"),
    "key": ("🔑", "6005570495603282482"),
    "card": ("💳", "5967548335542767952"),
    "sparkle": ("✨", "5325547803936572038"),
    "fire": ("🔥", "6008118472066732010"),
    "globe": ("🌐", "5879585266426973039"),
    "calendar": ("📅", "5967412305338568701"),
    "green": ("🟢", "5416081784641168838"),
    "red": ("🔴", "5967333011652350314"),
}


def em(key: str) -> str:
    """ایموجی آمادهٔ درج در متن HTML."""
    fallback, emoji_id = EMOJI.get(key, ("", ""))
    if not fallback:
        return ""
    if settings.premium_emoji and emoji_id:
        return f'<emoji id="{emoji_id}">{fallback}</emoji>'
    return fallback


def emoji_id(key: str) -> str | None:
    """شناسهٔ ایموجی برای آیکون دکمه (icon_custom_emoji_id)."""
    if not settings.premium_emoji:
        return None
    return EMOJI.get(key, ("", ""))[1] or None
