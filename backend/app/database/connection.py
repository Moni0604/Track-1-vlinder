from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app import config

_args = {"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {}
_kw = {}
if ":memory:" in config.DATABASE_URL:  # one shared connection, otherwise each gets an empty DB
    from sqlalchemy.pool import StaticPool
    _kw["poolclass"] = StaticPool
engine = create_engine(config.DATABASE_URL, connect_args=_args, **_kw)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from app.models import announcement, task, agent_run  # noqa: F401  (register tables)
    Base.metadata.create_all(bind=engine)
