import os
import sys

from dotenv import load_dotenv
from redis import Redis
from rq import Queue, SimpleWorker, Worker

load_dotenv()


def get_worker_class():
    """Use SimpleWorker on Windows (no os.fork) and standard Worker on POSIX."""
    return SimpleWorker if sys.platform.startswith("win") else Worker


def main() -> None:
    redis_url = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
    queue_name = os.getenv("RQ_QUEUE_NAME", "aether-jobs")
    connection = Redis.from_url(redis_url)
    worker_cls = get_worker_class()
    worker = worker_cls([Queue(queue_name, connection=connection)], connection=connection)
    worker.work()


if __name__ == "__main__":
    main()
