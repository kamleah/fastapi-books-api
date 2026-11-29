"""Small unit tests for helpers that need no database or HTTP."""
from app.core import config
from app.services import notifications
from app.workers.outbox_worker import MAX_RETRY_DELAY_SECONDS, retry_delay_seconds


def test_retry_delay_is_exponential_and_capped():
    assert [retry_delay_seconds(n) for n in (1, 2, 3, 4)] == [5, 10, 20, 40]
    assert retry_delay_seconds(50) == MAX_RETRY_DELAY_SECONDS


def test_gemini_model_default_and_override(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert config.get_gemini_model_name() == config.DEFAULT_GEMINI_MODEL
    monkeypatch.setenv("GEMINI_MODEL", "my-model")
    assert config.get_gemini_model_name() == "my-model"


def test_notification_is_skipped_when_kafka_not_configured(monkeypatch):
    monkeypatch.delenv("KAFKA_BOOTSTRAP_SERVERS", raising=False)
    notifications._get_producer.cache_clear()
    assert notifications.send_email_notification("a@example.com", "Hi", "Body") is False


def test_notification_is_published_to_kafka(monkeypatch):
    class FakeProducer:
        def __init__(self):
            self.sent = []

        def send(self, topic, value):
            self.sent.append((topic, value))

        def flush(self, timeout=None):
            pass

    fake = FakeProducer()
    monkeypatch.setattr(notifications, "_get_producer", lambda: fake)

    assert notifications.send_email_notification("a@example.com", "Hi", "Body") is True
    topic, event = fake.sent[0]
    assert topic == "notification-events"
    assert event == {"event": "EmailNotification", "to": "a@example.com", "subject": "Hi", "body": "Body"}


def test_notification_errors_never_propagate(monkeypatch):
    def broken():
        raise RuntimeError("kafka down")

    monkeypatch.setattr(notifications, "_get_producer", broken)
    broken.cache_clear = lambda: None  # mimic lru_cache API used in the error path
    assert notifications.send_email_notification("a@example.com", "Hi", "Body") is False
