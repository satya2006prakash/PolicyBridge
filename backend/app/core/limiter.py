"""
PolicyBridge AI — Rate Limiter configuration
Protects authentication and expensive AI analysis endpoints.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings

limiter = Limiter(
    key_func=get_remote_address,
    enabled=settings.app_env != "test",
)
