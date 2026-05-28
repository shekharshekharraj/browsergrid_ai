import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import job_payload_key, status_key


def test_status_key() -> None:
    assert status_key("abc") == "job:abc:status"


def test_job_payload_key() -> None:
    assert job_payload_key("abc") == "job:abc:payload"
