from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.security import require_api_key
from app.schemas.report import ReportAccepted, ReportCreate, ReportRead
from app.services.report_service import ReportEnqueueError, create_and_enqueue, get_report

router = APIRouter()


@router.post("", status_code=202, response_model=ReportAccepted)
def create_report(
    body: ReportCreate,
    db: Session = Depends(get_db),
    _: str | None = Depends(require_api_key),
) -> ReportAccepted:
    try:
        task = create_and_enqueue(db, body.topic)
    except ReportEnqueueError as exc:
        raise HTTPException(status_code=503, detail="failed to enqueue report task") from exc
    return ReportAccepted(task_id=task.id, status=task.status)


@router.get("/{task_id}", response_model=ReportRead)
def read_report(
    task_id: str,
    db: Session = Depends(get_db),
    _: str | None = Depends(require_api_key),
) -> ReportRead:
    task = get_report(db, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    return ReportRead(
        task_id=task.id,
        topic=task.topic,
        status=task.status,
        report=task.report_markdown,
        error=task.error_message,
    )
