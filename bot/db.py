"""اتصال دیتابیس، ساخت جدول‌ها و داده‌های اولیه."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from .config import settings
from .models import Base, Plan, Product, Subscription, SubscriptionStatus, User, utcnow

_url = settings.database_url
if _url.startswith("sqlite:///"):
    Path(_url.replace("sqlite:///", "", 1)).parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(_url, future=True, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)


@contextmanager
def session_scope() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


DEFAULT_PLANS = [
    {
        "code": "trial",
        "title": "پلن تست ۷ روزه",
        "days": settings.trial_days,
        "max_bots": settings.trial_max_bots,
        "price_stars": 0,
    },
    {
        "code": "basic",
        "title": "پلن پایه — ۳۰ روز",
        "days": 30,
        "max_bots": 1,
        "price_stars": 200,
    },
    {
        "code": "pro",
        "title": "پلن حرفه‌ای — ۹۰ روز",
        "days": 90,
        "max_bots": 3,
        "price_stars": 500,
    },
]

FAOXIMA_PRODUCT = {
    "slug": "faoxima",
    "title": "فاکسیما | Faoxima",
    "tagline": "ربات فروش سرویس و مدیریت کاربر — آماده استقرار با توکن خودتان",
    "description": (
        "فاکسیما یک ربات کامل فروش است: پنل مدیریت، مدیریت کاربران، "
        "پرداخت‌ها و گزارش‌ها. شما فقط توکن ربات و آیدی عددی خودتان را می‌دهید؛ "
        "پلتفرم آن را روی سرور اختصاصی خودتان بالا می‌آورد و دامنه و وب‌هوک را "
        "تنظیم می‌کند. کد و داده هر کاربر در کانتینر جدا ذخیره می‌شود."
    ),
    "repo_url": settings.faoxima_repo,
}


def init_db() -> None:
    Base.metadata.create_all(engine)
    with session_scope() as db:
        for plan in DEFAULT_PLANS:
            exists = db.scalar(select(Plan).where(Plan.code == plan["code"]))
            if not exists:
                db.add(Plan(**plan))
        if not db.scalar(select(Product).where(Product.slug == FAOXIMA_PRODUCT["slug"])):
            db.add(Product(**FAOXIMA_PRODUCT))


def upsert_user(db: Session, user_id: int, username: str | None, first_name: str | None) -> User:
    user = db.get(User, user_id)
    if user is None:
        user = User(id=user_id, username=username, first_name=first_name)
        db.add(user)
        db.flush()
    else:
        user.username = username
        user.first_name = first_name
        user.last_seen_at = utcnow()
    return user


def active_subscription(db: Session, user_id: int) -> Subscription | None:
    subs = db.scalars(
        select(Subscription)
        .where(Subscription.user_id == user_id)
        .order_by(Subscription.expires_at.desc())
    ).all()
    for sub in subs:
        if sub.is_active_now():
            return sub
    return None


def expire_stale_subscriptions(db: Session) -> int:
    now = utcnow()
    stale = db.scalars(
        select(Subscription).where(Subscription.status == SubscriptionStatus.ACTIVE.value)
    ).all()
    count = 0
    for sub in stale:
        expires = sub.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=now.tzinfo)
        if expires <= now:
            sub.status = SubscriptionStatus.EXPIRED.value
            count += 1
    return count


def grant_subscription(
    db: Session,
    user_id: int,
    plan: Plan,
    granted_by: int | None = None,
    note: str | None = None,
    extend_existing: bool = True,
) -> Subscription:
    """اشتراک جدید می‌دهد یا اشتراک فعال فعلی را تمدید می‌کند."""
    current = active_subscription(db, user_id)
    now = utcnow()
    if current and extend_existing:
        base = current.expires_at
        if base.tzinfo is None:
            base = base.replace(tzinfo=now.tzinfo)
        current.expires_at = max(base, now) + timedelta(days=plan.days)
        current.plan_id = plan.id
        current.note = note or current.note
        return current

    sub = Subscription(
        user_id=user_id,
        plan_id=plan.id,
        status=SubscriptionStatus.ACTIVE.value,
        started_at=now,
        expires_at=now + timedelta(days=plan.days),
        granted_by=granted_by,
        note=note,
    )
    db.add(sub)
    db.flush()
    return sub


def cancel_subscriptions(db: Session, user_id: int) -> int:
    subs = db.scalars(
        select(Subscription).where(
            Subscription.user_id == user_id,
            Subscription.status == SubscriptionStatus.ACTIVE.value,
        )
    ).all()
    for sub in subs:
        sub.status = SubscriptionStatus.CANCELLED.value
    return len(subs)
