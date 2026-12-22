from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

from app.core.config import Settings, get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(
    api_key: str | None = Security(api_key_header),
    settings: Settings = Depends(get_settings),
) -> str | None:
    """API_KEYS 为空时不校验，便于按文档中的 curl 示例本地调试。"""
    allowed = settings.api_key_set
    if not allowed:
        return None
    if api_key is None or api_key not in allowed:
        raise HTTPException(status_code=401, detail="invalid api key")
    return api_key
