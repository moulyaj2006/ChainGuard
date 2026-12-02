"""
ChainGuard V3 Comprehensive System Test Suite
============================================
Verifies:
1. 3 Bank sample databases connectivity and schema inspection
2. MultiDatabaseMonitor consistency check (missing, extra, value diff, duplicate detection)
3. DataQualityEngine audits (NULL values, duplicates, invalid emails, negative bounds, broken references)
4. Smart Issue Explainer and Resolution application (compensatory DML & audit persistence)
5. Live drift simulation for viva demonstrations
6. CSV and Printable/PDF export endpoints
"""

import os
import json
import pytest
from app import app
from database import Database, ConnectionManager
from models import ConnectionModel, AuditModel, DiscrepancyModel
from reconciliation.multi_db_monitor import MultiDatabaseMonitor
from reconciliation.quality_checker import DataQualityEngine
from scripts.simulate_drift import simulate_primary_drift
from scripts.create_sample_databases import main as reset_sample_databases


@pytest.fixture(scope="module")
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


@pytest.fixture(scope="module", autouse=True)
def setup_bank_databases():
    """Ensure bank databases are freshly seeded before tests."""
    reset_sample_databases()


def test_01_bank_sample_databases_and_connections():
    """Verifies all 3 sample databases exist and are registered in system_connections."""
    conns = ConnectionModel.list_all()
    names = [c["name"] for c in conns]
    assert any("Bank Primary Core" in n for n in names)
    assert any("Bank Replica Core" in n for n in names)
    assert any("Bank Transactions" in n for n in names)

    # Check that the files actually exist on disk
    for c in conns:
        if "Bank" in c["name"]:
            assert os.path.exists(c["file_path"]), f"Database file not found: {c['file_path']}"


def test_02_multi_db_consistency_check_accounts():
    """Verifies consistency check detects missing, value differences, and duplicate records."""
    conns = ConnectionModel.list_all()
    src = next(c for c in conns if "Bank Primary" in c["name"])
    tgt = next(c for c in conns if "Bank Replica" in c["name"])

    report = MultiDatabaseMonitor.check_consistency(
        source_conn_id=src["id"],
        target_conn_id=tgt["id"],
        table_name="accounts",
        primary_key="account_id"
    )

    assert report is not None
    assert report["source_database"] == src["name"]
    assert report["target_database"] == tgt["name"]
    
    # Intentional anomalies in accounts:
    # 1. Missing in replica: ACC-2008
    # 2. Value mismatch: ACC-2001 (balance), ACC-2004 (status)
    # 3. Duplicate in replica: ACC-2002
    categories = [f["category"] for f in report["findings"]]
    assert "MISSING_IN_TARGET" in categories
    assert "VALUE_MISMATCH" in categories
    assert "DUPLICATE_RECORD" in categories

    records = [f["record_id"] for f in report["findings"]]
    assert "ACC-2008" in records
    assert "ACC-2001" in records
    assert "ACC-2002" in records


def test_03_multi_db_consistency_check_customers():
    """Verifies consistency check detects phantom/extra and missing records on customers."""
    conns = ConnectionModel.list_all()
    src = next(c for c in conns if "Bank Primary" in c["name"])
    tgt = next(c for c in conns if "Bank Replica" in c["name"])

    report = MultiDatabaseMonitor.check_consistency(
        source_conn_id=src["id"],
        target_conn_id=tgt["id"],
        table_name="customers",
        primary_key="customer_id"
    )

    categories = [f["category"] for f in report["findings"]]
    assert "MISSING_IN_TARGET" in categories
    assert "EXTRA_IN_TARGET" in categories
    assert "VALUE_MISMATCH" in categories

    records = [f["record_id"] for f in report["findings"]]
    assert "CUST-1005" in records  # Missing in replica
    assert "CUST-9999" in records  # Extra in replica
    assert "CUST-1002" in records  # Email mismatch


