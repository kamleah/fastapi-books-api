"""Notification integration health endpoint.

Kafka publisher/consumer wiring is environment-dependent; this endpoint reports
whether the broker URL is configured rather than pretending a message was sent.
"""
import os
from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


@router.get("/health")
def notifications_health():
    configured = bool(os.getenv("KAFKA_BOOTSTRAP_SERVERS"))
    return {
        "status": "configured" if configured else "not_configured",
        "broker_configured": configured,
        "message": "Broker configuration is present; verify the consumer is running."
        if configured else "Set KAFKA_BOOTSTRAP_SERVERS to enable Kafka integration.",
    }
