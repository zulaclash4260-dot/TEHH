from pyrogram.enums import ButtonStyle

from bot.config import settings
from bot.models import Plan, Product, User, Order
from bot.ui import keyboards as kb
from bot.ui import texts
from bot.ui.emoji import em, emoji_id


def test_premium_emoji_tag_when_enabled():
    assert "<emoji id=" in em("rocket")
    assert emoji_id("rocket") is not None


def test_plain_emoji_when_disabled(monkeypatch):
    import types

    from bot.ui import emoji as emoji_module

    monkeypatch.setattr(
        emoji_module, "settings", types.SimpleNamespace(premium_emoji=False)
    )
    assert em("rocket") == "🚀"
    assert emoji_id("rocket") is None


def test_main_menu_has_colored_buttons_and_admin_hidden():
    normal = kb.main_menu(is_admin=False, has_sub=True).inline_keyboard
    texts_all = [b.text for row in normal for b in row]
    assert "خرید محصول" in texts_all
    assert "پنل ادمین" not in texts_all

    admin = kb.main_menu(is_admin=True, has_sub=True).inline_keyboard
    admin_buttons = [b for row in admin for b in row]
    admin_panel = [b for b in admin_buttons if b.text == "پنل ادمین"]
    assert admin_panel and admin_panel[0].style == ButtonStyle.DANGER

    buy = [b for b in admin_buttons if b.text == "خرید محصول"][0]
    assert buy.style == ButtonStyle.SUCCESS


def test_confirm_keyboard_styles():
    rows = kb.confirm_kb(12).inline_keyboard
    flat = {b.text: b for row in rows for b in row}
    assert flat["تایید و ساخت"].style == ButtonStyle.SUCCESS
    assert flat["لغو"].style == ButtonStyle.DANGER
    assert flat["تایید و ساخت"].callback_data == "order:confirm:12"


def test_welcome_and_plan_copy_are_specific():
    text = texts.plans_list(
        [Plan(code="basic", title="پلن پایه — ۳۰ روز", days=30, max_bots=1, price_stars=200)]
    )
    assert "۲۰۰ استارز" in text
    assert "۳۰ روز" in text


def test_product_card_mentions_required_inputs():
    product = Product(
        slug="faoxima",
        title="فاکسیما",
        tagline="x",
        description="y",
        repo_url="z",
    )
    body = texts.product_card(product, None, 0)
    assert "توکن" in body and "آیدی عددی" in body


def test_my_bots_empty_state_has_next_step():
    body = texts.my_bots([])
    assert "خرید محصول" in body
