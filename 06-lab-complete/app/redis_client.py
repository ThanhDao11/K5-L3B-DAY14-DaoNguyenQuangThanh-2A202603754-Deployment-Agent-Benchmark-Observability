"""
Kết nối Redis dùng chung cho rate limiter và cost guard.

Yêu cầu:
  • Đọc REDIS_URL từ config
  • App vẫn phải KHỞI ĐỘNG ĐƯỢC khi Redis chưa sẵn sàng (đừng ping Redis lúc import)
  • redis_healthy() dùng cho GET /ready: Redis không kết nối được → False
"""

from typing import Optional

import redis

from app.config import settings


def _create_client() -> Optional[redis.Redis]:
    if not settings.redis_url:
        return None
    return redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )


r: Optional[redis.Redis] = _create_client()


def get_redis() -> Optional[redis.Redis]:
    """Trả về Redis client dùng chung (khởi tạo lại nếu trước đó chưa có)."""
    global r
    if r is None and settings.redis_url:
        r = _create_client()
    return r


def redis_healthy() -> bool:
    """Kiểm tra kết nối Redis cho GET /ready; lỗi kết nối -> False."""
    client = get_redis()
    if client is None:
        return False
    try:
        return bool(client.ping())
    except Exception:
        return False
