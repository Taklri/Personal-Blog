import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from backend.config import settings

api_key_header = APIKeyHeader(name="X-API-KEY", auto_error=False)

def require_admin(api_key: str | None = Security(api_key_header)):
    if api_key is None or not secrets.compare_digest(api_key, settings.admin_api_key):
        raise HTTPException (status_code=401, detail="Invalid or missing API Key")
