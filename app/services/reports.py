"""Report jobs: create a job row, then queue it in RabbitMQ for the report worker.

Flow:  POST /api/v1/reports/books
         -> insert a ReportJob (status "queued")
         -> publish {"job_id": ...} to the durable `book-report-jobs` queue
       worker/book_report_worker.py consumes it, writes a CSV and sets the status
       to "completed" (or "failed"). Clients poll GET /api/v1/reports/{job_id}.
"""
import json
import os
import uuid
from pathlib import Path

import pika
from sqlalchemy.orm import Session

from app.models.report_job import ReportJob

BOOK_REPORT_QUEUE = "book-report-jobs"  # must match worker/book_report_worker.py
REPORT_TYPE_BOOKS = "books_csv"


class QueueUnavailableError(RuntimeError):
    """Raised when the message could not be delivered to RabbitMQ."""


def reports_dir() -> Path:
    """Folder where the worker writes CSV files (shared volume between api and worker)."""
    return Path(os.getenv("REPORTS_DIR", "./reports")).resolve()


def _publish(job_id: str) -> None:
    credentials = pika.PlainCredentials(
        os.getenv("RABBITMQ_USER", "appuser"),
        os.getenv("RABBITMQ_PASSWORD", "devpassword"),
    )
    parameters = pika.ConnectionParameters(
        host=os.getenv("RABBITMQ_HOST", "rabbitmq"),
        port=int(os.getenv("RABBITMQ_PORT", "5672")),
        credentials=credentials,
        socket_timeout=5,
        blocked_connection_timeout=5,
    )
    try:
        with pika.BlockingConnection(parameters) as connection:
            channel = connection.channel()
            channel.queue_declare(queue=BOOK_REPORT_QUEUE, durable=True)
            channel.basic_publish(
                exchange="",
                routing_key=BOOK_REPORT_QUEUE,
                body=json.dumps({"job_id": job_id}).encode("utf-8"),
                # delivery_mode=2 -> the message survives a RabbitMQ restart.
                properties=pika.BasicProperties(delivery_mode=2, content_type="application/json"),
            )
    except Exception as exc:
        raise QueueUnavailableError("Could not reach the report queue.") from exc


def create_books_report_job(db: Session) -> ReportJob:
    """Create a queued job and publish it. If publishing fails the job is marked failed."""
    job = ReportJob(id=str(uuid.uuid4()), report_type=REPORT_TYPE_BOOKS, status="queued")
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        _publish(job.id)
    except QueueUnavailableError as exc:
        job.status = "failed"
        job.error_message = str(exc)
        db.commit()
        raise
    return job


def get_job(db: Session, job_id: str) -> ReportJob | None:
    return db.get(ReportJob, job_id)


def resolve_report_file(job: ReportJob) -> Path | None:
    """Return the CSV path only if it exists and lives inside the reports folder."""
    if not job.report_path:
        return None
    path = Path(job.report_path).resolve()
    if reports_dir() not in path.parents or not path.is_file():
        return None
    return path
