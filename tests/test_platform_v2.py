"""
ChainGuard Enterprise Test Suite: 12 End-to-End Validation Scenarios
=====================================================================
Automated tests covering all 12 platform requirements:
1.  Identical databases (100% health score, 0 discrepancies)
2.  Missing records detection (Mode 1: Primary–Replica)
3.  Extra records detection (Mode 1: Primary–Replica)
4.  Duplicate records detection (Mode 1 & Mode 2)
5.  Different column values / value mismatches (Mode 1)
6.  Different data types & schema differences (Mode 1)
7.  Null values validation (NULL vs empty/value handling)
8.  Invalid database connection handling (SQLite, MySQL, PostgreSQL)
9.  Missing foreign key references across databases (Mode 2)
10. Order and payment amount mismatches (Mode 2 Financial Integrity)
11. Inventory consistency checks (Mode 2 Inventory Balance)
12. Audit history, granular discrepancy, and alert persistence & updates
"""

import pytest
from app import app
from database import Database, ConnectionManager
from seed_data import seed_database
from reconciliation.base import normalize_value, values_are_equal
from reconciliation.primary_replica import PrimaryReplicaEngine
from reconciliation.cross_database import CrossDatabaseEngine
from reconciliation.explainer import AnomalyExplainer


@pytest.fixture(scope="session", autouse=True)
def init_test_environment():
    """Initializes and seeds the database before the test session."""
    seed_database()


@pytest.fixture
def client():
    """Configures Flask test client."""
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


# =====================================================================
# SCENARIO 1: Identical Databases (100% Health Score)
# =====================================================================
def test_01_identical_databases_perfect_health():
    """Verifies that identical tables yield a 100% health score with zero discrepancies."""
    Database.execute_non_query("DROP TABLE IF EXISTS t1_src;")
    Database.execute_non_query("DROP TABLE IF EXISTS t1_tgt;")
    Database.execute_non_query(
        "CREATE TABLE t1_src (id INTEGER PRIMARY KEY, code TEXT, amount REAL, status TEXT);"
    )
    Database.execute_non_query(
        "CREATE TABLE t1_tgt (id INTEGER PRIMARY KEY, code TEXT, amount REAL, status TEXT);"
    )

    rows = [
        (1, "TXN-A", 150.00, "COMPLETED"),
        (2, "TXN-B", 320.50, "COMPLETED"),
        (3, "TXN-C", 99.99, "PENDING")
    ]
    for r in rows:
        Database.execute_non_query("INSERT INTO t1_src VALUES (?, ?, ?, ?);", r)
        Database.execute_non_query("INSERT INTO t1_tgt VALUES (?, ?, ?, ?);", r)

    report = PrimaryReplicaEngine.run_audit(
        source_table="t1_src",
        target_table="t1_tgt",
        primary_key="id"
    )

    summary = report["summary"]
    assert summary["consistency_score"] == 100.0
    assert summary["is_consistent"] is True
    assert summary["missing_count"] == 0
    assert summary["extra_count"] == 0
    assert summary["mismatch_count"] == 0
    assert summary["duplicate_count"] == 0
    assert len(report["discrepancies"]["missing"]) == 0
    assert len(report["discrepancies"]["extra"]) == 0
    assert len(report["discrepancies"]["mismatched"]) == 0

    # Cleanup
    Database.execute_non_query("DROP TABLE t1_src;")
    Database.execute_non_query("DROP TABLE t1_tgt;")


