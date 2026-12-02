"""
Comprehensive Automated Test Suite for the 6 New ChainGuard Modules:
1. Advanced Report Generator (filters, consistency & quality reports, CSV & PDF binary downloads)
2. Schema Evolution Tracker (snapshots, added/removed tables & columns, type/constraint changes, read-only guarantee)
3. Database Backup & Restore (backup creation, download, validation, pre-restore preservation, explicit confirmation guard)
4. Smart Alert Center (alerts for connection fail, drift, quality, schema change, backup fail; read/resolve; filters)
5. Query Performance Monitor (timing logs, configurable slow threshold, DB sizes, secret sanitization, safe SQL guard)
6. Database Dependency Mapper (PK/FK inspection, 1:1, 1:N, M:N detection, tables without FKs)
"""

import os
import sqlite3
import tempfile
from pathlib import Path
import pytest

from app import app
from database import Database
from models import ConnectionModel
from services import (
    AdvancedReportGenerator,
    SchemaEvolutionTracker,
    BackupRestoreManager,
    SmartAlertCenter,
    QueryPerformanceMonitor,
    DatabaseDependencyMapper,
)
from scripts.create_sample_databases import main as reset_sample_databases


@pytest.fixture(scope="module")
def client():
    Database.init_schema()
    reset_sample_databases()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


