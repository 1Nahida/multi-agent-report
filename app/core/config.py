from functools import lru_cache
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "multi-agent-report"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"

    secret_key: str = "CHANGE_ME_to_a_long_random_string"
    api_keys: str = ""

    mysql_root_password: str = ""
    mysql_database: str = "report_db"
    mysql_user: str = "report_user"
    mysql_password: str = ""
    db_host: str = "127.0.0.1"
    db_port: int = 3306

    redis_url: str = "redis://127.0.0.1:6379/0"
    celery_broker_url: str = "redis://127.0.0.1:6379/1"
    celery_result_backend: str = "redis://127.0.0.1:6379/2"

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    tavily_api_key: str = ""

    qdrant_host: str = "qdrant"
    qdrant_port: int = 6333

    @property
    def database_url(self) -> str:
        user = quote_plus(self.mysql_user)
        password = quote_plus(self.mysql_password)
        return (
            f"mysql+pymysql://{user}:{password}"
            f"@{self.db_host}:{self.db_port}/{self.mysql_database}"
            "?charset=utf8mb4"
        )

    @property
    def api_key_set(self) -> set[str]:
        return {item.strip() for item in self.api_keys.split(",") if item.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()
