import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from redis import Redis
from rq import Queue, SimpleWorker, Worker

load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def get_worker_class():
    """Use SimpleWorker on Windows (no os.fork) and standard Worker on POSIX."""
    return SimpleWorker if sys.platform.startswith("win") else Worker


def execute_mission_pipeline_job(mission_id: str, job_id: str | None = None) -> dict[str, object]:
    """RQ background task entrypoint executing the full AETHER 7-agent workflow."""
    from app.agents.orchestrator import run_agentic_workflow
    from app.db.base import ProcessingJob
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        job = db.get(ProcessingJob, job_id) if job_id else None
        result = run_agentic_workflow(db, mission_id=mission_id, job=job)
        db.commit()
        return result


def main() -> None:
    redis_url = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
    queue_name = os.getenv("RQ_QUEUE_NAME", "aether-jobs")
    connection = Redis.from_url(redis_url)
    worker_cls = get_worker_class()
    worker = worker_cls([Queue(queue_name, connection=connection)], connection=connection)
    worker.work()


if __name__ == "__main__":
    main()
