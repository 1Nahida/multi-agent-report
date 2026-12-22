from pydantic import BaseModel, Field


class ReportCreate(BaseModel):
    topic: str = Field(min_length=1, max_length=500)


class ReportAccepted(BaseModel):
    task_id: str
    status: str


class ReportRead(BaseModel):
    task_id: str
    topic: str
    status: str
    report: str | None = None
    error: str | None = None