# =====================================================================
# SCENARIO 2: Missing Records Detection (Mode 1)
# =====================================================================
def test_02_missing_records_detection():
    """Verifies that missing records in the target replica are accurately detected."""
    Database.execute_non_query("DROP TABLE IF EXISTS t2_src;")
    Database.execute_non_query("DROP TABLE IF EXISTS t2_tgt;")
    Database.execute_non_query(
        "CREATE TABLE t2_src (id INTEGER PRIMARY KEY, label TEXT, val REAL);"
    )
    Database.execute_non_query(
        "CREATE TABLE t2_tgt (id INTEGER PRIMARY KEY, label TEXT, val REAL);"
    )

    Database.execute_non_query("INSERT INTO t2_src VALUES (1, 'Alpha', 10.0);")
    Database.execute_non_query("INSERT INTO t2_src VALUES (2, 'Beta', 20.0);")
    Database.execute_non_query("INSERT INTO t2_src VALUES (3, 'Gamma', 30.0);")

    Database.execute_non_query("INSERT INTO t2_tgt VALUES (1, 'Alpha', 10.0);")
    Database.execute_non_query("INSERT INTO t2_tgt VALUES (2, 'Beta', 20.0);")
    # Record 3 is deliberately missing in target

    report = PrimaryReplicaEngine.run_audit(
        source_table="t2_src",
        target_table="t2_tgt",
        primary_key="id"
    )

    summary = report["summary"]
    assert summary["missing_count"] == 1
    assert summary["consistency_score"] < 100.0
    missing_items = report["discrepancies"]["missing"]
    assert len(missing_items) == 1
    assert missing_items[0]["id"] == 3
    assert missing_items[0]["label"] == "Gamma"

    # Verify generated resolution SQL contains compensatory INSERT
    assert any("INSERT INTO `t2_tgt`" in sql and "'Gamma'" in sql for sql in report["resolution_sql"])

    # Cleanup
    Database.execute_non_query("DROP TABLE t2_src;")
    Database.execute_non_query("DROP TABLE t2_tgt;")


# =====================================================================
# SCENARIO 3: Extra Records Detection (Mode 1)
# =====================================================================
def test_03_extra_records_detection():
    """Verifies that extra records present only in the target replica are accurately detected."""
    Database.execute_non_query("DROP TABLE IF EXISTS t3_src;")
    Database.execute_non_query("DROP TABLE IF EXISTS t3_tgt;")
    Database.execute_non_query("CREATE TABLE t3_src (id INTEGER PRIMARY KEY, label TEXT);")
    Database.execute_non_query("CREATE TABLE t3_tgt (id INTEGER PRIMARY KEY, label TEXT);")

    Database.execute_non_query("INSERT INTO t3_src VALUES (1, 'Item 1');")
    Database.execute_non_query("INSERT INTO t3_tgt VALUES (1, 'Item 1');")
    Database.execute_non_query("INSERT INTO t3_tgt VALUES (99, 'Rogue Item');")

    report = PrimaryReplicaEngine.run_audit(
        source_table="t3_src",
        target_table="t3_tgt",
        primary_key="id"
    )

    summary = report["summary"]
    assert summary["extra_count"] == 1
    extra_items = report["discrepancies"]["extra"]
    assert len(extra_items) == 1
    assert extra_items[0]["id"] == 99

    # Verify resolution SQL contains compensatory DELETE
    assert any("DELETE FROM `t3_tgt` WHERE `id` = 99;" in sql for sql in report["resolution_sql"])

    # Cleanup
    Database.execute_non_query("DROP TABLE t3_src;")
    Database.execute_non_query("DROP TABLE t3_tgt;")


# =====================================================================
# SCENARIO 4: Duplicate Records Detection (Mode 1 & Mode 2)
# =====================================================================
def test_04_duplicate_records_detection():
    """Verifies detection of duplicate records in both Mode 1 and Mode 2."""
    # Mode 1 Duplicates (non-enforced primary key or table scan)
    Database.execute_non_query("DROP TABLE IF EXISTS t4_src;")
    Database.execute_non_query("DROP TABLE IF EXISTS t4_tgt;")
    Database.execute_non_query("CREATE TABLE t4_src (id INT, item TEXT);")
    Database.execute_non_query("CREATE TABLE t4_tgt (id INT, item TEXT);")

    Database.execute_non_query("INSERT INTO t4_src VALUES (1, 'A');")
    Database.execute_non_query("INSERT INTO t4_src VALUES (1, 'A duplicate');")
    Database.execute_non_query("INSERT INTO t4_tgt VALUES (1, 'A');")

    report1 = PrimaryReplicaEngine.run_audit(
        source_table="t4_src",
        target_table="t4_tgt",
        primary_key="id"
    )
    assert report1["summary"]["duplicate_count"] >= 1
    assert any(d["key"] == 1 for d in report1["discrepancies"]["duplicates"])

    # Mode 2 Duplicates: ec_shipments has duplicate tracking number TRK-998811
    report2 = CrossDatabaseEngine.run_audit()
    dup_violations = [v for v in report2["violations"] if v.get("category") == "duplicates"]
    assert len(dup_violations) >= 1
    assert any("TRK-998811" in str(v.get("details", {})) for v in dup_violations)

    # Cleanup
    Database.execute_non_query("DROP TABLE t4_src;")
    Database.execute_non_query("DROP TABLE t4_tgt;")


