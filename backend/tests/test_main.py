import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import infer_nodes, parse_duration_seconds, status_key


def test_status_key() -> None:
    assert status_key("job-123") == "job:job-123:status"


def test_parse_duration_seconds() -> None:
    assert parse_duration_seconds("1000.0", "1005.0") == 5.0
    assert parse_duration_seconds(None, "1005.0") is None


def test_infer_nodes_completed() -> None:
    nodes = infer_nodes("completed")
    assert len(nodes) == 3
    assert all(node["status"] == "completed" for node in nodes)


def test_infer_nodes_queued() -> None:
    nodes = infer_nodes("queued")
    assert all(node["status"] == "pending" for node in nodes)