@pytest.fixture
def temp_sqlite_connection(tmp_path):
    """Creates an isolated temporary SQLite database and registers it in system_connections."""
    db_file = tmp_path / "test_feature_target.db"
    conn = sqlite3.connect(str(db_file))
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE parent_users (
            user_id INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE
        );
        """
    )
    cur.execute(
        """
        CREATE TABLE user_profiles (
            profile_id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL UNIQUE,
            bio TEXT,
            FOREIGN KEY (user_id) REFERENCES parent_users(user_id)
        );
        """
    )
    cur.execute(
        """
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            FOREIGN KEY (user_id) REFERENCES parent_users(user_id)
        );
        """
    )
    cur.execute(
        """
        CREATE TABLE tags (
            tag_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL
        );
        """
    )
    cur.execute(
        """
        CREATE TABLE order_tags (
            order_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY (order_id, tag_id),
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (tag_id) REFERENCES tags(tag_id)
        );
        """
    )
    cur.execute(
        """
        CREATE TABLE standalone_notes (
            note_id INTEGER PRIMARY KEY,
            content TEXT
        );
        """
    )
    cur.execute("INSERT INTO parent_users VALUES (1, 'alice');")
    cur.execute("INSERT INTO orders VALUES (10, 1, 99.50);")
    conn.commit()
    conn.close()

    conn_id = ConnectionModel.create({
        "name": "Temp Test SQLite Node",
        "db_type": "sqlite",
        "database_name": "test_feature_target.db",
        "file_path": str(db_file),
    })
    yield conn_id, db_file
    ConnectionModel.delete(conn_id)


# =====================================================================
# 0. NAVIGATION & UI PRESENCE
# =====================================================================
def test_navigation_links_and_views_present(client):
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.data.decode("utf-8")
    # Existing 5 views must remain untouched
    for view_id in ["view-dashboard", "view-connections", "view-consistency", "view-quality", "view-reports"]:
        assert view_id in html
    # All 6 new views must be present with navigation
    for new_view in [
        "view-advanced-reports",
        "view-schema-tracker",
        "view-backup-restore",
        "view-alerts",
        "view-performance",
        "view-dependencies",
    ]:
        assert f'data-view="{new_view}"' in html
        assert f'id="{new_view}"' in html


# =====================================================================
# 1. ADVANCED REPORT GENERATOR
# =====================================================================
def test_advanced_report_generator_filters_and_exports(client):
    conns = ConnectionModel.list_all()
    src = next(c for c in conns if "Bank Primary" in c["name"])
    tgt = next(c for c in conns if "Bank Replica" in c["name"])
    tx = next(c for c in conns if "Transactions" in c["name"])

    # Generate one consistency audit and one data quality audit
    r1 = client.post("/api/monitor/check", json={
        "source_conn_id": src["id"],
        "target_conn_id": tgt["id"],
        "table_name": "accounts",
        "primary_key": "account_id",
    })
    assert r1.status_code == 200
    cons_audit_id = r1.get_json()["report"]["audit_id"]

    r2 = client.post("/api/quality/check", json={
        "conn_id": tx["id"],
        "table_name": "incoming_transactions",
        "primary_key": "txn_ref",
    })
    assert r2.status_code == 200
    qual_audit_id = r2.get_json()["report"]["audit_id"]

    # Filter by report_type=data_quality
    res_q = client.get("/api/reports/advanced?report_type=data_quality")
    assert res_q.status_code == 200
    q_data = res_q.get_json()
    assert q_data["status"] == "success"
    assert all(r["report_type"] == "data_quality" for r in q_data["reports"])
    assert any(r["audit_id"] == qual_audit_id for r in q_data["reports"])

    # Filter by report_type=consistency & database
    res_c = client.get("/api/reports/advanced?report_type=consistency&database=Bank%20Primary")
    assert res_c.status_code == 200
    c_data = res_c.get_json()
    assert any(r["audit_id"] == cons_audit_id for r in c_data["reports"])

    # Single report detail includes issues & source/target metadata
    detail_resp = client.get(f"/api/reports/advanced/{cons_audit_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.get_json()["report"]
    assert "Bank Primary" in detail["source_database"]
    assert "Bank Replica" in detail["target_database"]
    assert detail["issues_count"] > 0

    # Downloadable CSV
    csv_resp = client.get(f"/api/reports/advanced/export/csv?audit_id={cons_audit_id}")
    assert csv_resp.status_code == 200
    assert csv_resp.mimetype == "text/csv"
    assert b"ChainGuard Advanced Monitoring Report" in csv_resp.data

    # Downloadable real binary PDF (starts with %PDF-)
    pdf_resp = client.get(f"/api/reports/advanced/export/pdf?audit_id={cons_audit_id}")
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == "application/pdf"
    assert pdf_resp.data.startswith(b"%PDF-")

    # Filtered PDF download
    pdf_filtered = client.get("/api/reports/advanced/export/pdf?report_type=data_quality")
    assert pdf_filtered.status_code == 200
    assert pdf_filtered.mimetype == "application/pdf"
    assert pdf_filtered.data.startswith(b"%PDF-")


# =====================================================================
# 2. SCHEMA EVOLUTION TRACKER
# =====================================================================
def test_schema_evolution_tracker_detects_all_changes(client, temp_sqlite_connection):
    conn_id, db_file = temp_sqlite_connection

    # Baseline snapshot
    s1 = client.post("/api/schema-tracker/snapshot", json={"connection_id": conn_id, "label": "v1"})
    assert s1.status_code == 201
    snap1 = s1.get_json()["snapshot"]
    assert snap1["is_baseline"] is True
    assert snap1["table_count"] == 6

    # Mutate temp database schema: add table, remove table, add column, remove column, change type & constraint
    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE audit_log (id INTEGER PRIMARY KEY, msg TEXT NOT NULL);")
    conn.execute("DROP TABLE standalone_notes;")
    conn.execute("ALTER TABLE tags ADD COLUMN color TEXT DEFAULT 'blue';")
    conn.execute("DROP TABLE user_profiles;")
    conn.execute(
        """
        CREATE TABLE user_profiles (
            profile_id INTEGER PRIMARY KEY,
            user_id TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES parent_users(user_id)
        );
        """
    )
    conn.commit()
    conn.close()

    # Second snapshot detects evolution and generates alert
    s2 = client.post("/api/schema-tracker/snapshot", json={"connection_id": conn_id, "label": "v2"})
    assert s2.status_code == 201
    snap2 = s2.get_json()["snapshot"]
    assert snap2["changes_detected"] >= 5

    change_types = {c["change_type"] for c in snap2["changes"]}
    assert "TABLE_ADDED" in change_types
    assert "TABLE_REMOVED" in change_types
    assert "COLUMN_ADDED" in change_types
    assert "COLUMN_REMOVED" in change_types
    assert "COLUMN_TYPE_CHANGED" in change_types
    assert "COLUMN_CONSTRAINT_CHANGED" in change_types

    # Compare snapshot pair via API
    cmp_resp = client.get(
        f"/api/schema-tracker/compare?connection_id={conn_id}&prev_id={snap1['snapshot_id']}&curr_id={snap2['snapshot_id']}"
    )
    assert cmp_resp.status_code == 200
    assert len(cmp_resp.get_json()["comparison"]["changes"]) == snap2["changes_detected"]

    # Schema alerts should exist
    alerts_resp = client.get("/api/alerts?alert_type=SCHEMA_CHANGE_DETECTED")
    assert alerts_resp.status_code == 200
    assert len(alerts_resp.get_json()["alerts"]) >= 1


# =====================================================================
# 3. DATABASE BACKUP & RESTORE
# =====================================================================
def test_backup_and_restore_lifecycle_and_safety(client, temp_sqlite_connection):
    conn_id, db_file = temp_sqlite_connection

    # 1. Create backup
    b_resp = client.post("/api/backups/create", json={"connection_id": conn_id, "notes": "Baseline test backup"})
    assert b_resp.status_code == 201
    backup = b_resp.get_json()["backup"]
    backup_id = backup["id"]
    assert os.path.exists(backup["backup_file_path"])

    # 2. Download backup
    dl_resp = client.get(f"/api/backups/{backup_id}/download")
    assert dl_resp.status_code == 200
    assert dl_resp.data.startswith(b"SQLite format 3\x00")

    # 3. Validate backup
    val_resp = client.post(f"/api/backups/{backup_id}/validate")
    assert val_resp.status_code == 200
    assert val_resp.get_json()["validation"]["valid"] is True

    # 4. Modify target database after backup
    conn = sqlite3.connect(str(db_file))
    conn.execute("INSERT INTO parent_users VALUES (999, 'mutated_user');")
    conn.commit()
    conn.close()

    # 5. Restore WITHOUT confirm=True must be rejected!
    no_confirm_resp = client.post(f"/api/backups/{backup_id}/restore", json={"confirm": False})
    assert no_confirm_resp.status_code == 400

    # Verify mutated_user is STILL there (not overwritten)
    conn = sqlite3.connect(str(db_file))
    users = [r[0] for r in conn.execute("SELECT username FROM parent_users;").fetchall()]
    conn.close()
    assert "mutated_user" in users

    # 6. Restore WITH explicit confirm=True
    rest_resp = client.post(f"/api/backups/{backup_id}/restore", json={"confirm": True})
    assert rest_resp.status_code == 200
    rest_data = rest_resp.get_json()["result"]
    assert rest_data["restored"] is True
    assert rest_data["pre_restore_backup"] is not None
    assert os.path.exists(rest_data["pre_restore_backup"]["backup_file_path"])

    # Verify target DB was restored to baseline (no mutated_user)
    conn = sqlite3.connect(str(db_file))
    users_after = [r[0] for r in conn.execute("SELECT username FROM parent_users;").fetchall()]
    conn.close()
    assert "mutated_user" not in users_after
    assert "alice" in users_after

    # 7. Backup of missing file fails gracefully and generates BACKUP_FAILED alert
    missing_conn_id = ConnectionModel.create({
        "name": "Missing File DB",
        "db_type": "sqlite",
        "database_name": "missing.db",
        "file_path": str(db_file.parent / "does_not_exist_12345.db"),
    })
    try:
        fail_resp = client.post("/api/backups/create", json={"connection_id": missing_conn_id})
        assert fail_resp.status_code == 404
        alerts = client.get("/api/alerts?alert_type=BACKUP_FAILED").get_json()["alerts"]
        assert len(alerts) >= 1
    finally:
        ConnectionModel.delete(missing_conn_id)


# =====================================================================
# 4. SMART ALERT CENTER
# =====================================================================
def test_smart_alert_center_filters_and_status_updates(client):
    # Connection test failure raises CONNECTION_FAILED alert
    fail_conn = client.post("/api/connections/test", json={
        "db_type": "sqlite",
        "database_name": "nonexistent.db",
        "file_path": "Z:\\missing_dir_xyz\\nonexistent.db",
    })
    assert fail_conn.status_code == 200
    assert fail_conn.get_json()["status"] == "failed"

    resp = client.get("/api/alerts?severity=CRITICAL&alert_type=CONNECTION_FAILED")
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data["alerts"]) >= 1
    alert_id = data["alerts"][0]["id"]

    # Mark READ
    r_read = client.post(f"/api/alerts/{alert_id}/status", json={"status": "READ"})
    assert r_read.status_code == 200
    assert r_read.get_json()["alert"]["is_read"] == 1

    # Mark RESOLVED
    r_res = client.post(f"/api/alerts/{alert_id}/status", json={"status": "RESOLVED"})
    assert r_res.status_code == 200
    assert r_res.get_json()["status_updated"] == "RESOLVED"


# =====================================================================
# 5. QUERY PERFORMANCE MONITOR
# =====================================================================
def test_query_performance_monitor_and_safe_sql_guard(client):
    # Threshold update
    t_resp = client.post("/api/performance/threshold", json={"threshold_ms": 25.0})
    assert t_resp.status_code == 200
    assert t_resp.get_json()["threshold_ms"] == 25.0

    # Metrics & DB sizes
    m_resp = client.get("/api/performance/metrics")
    assert m_resp.status_code == 200
    m_data = m_resp.get_json()
    assert m_data["threshold_ms"] == 25.0
    assert len(m_data["database_sizes"]) >= 3
    assert m_data["stats"]["total_queries"] >= 1

    conns = ConnectionModel.list_all()
    primary_id = next(c["id"] for c in conns if "Bank Primary" in c["name"])

    # Safe SELECT query succeeds and logs duration
    ok_q = client.post("/api/performance/run-query", json={
        "connection_id": primary_id,
        "sql": "SELECT customer_id, full_name FROM customers LIMIT 5;",
    })
    assert ok_q.status_code == 200
    res_q = ok_q.get_json()["result"]
    assert res_q["row_count"] == 5
    assert res_q["execution_time_ms"] >= 0

    # Arbitrary write/DDL/multi-statement SQL MUST be blocked
    for bad_sql in [
        "DROP TABLE customers;",
        "DELETE FROM customers;",
        "INSERT INTO customers VALUES ('X','X','X','X','VERIFIED','2026');",
        "SELECT * FROM customers; DROP TABLE accounts;",
        "PRAGMA writable_schema = ON;",
    ]:
        bad_resp = client.post("/api/performance/run-query", json={
            "connection_id": primary_id,
            "sql": bad_sql,
        })
        assert bad_resp.status_code == 400

    # Restore default threshold (50 ms)
    client.post("/api/performance/threshold", json={"threshold_ms": 50.0})


# =====================================================================
# 6. DATABASE DEPENDENCY MAPPER
# =====================================================================
def test_database_dependency_mapper_relationships_and_no_fk_handling(client, temp_sqlite_connection):
    conn_id, _ = temp_sqlite_connection
    conns = ConnectionModel.list_all()
    primary_id = next(c["id"] for c in conns if "Bank Primary" in c["name"])
    replica_id = next(c["id"] for c in conns if "Bank Replica" in c["name"])

    # 1. Bank Primary has 1:N FKs (accounts -> customers, transactions -> accounts) + standalone employees
    p_resp = client.get(f"/api/dependencies?connection_id={primary_id}")
    assert p_resp.status_code == 200
    p_graph = p_resp.get_json()["graph"]
    assert p_graph["has_foreign_keys"] is True
    assert p_graph["relationship_count"] == 2
    assert "employees" in p_graph["standalone_tables"]
    assert all(e["cardinality"] == "1:N" for e in p_graph["edges"])

    # 2. Bank Replica has NO foreign keys -> must handle cleanly without errors
    r_resp = client.get(f"/api/dependencies?connection_id={replica_id}")
    assert r_resp.status_code == 200
    r_graph = r_resp.get_json()["graph"]
    assert r_graph["has_foreign_keys"] is False
    assert r_graph["relationship_count"] == 0
    assert r_graph["table_count"] == 4

    # 3. Temp DB verifies 1:1 (user_profiles -> parent_users), 1:N (orders -> parent_users), M:N (orders <-> tags via order_tags)
    t_resp = client.get(f"/api/dependencies?connection_id={conn_id}")
    assert t_resp.status_code == 200
    t_graph = t_resp.get_json()["graph"]
    card_by_table = {(e["from_table"], e["to_table"]): e["cardinality"] for e in t_graph["edges"]}
    assert card_by_table[("user_profiles", "parent_users")] == "1:1"
    assert card_by_table[("orders", "parent_users")] == "1:N"
    assert t_graph["many_to_many_count"] >= 1
    assert t_graph["many_to_many"][0]["junction_table"] == "order_tags"