# =====================================================================
# SCENARIO 5: Different Column Values & Numeric Tolerance (Mode 1)
# =====================================================================
def test_05_column_value_mismatches_and_tolerance():
    """Verifies column-level difference detection and floating-point tolerance handling."""
    Database.execute_non_query("DROP TABLE IF EXISTS t5_src;")
    Database.execute_non_query("DROP TABLE IF EXISTS t5_tgt;")
    Database.execute_non_query(
        "CREATE TABLE t5_src (id INTEGER PRIMARY KEY, status TEXT, amount REAL, note TEXT);"
    )
    Database.execute_non_query(
        "CREATE TABLE t5_tgt (id INTEGER PRIMARY KEY, status TEXT, amount REAL, note TEXT);"
    )

    # Row 1: Real mismatch (status and amount differ)
    Database.execute_non_query("INSERT INTO t5_src VALUES (1, 'ACTIVE', 500.00, 'Same');")
    Database.execute_non_query("INSERT INTO t5_tgt VALUES (1, 'SUSPENDED', 550.00, 'Same');")

    # Row 2: Tiny float variance (within 1e-5 tolerance, should NOT be flagged)
    Database.execute_non_query("INSERT INTO t5_src VALUES (2, 'OK', 100.0000001, 'Same');")
    Database.execute_non_query("INSERT INTO t5_tgt VALUES (2, 'OK', 100.0000002, 'Same');")

    report = PrimaryReplicaEngine.run_audit(
        source_table="t5_src",
        target_table="t5_tgt",
        primary_key="id"
    )

    summary = report["summary"]
    assert summary["mismatch_count"] == 1  # Only row 1 should be mismatched
    mismatches = report["discrepancies"]["mismatched"]
    assert len(mismatches) == 1
    diff = mismatches[0]
    assert diff["key"] == 1

    diff_cols = {d["column"]: d for d in diff["differences"]}
    assert "status" in diff_cols
    assert diff_cols["status"]["source_value"] == "ACTIVE"
    assert diff_cols["status"]["target_value"] == "SUSPENDED"
    assert "amount" in diff_cols
    assert diff_cols["amount"]["source_value"] == 500.00
    assert diff_cols["amount"]["target_value"] == 550.00

    # Cleanup
    Database.execute_non_query("DROP TABLE t5_src;")
    Database.execute_non_query("DROP TABLE t5_tgt;")


# =====================================================================
# SCENARIO 6: Different Data Types & Schema Drift (Mode 1)
# =====================================================================
def test_06_schema_and_datatype_drift_detection():
    """Verifies that schema structural differences and column drifts are detected."""
    Database.execute_non_query("DROP TABLE IF EXISTS t6_src;")
    Database.execute_non_query("DROP TABLE IF EXISTS t6_tgt;")
    Database.execute_non_query(
        "CREATE TABLE t6_src (id INTEGER PRIMARY KEY, code TEXT, rating INTEGER, extra_col TEXT);"
    )
    Database.execute_non_query(
        "CREATE TABLE t6_tgt (id INTEGER PRIMARY KEY, code TEXT, rating REAL);"
    )

    Database.execute_non_query("INSERT INTO t6_src VALUES (1, 'A', 5, 'info');")
    Database.execute_non_query("INSERT INTO t6_tgt VALUES (1, 'A', 5.0);")

    report = PrimaryReplicaEngine.run_audit(
        source_table="t6_src",
        target_table="t6_tgt",
        primary_key="id"
    )

    drift = report["schema_drift"]
    assert drift["has_drift"] is True
    # Column extra_col exists in source but is missing in replica
    assert "extra_col" in drift["missing_columns_in_target"]

    # Cleanup
    Database.execute_non_query("DROP TABLE t6_src;")
    Database.execute_non_query("DROP TABLE t6_tgt;")


