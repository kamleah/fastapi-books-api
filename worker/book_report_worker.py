
"""Learning module: RabbitMQ worker that builds CSV reports.

Flow: a message like {"job_id": "..."} arrives on the `book-report-jobs` queue -> this worker
marks the matching `report_jobs` row 'processing', writes a CSV into /app/reports and then sets
the status to 'completed' (or 'failed').

The producer is POST /api/v1/reports/books (app/routers/reports.py).
"""
import csv
import json
import logging
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import pika
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.logging_config import setup_logging
from app.models.book import Book
from app.models.report_job import ReportJob


setup_logging()
logger = logging.getLogger(__name__)

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "appuser")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "devpassword")

BOOK_REPORT_QUEUE = "book-report-jobs"
REPORTS_DIR = Path(os.getenv("REPORTS_DIR", "/app/reports"))


def update_job_status(
    job_id: str,
    status: str,
    error_message: str | None = None,
    report_path: str | None = None,
    started_at: datetime | None = None,
    completed_at: datetime | None = None,
) -> None:
    """Persist report job status in PostgreSQL."""

    with SessionLocal() as db:
        job = db.get(ReportJob, job_id)

        if job is None:
            raise ValueError(f"Report job not found: {job_id}")

        job.status = status
        job.error_message = error_message

        if report_path is not None:
            job.report_path = report_path

        if started_at is not None:
            job.started_at = started_at

        if completed_at is not None:
            job.completed_at = completed_at

        db.commit()

    logger.info("Report job status updated | job_id=%s | status=%s",
                job_id, status)


def generate_books_csv(job_id: str) -> Path:
    """Fetch books from PostgreSQL and write a CSV report."""

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    safe_job_id = re.sub(r"[^a-zA-Z0-9_-]", "_", job_id)
    report_path = REPORTS_DIR / f"books_{safe_job_id}.csv"

    with SessionLocal() as db:
        books = db.scalars(
            select(Book).order_by(Book.id)
        ).all()

        with report_path.open("w", newline="", encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["id", "title", "isbn", "price", "author_id"])

            for book in books:
                writer.writerow([
                    book.id,
                    book.title,
                    book.isbn,
                    book.price,
                    book.author_id,
                ])

    return report_path


def process_message(channel, method, properties, body):
    """Process a report job and persist its status."""

    job_id = None

    try:
        job = json.loads(body.decode("utf-8"))
        job_id = str(job["job_id"])

        logger.info("Report job received | job_id=%s", job_id)

        update_job_status(
            job_id,
            status="processing",
            started_at=datetime.now(timezone.utc),
        )

        report_path = generate_books_csv(job_id)

        update_job_status(
            job_id,
            status="completed",
            report_path=str(report_path),
            completed_at=datetime.now(timezone.utc),
        )

        logger.info(
            "Report generated successfully | job_id=%s | path=%s",
            job_id,
            report_path,
        )

        # Acknowledge only after the completed status is committed.
        channel.basic_ack(delivery_tag=method.delivery_tag)

    except Exception as exc:
        logger.exception("Report job failed | job_id=%s", job_id)

        if job_id is None:
            # Invalid message: don't retry it indefinitely.
            channel.basic_ack(delivery_tag=method.delivery_tag)
            return

        try:
            update_job_status(
                job_id,
                status="failed",
                error_message=str(exc)[:4000],
                completed_at=datetime.now(timezone.utc),
            )

            # This first version treats processing errors as terminal.
            channel.basic_ack(delivery_tag=method.delivery_tag)

        except Exception:
            logger.exception(
                "Could not persist failure status; requeueing | job_id=%s",
                job_id,
            )
            channel.basic_nack(
                delivery_tag=method.delivery_tag,
                requeue=True,
            )


def main():
    credentials = pika.PlainCredentials(
        RABBITMQ_USER,
        RABBITMQ_PASSWORD,
    )

    parameters = pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        credentials=credentials,
        heartbeat=60,
        blocked_connection_timeout=30,
    )

    while True:
        try:
            logger.info(
                "Connecting to RabbitMQ at %s:%s",
                RABBITMQ_HOST,
                RABBITMQ_PORT,
            )

            with pika.BlockingConnection(parameters) as connection:
                channel = connection.channel()

                channel.queue_declare(
                    queue=BOOK_REPORT_QUEUE,
                    durable=True,
                )

                channel.basic_qos(prefetch_count=1)
                channel.basic_consume(
                    queue=BOOK_REPORT_QUEUE,
                    on_message_callback=process_message,
                    auto_ack=False,
                )

                logger.info(
                    "Waiting for jobs in queue '%s'",
                    BOOK_REPORT_QUEUE,
                )

                channel.start_consuming()

        except KeyboardInterrupt:
            logger.info("Report worker stopped.")
            break

        except Exception:
            logger.exception("RabbitMQ connection or consumer error")
            time.sleep(5)


if __name__ == "__main__":
    main()
