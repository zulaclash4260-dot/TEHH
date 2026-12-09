import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_TMP = Path(tempfile.mkdtemp(prefix="botsaz-tests-"))
os.environ.update(
    {
        "BOT_TOKEN": "123456789:AAtest-token-value-not-real-000000000",
        "OWNER_ID": "9223498710",
        "SECRET_KEY": "unit-test-secret-key",
        "DATABASE_URL": f"sqlite:///{_TMP / 'test.db'}",
        "DEPLOY_MODE": "simulate",
        "DEPLOY_ROOT": str(_TMP / "instances"),
        "PLATFORM_DOMAIN": "bots.example.com",
        "PREMIUM_EMOJI": "1",
    }
)

import pytest  # noqa: E402

from bot.db import SessionLocal, engine, init_db  # noqa: E402
from bot.models import Base  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _database():
    Base.metadata.create_all(engine)
    init_db()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
        session.rollback()
    finally:
        session.close()


@pytest.fixture()
def tmp_dir(tmp_path):
    return tmp_path