# =====================================================================
# SCENARIO 7: Null Values Validation
# =====================================================================
def test_07_null_values_validation():
    """Verifies that NULL values are compared correctly without exceptions or false matches."""
    assert normalize_value(None) is None
    assert values_are_equal(None, None) is True
    assert values_are_equal(None, "") is False
    assert values_are_equal(None, 0) is False

    Database.execute_non_query("DROP TABLE IF EXISTS t7_src;")
    Database.execute_non_query("DROP TABLE IF EXISTS t7_tgt;")
    Database.execute_non_query("CREATE TABLE t7_src (id INTEGER PRIMARY KEY, remarks TEXT);")
    Database.execute_non_query("CREATE TABLE t7_tgt (id INTEGER PRIMARY KEY, remarks TEXT);")

    # Row 1: Both NULL -> should match
    Database.execute_non_query("INSERT INTO t7_src VALUES (1, NULL);")
    Database.execute_non_query("INSERT INTO t7_tgt VALUES (1, NULL);")

    # Row 2: NULL vs non-null string -> should mismatch
    Database.execute_non_query("INSERT INTO t7_src VALUES (2, NULL);")
    Database.execute_non_query("INSERT INTO t7_tgt VALUES (2, 'None');")

    report = PrimaryReplicaEngine.run_audit(
        source_table="t7_src",
        target_table="t7_tgt",
        primary_key="id"
    )

    assert report["summary"]["matching_count"] == 1  # Row 1 matched
    assert report["summary"]["mismatch_count"] == 1  # Row 2 mismatched
    assert report["discrepancies"]["mismatched"][0]["key"] == 2

    # Cleanup
    Database.execute_non_query("DROP TABLE t7_src;")
    Database.execute_non_query("DROP TABLE t7_tgt;")


# =====================================================================
# SCENARIO 8: Invalid Database Connection Handling
# =====================================================================
def test_08_invalid_database_connection_handling():
    """Verifies graceful error handling for invalid or unreachable database connections."""
    # 1. Invalid SQLite file in a non-existent drive/directory
    res_sqlite = ConnectionManager.test_connection(
        db_type="sqlite",
        file_path="Z:\\non_existent_folder\\invalid_database_file.db"
    )
    assert res_sqlite["success"] is False
    assert "error" in res_sqlite or "failed" in res_sqlite["message"].lower()

    # 2. Unreachable MySQL endpoint
    res_mysql = ConnectionManager.test_connection(
        db_type="mysql",
        host="127.0.0.1",
        port=49151,  # Unused high port
        username="root",
        password="bad_password",
        database_name="nonexistent_db"
    )
    assert res_mysql["success"] is False
    assert "error" in res_mysql or "failed" in res_mysql["message"].lower()

    # 3. PostgreSQL driver missing or unreachable
    res_pg = ConnectionManager.test_connection(
        db_type="postgresql",
        host="127.0.0.1",
        port=5432,
        username="postgres",
        password="secret",
        database_name="postgres"
    )
    assert res_pg["success"] is False
    assert "psycopg2" in res_pg["message"].lower() or "failed" in res_pg["message"].lower() or "error" in res_pg


# =====================================================================
# SCENARIO 9: Missing Foreign Key References Across Databases (Mode 2)
# =====================================================================
def test_09_cross_database_missing_foreign_keys():
    """Verifies detection of cross-database referential integrity violations."""
    report = CrossDatabaseEngine.run_audit()

    violations = report["violations"]
    ref_violations = [v for v in violations if v.get("category") == "referential"]
    assert len(ref_violations) >= 2

    # 1. Broken customer foreign key: ORD-203 references non-existent customer CUST-999
    broken_cust = [v for v in ref_violations if v.get("record_id") == "ORD-203"]
    assert len(broken_cust) == 1
    assert "CUST-999" in str(broken_cust[0].get("details", {}))

    # 2. Broken product foreign key: ITM-307 references non-existent product PROD-999
    broken_prod = [v for v in ref_violations if v.get("record_id") == "ITM-307"]
    assert len(broken_prod) == 1
    assert "PROD-999" in str(broken_prod[0].get("details", {}))


