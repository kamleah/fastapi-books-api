"""Kafka producer for notification events.

The `email-worker` container (worker/email_notification.py) consumes the
`notification-events` topic and "sends" the email. This module is the producer side.

Design rule: notifications are a nice-to-have. If Kafka is down or not configured the
failure is logged and swallowed, so creating a book never fails because of an email.
"""
import json
import logging
import os
from functools import lru_cache

logger = logging.getLogger(__name__)

NOTIFICATION_TOPIC = "notification-events"


@lru_cache(maxsize=1)
def _get_producer():
    """Create the Kafka producer once (lazily) and reuse it. Returns None if not configured."""
    servers = os.getenv("KAFKA_BOOTSTRAP_SERVERS")
    if not servers:
        return None

    # Imported here so the API still starts when kafka-python is not installed.
    from kafka import KafkaProducer

    return KafkaProducer(
        bootstrap_servers=servers.split(","),
        value_serializer=lambda value: json.dumps(value).encode("utf-8"),
        # Fail fast instead of blocking the HTTP request for a minute.
        max_block_ms=2000,
        request_timeout_ms=3000,
        retries=1,
    )


def send_email_notification(to: str, subject: str, body: str) -> bool:
    """Publish an `EmailNotification` event. Returns True if it was handed to Kafka."""
    try:
        producer = _get_producer()
        if producer is None:
            logger.info("Kafka not configured; skipping email notification to %s", to)
            return False

        producer.send(
            NOTIFICATION_TOPIC,
            {"event": "EmailNotification", "to": to, "subject": subject, "body": body},
        )
        producer.flush(timeout=3)
        return True
    except Exception:
        # Do not cache a broken producer; try again on the next call.
        _get_producer.cache_clear()
        logger.exception("Could not publish email notification to Kafka")
        return False
