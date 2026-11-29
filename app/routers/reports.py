"""Report service health endpoint and report-job API namespace."""
import os
from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])


@router.get("/health")
def reports_health():
    # RabbitMQ worker is a separate process; this checks configuration only.
    configured = bool(os.getenv("RABBITMQ_HOST"))
    return {
        "status": "configured" if configured else "not_configured",
        "broker_configured": configured,
        "reports_dir": os.getenv("REPORTS_DIR", "./reports"),
        "message": "Configuration found; submit a report and verify the worker."
        if configured else "Set RABBITMQ_HOST to enable report queue integration.",
    }