# =====================================================================
# SCENARIO 10: Order & Payment Amount Mismatches (Mode 2)
# =====================================================================
def test_10_order_payment_amount_mismatches():
    """Verifies financial amount reconciliation and workflow state validation."""
    report = CrossDatabaseEngine.run_audit()

    fin_violations = [v for v in report["violations"] if v.get("category") == "financial"]
    assert len(fin_violations) >= 1

    # ORD-204 total is $350.00 but payment PAY-504 is $300.00 (discrepancy of $50.00)
    mismatch_204 = [v for v in fin_violations if v.get("record_id") == "ORD-204"]
    assert len(mismatch_204) == 1
    details = mismatch_204[0]["details"]
    assert float(details["discrepancy"]) == pytest.approx(50.00, rel=1e-2)

    # Workflow state consistency: ORD-205 is COMPLETED but payment PAY-505 is FAILED
    workflow_violations = [v for v in report["violations"] if v.get("category") == "workflow"]
    assert len(workflow_violations) >= 1
    mismatch_205 = [v for v in workflow_violations if v.get("record_id") == "ORD-205"]
    assert len(mismatch_205) == 1

    # Legitimate pending state: ORD-202 is PENDING with payment PENDING.
    # Must NOT be flagged as an error since business rules permit pending states!
    assert not any(v.get("record_id") == "ORD-202" for v in report["violations"])


# =====================================================================
# SCENARIO 11: Inventory Consistency & Deficit Checks (Mode 2)
# =====================================================================
def test_11_inventory_consistency_checks():
    """Verifies that inventory ledger deficits and over-allocation anomalies are detected."""
    report = CrossDatabaseEngine.run_audit()

    inv_violations = [v for v in report["violations"] if v.get("category") == "inventory"]
    assert len(inv_violations) >= 1

    # PROD-02 has catalog stock 50, but available (30) + reserved (10) = 40 (Deficit of 10 units)
    deficit_02 = [v for v in inv_violations if v.get("record_id") == "PROD-02"]
    assert len(deficit_02) == 1
    assert deficit_02[0]["details"]["deficit"] == 10


# =====================================================================
# SCENARIO 12: Audit History, Granular Discrepancies & Alert Persistence
# =====================================================================
def test_12_audit_history_discrepancy_and_alert_persistence(client):
    """Verifies persistent storage of audits, granular discrepancies, alerts, and report APIs."""
    # 1. Trigger Mode 1 audit via API
    res1 = client.post(
        "/api/reconciliation/primary-replica",
        json={
            "source_table": "primary_ledger",
            "target_table": "replica_ledger",
            "primary_key": "txn_id"
        }
    )
    assert res1.status_code == 200
    data1 = res1.get_json()
    assert data1["status"] == "success"
    audit_id1 = data1["report"]["audit_id"]
    assert audit_id1 is not None

    # 2. Trigger Mode 2 audit via API
    res2 = client.post("/api/reconciliation/cross-database", json={})
    assert res2.status_code == 200
    data2 = res2.get_json()
    assert data2["status"] == "success"
    audit_id2 = data2["report"]["audit_id"]
    assert audit_id2 is not None

    # 3. Retrieve audit details via /api/audits/<id>
    res_audit = client.get(f"/api/audits/{audit_id1}")
    assert res_audit.status_code == 200
    res_data = res_audit.get_json()
    audit_data = res_data.get("audit") or res_data.get("data", {}).get("audit")
    assert audit_data["id"] == audit_id1
    discrepancies = res_data.get("discrepancies") or res_data.get("data", {}).get("discrepancies")
    assert len(discrepancies) > 0

    first_disc = discrepancies[0]
    disc_id = first_disc["id"]

    # 4. Update discrepancy status via API
    res_disc_update = client.post(
        f"/api/discrepancies/{disc_id}/status",
        json={"status": "RESOLVED"}
    )
    assert res_disc_update.status_code == 200

    # 5. Retrieve alerts and acknowledge one
    res_alerts = client.get("/api/alerts")
    assert res_alerts.status_code == 200
    alerts = res_alerts.get_json()["alerts"]
    assert len(alerts) > 0
    alert_id = alerts[0]["id"]

    res_alert_ack = client.post(
        f"/api/alerts/{alert_id}/status",
        json={"status": "ACKNOWLEDGED"}
    )
    assert res_alert_ack.status_code == 200

    # 6. Verify aggregated report summary API
    res_summary = client.get("/api/reports/summary")
    assert res_summary.status_code == 200
    report_summary = res_summary.get_json()["report"]
    assert report_summary["has_audit"] is True
    assert "consistency_score" in report_summary

    # 7. Verify CSV Export API
    res_csv = client.post("/api/reports/export/csv", json={"audit_id": audit_id1})
    assert res_csv.status_code == 200
    assert res_csv.content_type.startswith("text/csv")
    assert b"Discrepancy_ID,Type,Severity,Table_Name,Record_ID,Status,Details" in res_csv.data


