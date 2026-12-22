import logging

from app.agents.crew import run_report
from app.db.session import SessionLocal
from app.services.report_service import (
    get_report,
    mark_done,
    mark_failed,
    mark_running,
    write_report_file,
)
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.workers.tasks.generate_report")
def generate_report(task_id: str) -> dict[str, str | bool]:
    db = SessionLocal()
    try:
        task = get_report(db, task_id)
        if task is None:
            logger.error("report task %s not found", task_id)
            return {"ok": False, "error": "task not found"}
        mark_running(db, task)
        try:
            markdown = run_report(task.topic)
            path = write_report_file(task.id, markdown)
        except Exception as exc:
            logger.exception("report task %s failed", task_id)
            mark_failed(db, task, str(exc))
            return {"ok": False, "error": str(exc)}
        mark_done(db, task, markdown, path)
        return {"ok": True, "task_id": task_id}
    finally:
        db.close()
