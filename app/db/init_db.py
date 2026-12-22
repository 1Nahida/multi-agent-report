from app.db.base import Base
from app.db.session import engine


def init_db() -> None:
    """没有 Alembic 迁移时的建表入口。正常启动走 alembic upgrade head。"""
    from app.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
