"""Report jobs (asynchronous CSV export)  ->  /api/v1/reports

  POST /api/v1/reports/books            queue a CSV export of all books  (202 Accepted)
  GET  /api/v1/reports/{job_id}         job status: queued | processing | completed | failed
  GET  /api/v1/reports/{job_id}/download   download the CSV once completed
  GET  /api/v1/reports/health           broker configuration check

This is the "slow work in the background" pattern: the API answers immediately with a
job id, a RabbitMQ worker does the heavy lifting, and the client polls for the result.
"""
import os

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services import reports as report_service

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


class ReportJobResponse(BaseModel):
    id: str
    report_type: str
    status: str
    error_message: str | None = None

    model_config = ConfigDict(from_attributes=True)


@router.get("/health")
def reports_health():
    """Check that the RabbitMQ settings are present (does not contact the broker)."""
    configured = bool(os.getenv("RABBITMQ_HOST"))
    return {
        "status": "configured" if configured else "not_configured",
        "broker_configured": configured,
        "reports_dir": os.getenv("REPORTS_DIR", "./reports"),
        "message": "Configuration found; submit a report and verify the worker."
        if configured else "Set RABBITMQ_HOST to enable report queue integration.",
    }


@router.post("/books", response_model=ReportJobResponse, status_code=status.HTTP_202_ACCEPTED)
def create_books_report(db: Session = Depends(get_db)):
    """Queue a CSV export of the whole catalogue and return the job to poll."""
    try:
        return report_service.create_books_report_job(db)
    except report_service.QueueUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The report queue is unavailable. Please try again shortly.",
        ) from exc


@router.get("/{job_id}", response_model=ReportJobResponse)
def get_report_job(job_id: str, db: Session = Depends(get_db)):
    """Return the current status of a report job, or 404."""
    job = report_service.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Report job not found")
    return job


@router.get("/{job_id}/download")
def download_report(job_id: str, db: Session = Depends(get_db)):
    """Download the generated CSV. 404 unknown job, 409 if it is not finished yet."""
    job = report_service.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Report job not found")
    if job.status != "completed":
        raise HTTPException(status_code=409, detail=f"Report is not ready (status: {job.status})")
    path = report_service.resolve_report_file(job)
    if path is None:
        raise HTTPException(status_code=404, detail="Report file is missing")
    return FileResponse(path, media_type="text/csv", filename=f"books_{job.id}.csv")
