from datetime import timedelta

from bot.crypto import decrypt, encrypt, mask_token
from bot.db import (
    active_subscription,
    cancel_subscriptions,
    grant_subscription,
    upsert_user,
)
from bot.models import Plan, SubscriptionStatus, User, utcnow


def _plan(db, code="basic"):
    return db.query(Plan).filter(Plan.code == code).one()


def _user(db, uid=555001):
    user = upsert_user(db, uid, "tester", "Test")
    db.flush()
    return user


def test_grant_creates_active_subscription(db):
    user = _user(db)
    sub = grant_subscription(db, user.id, _plan(db))
    db.flush()
    assert sub.status == SubscriptionStatus.ACTIVE.value
    assert active_subscription(db, user.id) is not None
    assert (sub.expires_at - sub.started_at).days == 30


def test_extend_adds_days_to_existing(db):
    user = _user(db, 555002)
    first = grant_subscription(db, user.id, _plan(db))
    db.flush()
    before = first.expires_at
    again = grant_subscription(db, user.id, _plan(db))
    db.flush()
    assert again.id == first.id
    assert again.expires_at == before + timedelta(days=30)


def test_expired_subscription_is_not_active(db):
    user = _user(db, 555003)
    sub = grant_subscription(db, user.id, _plan(db))
    sub.expires_at = utcnow() - timedelta(days=1)
    db.flush()
    assert active_subscription(db, user.id) is None


def test_cancel_deactivates(db):
    user = _user(db, 555004)
    grant_subscription(db, user.id, _plan(db))
    db.flush()
    assert cancel_subscriptions(db, user.id) == 1
    assert active_subscription(db, user.id) is None


def test_crypto_roundtrip_and_mask():
    token = "123456789:AAH-very-secret-token-value"
    blob = encrypt(token)
    assert token not in blob
    assert decrypt(blob) == token
    assert decrypt("garbage") == ""
    masked = mask_token(token)
    assert masked.startswith("1234")
    assert token.split(":")[1] not in masked


def test_upsert_user_updates_username(db):
    user = upsert_user(db, 555005, "old", "Old")
    db.flush()
    same = upsert_user(db, 555005, "new", "New")
    db.flush()
    assert same.id == user.id
    assert same.username == "new"
    assert db.query(User).filter(User.id == 555005).count() == 1
