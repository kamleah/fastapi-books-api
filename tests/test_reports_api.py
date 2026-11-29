"""Tests for the report-job endpoints. RabbitMQ is replaced by a fake publisher."""
import pytest

from app.services import reports as report_service


@pytest.fixture()
def published(monkeypatch):
    """Capture job ids instead of talking to RabbitMQ."""
    sent = []
    monkeypatch.setattr(report_service, "_publish", sent.append)
    return sent


def test_create_report_queues_a_job(client, published):
    response = client.post("/api/v1/reports/books")
    assert response.status_code == 202
    job = response.json()
    assert job["status"] == "queued"
    assert published == [job["id"]]

    assert client.get(f"/api/v1/reports/{job['id']}").json()["status"] == "queued"


def test_download_before_completion_returns_409(client, published):
    job_id = client.post("/api/v1/reports/books").json()["id"]
    assert client.get(f"/api/v1/reports/{job_id}/download").status_code == 409


def test_unknown_job_returns_404(client):
    assert client.get("/api/v1/reports/does-not-exist").status_code == 404


def test_queue_failure_returns_503_and_marks_job_failed(client, db, monkeypatch):
    def boom(_job_id):
        raise report_service.QueueUnavailableError("down")

    monkeypatch.setattr(report_service, "_publish", boom)
    assert client.post("/api/v1/reports/books").status_code == 503

    from app.models.report_job import ReportJob

    job = db.query(ReportJob).one()
    assert job.status == "failed"


def test_download_completed_report(client, db, published, tmp_path, monkeypatch):
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path))
    job_id = client.post("/api/v1/reports/books").json()["id"]

    csv_file = tmp_path / f"books_{job_id}.csv"
    csv_file.write_text("id,title\n1,Test\n")

    from app.models.report_job import ReportJob

    job = db.get(ReportJob, job_id)
    job.status = "completed"
    job.report_path = str(csv_file)
    db.commit()

    response = client.get(f"/api/v1/reports/{job_id}/download")
    assert response.status_code == 200
    assert response.text.startswith("id,title")


def test_download_refuses_files_outside_reports_dir(client, db, published, tmp_path, monkeypatch):
    monkeypatch.setenv("REPORTS_DIR", str(tmp_path / "reports"))
    outside = tmp_path / "secret.txt"
    outside.write_text("secret")
    job_id = client.post("/api/v1/reports/books").json()["id"]

    from app.models.report_job import ReportJob

    job = db.get(ReportJob, job_id)
    job.status = "completed"
    job.report_path = str(outside)
    db.commit()

    assert client.get(f"/api/v1/reports/{job_id}/download").status_code == 404
