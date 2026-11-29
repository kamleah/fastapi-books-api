"""Learning module: Kafka consumer that pretends to send emails.

It listens on the `notification-events` topic and prints a fake email. The producer
is app/services/notifications.py, triggered when a book is created for an author
who has an email address.
"""
import json
import time

from kafka import KafkaConsumer


def fake_send_email(to: str, subject: str, body: str):
    time.sleep(10)
    print("=" * 60)
    print("[EMAIL] FAKE EMAIL SENDER")
    print(f"To      : {to}")
    print(f"Subject : {subject}")
    print(f"Body    : {body}")
    print("[EMAIL] Email sent successfully (FAKE)")
    print("=" * 60)


consumer = KafkaConsumer(
    "notification-events",
    bootstrap_servers="kafka:29092",
    group_id="email-notification-service",
    auto_offset_reset="earliest",
    enable_auto_commit=True,
    value_deserializer=lambda value: json.loads(value.decode("utf-8")),
)

print("[WORKER] Email Notification Worker started...")
print("[WORKER] Waiting for notification events...")

for message in consumer:
    try:
        event = message.value

        print(f"[KAFKA] Received event: {event}")

        if event.get("event") != "EmailNotification":
            print("[WORKER] Ignoring unknown event")
            continue

        fake_send_email(
            to=event["to"],
            subject=event["subject"],
            body=event["body"],
        )

    except Exception as exc:
        print(f"[WORKER] Error processing message: {exc}")
        time.sleep(1)