"""قواعد اشتراک و سهمیه ربات برای هر کاربر."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import active_subscription
from ..models import Deployment, Plan, Subscription


def list_plans(db: Session, include_trial: bool = False) -> list[Plan]:
    plans = db.scalars(
        select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.days)
    ).all()
    if include_trial:
        return list(plans)
    return [p for p in plans if p.price_stars > 0]


def get_plan(db: Session, plan_id: int) -> Plan | None:
    return db.get(Plan, plan_id)


def bot_count(db: Session, user_id: int) -> int:
    return int(
        db.scalar(select(func.count(Deployment.id)).where(Deployment.user_id == user_id)) or 0
    )


def can_create_bot(db: Session, user_id: int) -> tuple[bool, str, int]:
    """آیا کاربر ظرفیت ساخت ربات جدید دارد؟"""
    sub = active_subscription(db, user_id)
    if sub is None:
        return False, "no_subscription", 0
    used = bot_count(db, user_id)
    if used >= sub.plan.max_bots:
        return False, "quota_exceeded", used
    return True, "ok", used


def subscription_summary(db: Session, user_id: int) -> tuple[Subscription | None, int]:
    return active_subscription(db, user_id), bot_count(db, user_id)