def test_04_data_quality_engine_incoming_transactions():
    """Verifies DataQualityEngine detects all 5 classes of data quality anomalies."""
    conns = ConnectionModel.list_all()
    tx_conn = next(c for c in conns if "Transactions" in c["name"])

    conn_config = {
        "name": tx_conn["name"],
        "db_type": tx_conn["db_type"],
        "database_name": tx_conn["database_name"],
        "file_path": tx_conn["file_path"]
    }

    report = DataQualityEngine.run_quality_check(
        conn_config=conn_config,
        table_name="incoming_transactions",
        primary_key="txn_ref"
    )

    assert report is not None
    assert report["issues_count"] >= 5
    assert report["quality_score"] < 100.0

    issue_types = [i["issue_type"] for i in report["issues"]]
    assert "DUPLICATE_IDENTIFIER" in issue_types
    assert "NULL_VALUE" in issue_types
    assert "BROKEN_REFERENCE" in issue_types
    assert "INVALID_RANGE" in issue_types
    assert "INVALID_EMAIL" in issue_types

    # Ensure every issue contains a detailed diagnostic explanation
    for issue in report["issues"]:
        expl = issue["explanation"]
        assert "what_happened" in expl
        assert "why_it_happened" in expl
        assert "possible_impact" in expl
        assert "suggested_correction" in expl
        assert "suggested_sql" in expl


def test_05_smart_resolution_application_and_audit():
    """Verifies that applying a suggested resolution executes on target DB and logs audit."""
    conns = ConnectionModel.list_all()
    tgt = next(c for c in conns if "Bank Replica" in c["name"])

    # Synchronize Sophia Chen's email in replica
    sql = "UPDATE customers SET email = 'sophia.chen@apexbank.com' WHERE customer_id = 'CUST-1002';"
    result = MultiDatabaseMonitor.apply_remediation_sql(
        target_conn_id=tgt["id"],
        sql_statement=sql,
        discrepancy_ref="MISMATCH_CUST-1002"
    )

    assert result["success"] is True
    assert result["rows_affected"] == 1

    # Verify audit log was recorded
    recent = AuditModel.list_recent(limit=5)
    assert any(a["audit_type"] == "resolution_applied" for a in recent)


def test_06_live_drift_simulator():
    """Verifies that simulate_primary_drift introduces live mismatch."""
    success, msg = simulate_primary_drift()
    assert success is True
    assert "ACC-2003" in msg

    # Re-run check on accounts to confirm drift was captured
    conns = ConnectionModel.list_all()
    src = next(c for c in conns if "Bank Primary" in c["name"])
    tgt = next(c for c in conns if "Bank Replica" in c["name"])

    report = MultiDatabaseMonitor.check_consistency(
        source_conn_id=src["id"],
        target_conn_id=tgt["id"],
        table_name="accounts",
        primary_key="account_id"
    )
    records = [f["record_id"] for f in report["findings"]]
    # ACC-2003 should now appear among discrepancies due to the balance modification!
    assert "ACC-2003" in records


def test_07_api_endpoints_consistency_and_quality(client):
    """Verifies REST endpoints for consistency check and quality audit."""
    conns = ConnectionModel.list_all()
    src = next(c for c in conns if "Bank Primary" in c["name"])
    tgt = next(c for c in conns if "Bank Replica" in c["name"])
    tx_conn = next(c for c in conns if "Transactions" in c["name"])

    # 1. /api/monitor/check
    resp = client.post("/api/monitor/check", json={
        "source_conn_id": src["id"],
        "target_conn_id": tgt["id"],
        "table_name": "employees",
        "primary_key": "employee_id"
    })
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "success"
    assert "findings" in data["report"]

    # 2. /api/quality/check
    resp_q = client.post("/api/quality/check", json={
        "conn_id": tx_conn["id"],
        "table_name": "customer_staging",
        "primary_key": "staging_id"
    })
    assert resp_q.status_code == 200
    data_q = resp_q.get_json()
    assert data_q["status"] == "success"
    assert data_q["report"]["issues_count"] > 0


def test_08_reports_export_csv_and_printable(client):
    """Verifies CSV download and Printable/PDF HTML report generation."""
    # CSV export
    csv_resp = client.get("/api/reports/export/csv")
    assert csv_resp.status_code == 200
    assert csv_resp.mimetype == "text/csv"
    assert b"Discrepancy_ID,Type,Severity" in csv_resp.data

    # Printable HTML / PDF view
    print_resp = client.get("/api/reports/export/printable")
    assert print_resp.status_code == 200
    assert print_resp.mimetype == "text/html"
    assert b"ChainGuard Audit Report" in print_resp.data
    assert b"@media print" in print_resp.data


def test_09_viva_reset_demo_api(client):
    """Verifies /api/reset-demo endpoint restores databases."""
    resp = client.post("/api/reset-demo")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "success"
