from collections.abc import Generator

from redis import Redis
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import SessionLocal

_redis_client: Redis | None = None


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_redis() -> Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = Redis.from_url(
            get_settings().redis_url,
            decode_responses=True,
        )
    return _redis_client