# =====================================================================
# SCENARIO 13: Smart Anomaly Explainer Diagnostics
# =====================================================================
def test_13_smart_anomaly_explainer_diagnostics(client):
    """Verifies rule-based diagnostic analysis and read-only investigation SQL generation."""
    # 1. Missing Record Anomaly
    exp_missing = AnomalyExplainer.explain(
        {"discrepancy_type": "MISSING", "table_name": "replica_ledger", "record_id": "TXN-1011"},
        {"source_table": "primary_ledger", "target_table": "replica_ledger", "primary_key": "txn_id"}
    )
    assert "TXN-1011" in exp_missing["what_happened"]
    assert "replication" in exp_missing["why_it_happened"].lower()
    assert len(exp_missing["investigation_steps"]) >= 3
    assert "SELECT" in exp_missing["suggested_sql"]
    assert "DELETE" not in exp_missing["suggested_sql"]
    assert "INSERT" not in exp_missing["suggested_sql"]

    # 2. Financial Amount Mismatch Anomaly
    exp_fin = AnomalyExplainer.explain(
        {
            "category": "financial",
            "rule_code": "RULE_FIN_ORDER_PAYMENT_MATCH",
            "table_name": "ec_payments",
            "record_id": "ORD-204",
            "details": {"expected_order_amount": 350.0, "actual_paid_amount": 300.0, "delta": 50.0}
        }
    )
    assert "350" in exp_fin["what_happened"] and "300" in exp_fin["what_happened"]
    assert "50" in exp_fin["what_happened"]
    assert "gateway" in exp_fin["why_it_happened"].lower()
    assert "SELECT" in exp_fin["suggested_sql"]

    # 3. Cross-Database Broken Foreign Key
    exp_fk = AnomalyExplainer.explain(
        {
            "category": "referential",
            "rule_code": "RULE_FK_ORDERS_CUSTOMER",
            "table_name": "ec_orders",
            "record_id": "ORD-203",
            "details": {"referenced_id": "CUST-999", "target_entity": "customer database"}
        }
    )
    assert "CUST-999" in exp_fk["what_happened"]
    assert "microservice" in exp_fk["why_it_happened"].lower()
    assert "SELECT" in exp_fk["suggested_sql"]

    # 4. API Endpoints Test
    res_api = client.post(
        "/api/discrepancies/explain",
        json={
            "discrepancy": {
                "discrepancy_type": "VALUE_MISMATCH",
                "table_name": "replica_ledger",
                "record_id": "TXN-1007",
                "differences": [{"column": "amount", "source_value": 1250.0, "target_value": 950.0}]
            },
            "context": {"source_table": "primary_ledger", "target_table": "replica_ledger", "primary_key": "txn_id"}
        }
    )
    assert res_api.status_code == 200
    res_json = res_api.get_json()
    assert res_json["status"] == "success"
    assert "explanation" in res_json
    assert "TXN-1007" in res_json["explanation"]["what_happened"]
    assert "SELECT" in res_json["explanation"]["suggested_sql"]

