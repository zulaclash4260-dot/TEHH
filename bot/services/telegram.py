"""ارتباط با Bot API تلگرام: اعتبارسنجی توکن و بررسی وب‌هوک."""

from __future__ import annotations

import re

import httpx

_TOKEN_RE = re.compile(r"^\d{5,20}:[A-Za-z0-9_-]{30,64}$")
_API = "https://api.telegram.org"

ERROR_FA = {
    "Unauthorized": "توکن معتبر نیست یا ربات حذف شده است.",
    "Not Found": "توکن معتبر نیست.",
    "Too Many Requests": "درخواست‌های زیاد؛ چند لحظه بعد دوباره بفرست.",
}


def token_format_ok(token: str) -> bool:
    return bool(_TOKEN_RE.match(token.strip()))


def call_bot_api(token: str, method: str, timeout: float = 12.0, **params) -> dict:
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(f"{_API}/bot{token}/{method}", json=params)
        data = response.json()
        if isinstance(data, dict):
            return data
        return {"ok": False, "description": "پاسخ نامعتبر"}
    except httpx.HTTPError:
        return {"ok": False, "description": "ارتباط با تلگرام برقرار نشد."}
    except ValueError:
        return {"ok": False, "description": "پاسخ تلگرام خوانده نشد."}


def describe_error(data: dict) -> str:
    description = str(data.get("description", "")).strip()
    for key, message in ERROR_FA.items():
        if key.lower() in description.lower():
            return message
    return description or "تلگرام درخواست را رد کرد."


def validate_token(token: str) -> tuple[bool, dict | str]:
    """توکن را با getMe بررسی می‌کند؛ در موفقیت اطلاعات ربات را برمی‌گرداند."""
    token = token.strip()
    if not token_format_ok(token):
        return False, "قالب توکن درست نیست. نمونهٔ درست: <code>123456789:AAH...</code>"
    data = call_bot_api(token, "getMe")
    if not data.get("ok"):
        return False, describe_error(data)
    result = data.get("result") or {}
    if not result.get("is_bot", False):
        return False, "این توکن به یک ربات تعلق ندارد."
    return True, result


def webhook_info(token: str) -> dict:
    data = call_bot_api(token, "getWebhookInfo")
    return data.get("result") or {}


def token_belongs_to_deployment(token: str, username: str) -> bool:
    ok, result = validate_token(token)
    return ok and isinstance(result, dict) and result.get("username") == username
