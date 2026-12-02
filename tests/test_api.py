"""
Integration Tests for ChainGuard Flask REST API Endpoints
"""

import pytest
from app import app
from database import Database


@pytest.fixture
def client():
    """Configures Flask test client."""
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_index_route(client):
    """Verifies that the root URL renders the dashboard HTML."""
    response = client.get("/")
    assert response.status_code == 200
    assert b"ChainGuard" in response.data
    assert b"Database Consistency Monitoring System" in response.data


def test_api_status(client):
    """Verifies that the /api/status endpoint returns valid connection info."""
    response = client.get("/api/status")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert "connection" in data
    assert "engine" in data["connection"]
    assert "primary_ledger" in data["counts"]


def test_api_tables(client):
    """Verifies that /api/tables returns table and column schema mapping."""
    response = client.get("/api/tables")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert "primary_ledger" in data["tables"]
    assert "replica_ledger" in data["tables"]
    assert "txn_id" in data["tables"]["primary_ledger"]


def test_api_seed(client):
    """Verifies that /api/seed populates tables successfully."""
    response = client.post("/api/seed")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert data["result"]["primary_records_seeded"] == 12


def test_api_audit(client):
    """Verifies that /api/audit runs reconciliation and returns a complete report."""
    response = client.post(
        "/api/audit",
        json={
            "source_table": "primary_ledger",
            "target_table": "replica_ledger",
            "primary_key": "txn_id"
        }
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    report = data["report"]
    assert "summary" in report
    assert "discrepancies" in report
    assert report["summary"]["missing_count"] == 2
    assert report["summary"]["extra_count"] == 2
    assert report["summary"]["mismatch_count"] == 4


def test_api_apply_resolution(client):
    """Verifies that /api/apply-resolution executes SQL fixes and syncs tables."""
    # Run audit first to get statements
    audit_res = client.post("/api/audit", json={})
    report = audit_res.get_json()["report"]
    statements = report["resolution_sql"]

    assert len(statements) > 0

    # Apply resolution statements
    res = client.post("/api/apply-resolution", json={"statements": statements})
    assert res.status_code == 200
    res_data = res.get_json()
    assert res_data["status"] == "success"
    assert res_data["applied_count"] == len(statements)

    # Re-run audit: consistency should now be 100%!
    re_audit = client.post("/api/audit", json={})
    re_report = re_audit.get_json()["report"]
    assert re_report["summary"]["consistency_score"] == 100.0


def test_api_history(client):
    """Verifies that /api/history returns logged audit execution entries."""
    response = client.get("/api/history")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "success"
    assert isinstance(data["history"], list)
    assert len(data["history"]) > 0
