from typing import Any
from redis import Redis
from rq import Queue

from app.core.config import Settings, get_settings


class JobQueueService:
    """Redis/RQ producer that offloads heavy AI and geospatial work to dedicated workers."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def get_connection(self) -> Redis:
        return Redis.from_url(
            self.settings.redis_url,
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
        )

    def get_queue(self, queue_name: str | None = None) -> Queue:
        conn = self.get_connection()
        return Queue(name=queue_name or self.settings.rq_default_queue, connection=conn)

    def check_redis_health(self) -> dict[str, Any]:
        try:
            conn = self.get_connection()
            ok = bool(conn.ping())
            return {"connected": ok}
        except Exception as exc:
            return {"connected": False, "error": str(exc)}

    def enqueue_task(self, func_path: str, *args: Any, **kwargs: Any) -> str:
        queue = self.get_queue()
        job = queue.enqueue(func_path, *args, **kwargs)
        return job.id
