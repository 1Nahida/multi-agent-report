from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "multi_agent_report",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Shanghai",
    enable_utc=False,
    task_track_started=True,
    worker_max_tasks_per_child=10,
)

# 文档中的启动命令是 celery -A app.workers.celery_app，Celery 会找 app 或 celery。
app = celery_app
