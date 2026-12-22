from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.models import ReportTask, utcnow


class ReportEnqueueError(RuntimeError):
    """任务已落库，但未能投递到 Celery。"""


def create_and_enqueue(db: Session, topic: str) -> ReportTask:
    task = ReportTask(id=str(uuid4()), topic=topic, status="pending")
    db.add(task)
    db.commit()
    db.refresh(task)
    try:
        celery_task_id = _enqueue(task.id)
    except Exception as exc:
        task.status = "failed"
        task.error_message = f"enqueue failed: {exc}"
        task.updated_at = utcnow()
        db.commit()
        raise ReportEnqueueError(str(exc)) from exc
    task.celery_task_id = celery_task_id
    task.updated_at = utcnow()
    db.commit()
    db.refresh(task)
    return task


def get_report(db: Session, task_id: str) -> ReportTask | None:
    return db.get(ReportTask, task_id)


def mark_running(db: Session, task: ReportTask) -> None:
    task.status = "running"
    task.updated_at = utcnow()
    db.commit()


def mark_done(db: Session, task: ReportTask, markdown: str, output_path: Path) -> None:
    task.status = "done"
    task.report_markdown = markdown
    task.output_path = str(output_path)
    task.error_message = None
    task.updated_at = utcnow()
    db.commit()


def mark_failed(db: Session, task: ReportTask, message: str) -> None:
    task.status = "failed"
    task.error_message = message
    task.updated_at = utcnow()
    db.commit()


def write_report_file(task_id: str, markdown: str) -> Path:
    output_dir = Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{task_id}.md"
    path.write_text(markdown, encoding="utf-8")
    return path


def _enqueue(task_id: str) -> str:
    from app.workers.celery_app import celery_app

    result = celery_app.send_task(
        "app.workers.tasks.generate_report",
        args=[task_id],
    )
    return result.id
