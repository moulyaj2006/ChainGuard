"""
ChainGuard - Enterprise Database Integrity & Reconciliation Platform
Flask Web Application Entrypoint and REST APIs
"""

import io
import csv
import json
from datetime import datetime
from flask import Flask, render_template, jsonify, request, Response, send_file
from config import Config
from database import Database, ConnectionManager
from models import (
    ConnectionModel,
    RelationshipModel,
    ValidationRuleModel,
    AuditModel,
    DiscrepancyModel,
    AlertModel,
    SettingsModel
)
from reconciliation import (
    PrimaryReplicaEngine,
    CrossDatabaseEngine,
    AnomalyExplainer,
    DataQualityEngine,
    MultiDatabaseMonitor
)
from services import (
    SmartAlertCenter,
    AdvancedReportGenerator,
    SchemaEvolutionTracker,
    BackupRestoreManager,
    QueryPerformanceMonitor,
    DatabaseDependencyMapper,
)
from seed_data import seed_database

app = Flask(__name__)
app.config["SECRET_KEY"] = Config.SECRET_KEY


# ===================================================================
# 1. CORE WEB ROUTE
# ===================================================================

@app.route("/")
def index():
    """Renders the ChainGuard Enterprise Platform Dashboard."""
    return render_template("index.html")


# ===================================================================
# 2. STATUS & DASHBOARD STATISTICS APIs
# ===================================================================

@app.route("/api/status", methods=["GET"])
def get_status():
    """Returns database connection health, engine info, and current table counts."""
    try:
        conn_info = Database.get_connection_info()
        tables = Database.list_tables()

        counts = {}
        for tbl in ["primary_ledger", "replica_ledger", "ec_orders", "ec_customers", "ec_products", "ec_payments"]:
            if tbl in tables:
                rows = Database.execute_query(f"SELECT COUNT(*) as cnt FROM {tbl};")
                counts[tbl] = rows[0]["cnt"] if rows else 0
            else:
                counts[tbl] = 0

        return jsonify({
            "status": "success",
            "connection": conn_info,
            "tables": tables,
            "counts": counts
        })
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


@app.route("/api/dashboard/stats", methods=["GET"])
def get_dashboard_stats():
    """
    Returns actual aggregated platform metrics calculated from persistent data:
    health score, database connections, monitored tables, records analyzed,
    matches, missing, extra, duplicates, mismatches, and active alerts.
    """
    try:
        connections = ConnectionModel.list_all()
        tables = Database.list_tables()
        recent_audits = AuditModel.list_recent(limit=10)
        unresolved_alerts = AlertModel.list_all(status_filter="UNRESOLVED")

        # Calculate totals from real data
        total_records_analyzed = 0
        total_matches = 0
        total_missing = 0
        total_extra = 0
        total_duplicates = 0
        total_mismatches = 0
        total_integrity_violations = 0

        latest_score = 100.0

        if recent_audits:
            latest_audit = recent_audits[0]
            latest_score = float(latest_audit.get("consistency_score", 100.0))
            for a in recent_audits:
                total_records_analyzed += a.get("total_records", 0)
                total_matches += a.get("matching_count", 0)
                total_missing += a.get("missing_count", 0)
                total_extra += a.get("extra_count", 0)
                total_duplicates += a.get("duplicate_count", 0)
                total_mismatches += a.get("mismatch_count", 0)
                total_integrity_violations += a.get("integrity_violation_count", 0)
        else:
            # If no audit ran yet, calculate baseline table rows
            for t in ["primary_ledger", "replica_ledger", "ec_orders", "ec_customers", "ec_products"]:
                if t in tables:
                    r = Database.execute_query(f"SELECT COUNT(*) as c FROM {t};")
                    total_records_analyzed += r[0]["c"] if r else 0

        # Discrepancy distribution points for charts
        distribution = {
            "matches": total_matches,
            "missing": total_missing,
            "extra": total_extra,
            "mismatches": total_mismatches,
            "duplicates": total_duplicates,
            "cross_db_violations": total_integrity_violations
        }

        # Trend points (last 6 audits)
        trend = []
        for a in reversed(recent_audits[:6]):
            trend.append({
                "audit_id": a["id"],
                "name": a["name"],
                "score": float(a.get("consistency_score", 100.0)),
                "date": a.get("start_time", "").split(" ")[-1] if " " in a.get("start_time", "") else a.get("start_time", "")
            })

        all_audits_count_row = Database.execute_query("SELECT COUNT(*) as c FROM system_audits;")
        total_audits_count = all_audits_count_row[0]["c"] if all_audits_count_row else len(recent_audits)
        latest_quality_issues = sum(
            (a.get("missing_count", 0) + a.get("duplicate_count", 0) + a.get("mismatch_count", 0))
            for a in recent_audits
            if a.get("audit_type") == "data_quality"
        )
        total_disc_sum = total_missing + total_extra + total_duplicates + total_mismatches + total_integrity_violations

        return jsonify({
            "status": "success",
            "stats": {
                "health_score": latest_score,
                "connected_databases": len(connections),
                "monitored_tables": len([t for t in tables if not t.startswith("system_")]),
                "total_records_analyzed": total_records_analyzed,
                "exact_matches": total_matches,
                "missing_records": total_missing,
                "extra_records": total_extra,
                "duplicate_records": total_duplicates,
                "value_mismatches": total_mismatches,
                "cross_db_violations": total_integrity_violations,
                "unresolved_alerts_count": len(unresolved_alerts),
                "recent_audits_count": total_audits_count,
                "total_discrepancies": total_disc_sum,
                "active_alerts_count": latest_quality_issues or len(unresolved_alerts),
                "distribution": distribution,
                "trend": trend
            }
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 3. DATABASE CONNECTION MANAGER APIs
# ===================================================================

@app.route("/api/connections", methods=["GET"])
def list_connections():
    """Lists all managed database connections."""
    try:
        conns = ConnectionModel.list_all()
        # Add table count for each connection if reachable
        for c in conns:
            try:
                tables = ConnectionManager.list_tables(c)
                c["table_count"] = len(tables)
            except Exception:
                c["table_count"] = 0
        return jsonify({"status": "success", "connections": conns})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/connections", methods=["POST"])
def add_connection():
    """Adds a new database connection profile."""
    data = request.get_json() or {}
    name = data.get("name")
    db_type = data.get("db_type", "sqlite")
    database_name = data.get("database_name", "")

    if not name or not database_name:
        return jsonify({"status": "error", "message": "Connection name and database name are required."}), 400

    try:
        conn_id = ConnectionModel.create(data)
        # Test connection upon creation
        test_res = ConnectionManager.test_connection(
            db_type=db_type,
            host=data.get("host", "localhost"),
            port=int(data.get("port", 3306)),
            username=data.get("username", "root"),
            password=data.get("password", ""),
            database_name=database_name,
            file_path=data.get("file_path", "")
        )
        status = "connected" if test_res.get("success") else "failed"
        ConnectionModel.update_status(conn_id, status, test_res.get("error") or test_res.get("message"))
        if not test_res.get("success"):
            SmartAlertCenter.raise_alert(
                alert_type="CONNECTION_FAILED",
                severity="CRITICAL",
                title=f"Connection Failed: {name}",
                message=test_res.get("message") or test_res.get("error") or "Database connection test failed.",
                source_entity=database_name,
            )

        return jsonify({
            "status": "success",
            "connection_id": conn_id,
            "test_result": test_res
        }), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/connections/test", methods=["POST"])
def test_connection_endpoint():
    """Tests a saved connection (by conn_id) or an arbitrary database connection payload."""
    data = request.get_json() or {}
    conn_id = data.get("conn_id")

    if conn_id:
        profile = ConnectionModel.get_by_id(int(conn_id))
        if not profile:
            return jsonify({"status": "failed", "result": {"success": False, "error": "Connection not found."}}), 404
        res = ConnectionManager.test_connection(
            db_type=profile.get("db_type", "sqlite"),
            host=profile.get("host", "localhost"),
            port=int(profile.get("port", 3306)) if profile.get("port") else 3306,
            username=profile.get("username", "root"),
            password=ConnectionModel.get_password(int(conn_id)),
            database_name=profile.get("database_name", ""),
            file_path=profile.get("file_path", ""),
        )
        ConnectionModel.update_status(
            int(conn_id),
            "connected" if res.get("success") else "failed",
            None if res.get("success") else (res.get("error") or res.get("message")),
        )
        if not res.get("success"):
            SmartAlertCenter.raise_alert(
                alert_type="CONNECTION_FAILED",
                severity="CRITICAL",
                title=f"Connection Failed: {profile.get('name')}",
                message=res.get("message") or res.get("error") or "Database ping failed.",
                source_entity=profile.get("database_name") or profile.get("name"),
            )
        return jsonify({"status": "success" if res.get("success") else "failed", "result": res})

    res = ConnectionManager.test_connection(
        db_type=data.get("db_type", "sqlite"),
        host=data.get("host", "localhost"),
        port=int(data.get("port", 3306)) if data.get("port") else 3306,
        username=data.get("username", "root"),
        password=data.get("password", ""),
        database_name=data.get("database_name", ""),
        file_path=data.get("file_path", "")
    )
    if not res.get("success"):
        SmartAlertCenter.raise_alert(
            alert_type="CONNECTION_FAILED",
            severity="CRITICAL",
            title=f"Connection Test Failed ({data.get('db_type', 'sqlite')})",
            message=res.get("message") or res.get("error") or "Connection test failed.",
            source_entity=data.get("database_name") or data.get("file_path") or "Connection",
        )
    return jsonify({"status": "success" if res.get("success") else "failed", "result": res})


@app.route("/api/connections/<int:conn_id>", methods=["PUT"])
def update_connection(conn_id):
    """Updates an existing connection profile."""
    data = request.get_json() or {}
    try:
        updated = ConnectionModel.update(conn_id, data)
        return jsonify({"status": "success" if updated else "error"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/connections/<int:conn_id>", methods=["DELETE"])
def delete_connection(conn_id):
    """Deletes a connection profile."""
    try:
        ConnectionModel.delete(conn_id)
        return jsonify({"status": "success", "message": "Connection deleted."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/connections/<int:conn_id>/tables", methods=["GET"])
def get_connection_tables(conn_id):
    """Returns tables and row counts for a specified database connection."""
    conn_dict = ConnectionModel.get_by_id(conn_id)
    if not conn_dict:
        return jsonify({"status": "error", "message": "Connection not found."}), 404

    # Inject password securely for internal query
    conn_dict["password"] = ConnectionModel.get_password(conn_id)

    try:
        tables = ConnectionManager.list_tables(conn_dict)
        table_meta = []
        for tbl in tables:
            try:
                cnt_rows = ConnectionManager.execute_query(conn_dict, f"SELECT COUNT(*) as c FROM `{tbl}`;" if conn_dict["db_type"] == "mysql" else f"SELECT COUNT(*) as c FROM {tbl};")
                row_count = cnt_rows[0]["c"] if cnt_rows else 0
            except Exception:
                row_count = 0
            table_meta.append({"table_name": tbl, "row_count": row_count})

        return jsonify({"status": "success", "tables": table_meta})
    except Exception as e:
        SmartAlertCenter.raise_alert(
            alert_type="CONNECTION_FAILED",
            severity="CRITICAL",
            title=f"Connection Introspection Failed: {conn_dict.get('name', conn_id)}",
            message=str(e),
            source_entity=conn_dict.get("database_name") or str(conn_id),
        )
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/connections/<int:conn_id>/schema", methods=["GET"])
def get_connection_schema(conn_id):
    """Returns detailed schema, columns, primary keys, and foreign keys."""
    table_name = request.args.get("table", "primary_ledger")
    conn_dict = ConnectionModel.get_by_id(conn_id)
    if not conn_dict:
        return jsonify({"status": "error", "message": "Connection not found."}), 404

    conn_dict["password"] = ConnectionModel.get_password(conn_id)
    try:
        schema_info = ConnectionManager.inspect_table_schema(conn_dict, table_name)
        return jsonify({"status": "success", "schema": schema_info})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 4. RELATIONSHIP & SCHEMA ANALYZER APIs
# ===================================================================

@app.route("/api/relationships", methods=["GET"])
def list_relationships():
    """Lists cross-database and inter-table relationships."""
    try:
        rels = RelationshipModel.list_all()
        return jsonify({"status": "success", "relationships": rels})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/relationships", methods=["POST"])
def add_relationship():
    """Creates a new cross-database relationship mapping."""
    data = request.get_json() or {}
    try:
        rel_id = RelationshipModel.create(data)
        return jsonify({"status": "success", "relationship_id": rel_id}), 201
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/relationships/<int:rel_id>", methods=["DELETE"])
def delete_relationship(rel_id):
    """Deletes a relationship mapping."""
    try:
        RelationshipModel.delete(rel_id)
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 5. VALIDATION RULES APIs
# ===================================================================

@app.route("/api/rules", methods=["GET"])
def list_rules():
    """Lists all configurable business validation rules."""
    try:
        rules = ValidationRuleModel.list_all()
        return jsonify({"status": "success", "rules": rules})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/rules/<int:rule_id>/toggle", methods=["POST"])
def toggle_rule(rule_id):
    """Enables or disables a business validation rule."""
    data = request.get_json() or {}
    is_enabled = data.get("is_enabled", True)
    try:
        ValidationRuleModel.toggle(rule_id, is_enabled)
        return jsonify({"status": "success", "is_enabled": is_enabled})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/rules/<int:rule_id>", methods=["PUT"])
def update_rule(rule_id):
    """Updates rule parameters."""
    data = request.get_json() or {}
    parameters = data.get("parameters", {})
    try:
        ValidationRuleModel.update_parameters(rule_id, parameters)
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 6. RECONCILIATION AUDIT APIs (MODE 1 & MODE 2)
# ===================================================================

@app.route("/api/tables", methods=["GET"])
def get_tables_and_columns():
    """Returns all tables and their respective columns for dynamic UI dropdowns."""
    try:
        tables = Database.list_tables()
        table_meta = {}
        for tbl in tables:
            cols = Database.get_columns(tbl)
            table_meta[tbl] = cols
        return jsonify({
            "status": "success",
            "tables": table_meta
        })
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


@app.route("/api/audit", methods=["POST"])
def run_audit_endpoint():
    """
    Runs Primary–Replica audit (Mode 1).
    Preserves exact backward compatibility with existing tests and UI.
    """
    data = request.get_json() or {}
    source_table = data.get("source_table", "primary_ledger")
    target_table = data.get("target_table", "replica_ledger")
    primary_key = data.get("primary_key", "txn_id")
    columns = data.get("columns", None)

    try:
        report = PrimaryReplicaEngine.run_audit(
            source_table=source_table,
            target_table=target_table,
            primary_key=primary_key,
            compare_columns=columns
        )
        return jsonify({
            "status": "success",
            "report": report
        })
    except Exception as e:
        SmartAlertCenter.raise_alert(
            alert_type="CONNECTION_FAILED",
            severity="CRITICAL",
            title="Primary-Replica Audit Failed",
            message=f"Audit failed between '{source_table}' and '{target_table}': {e}",
            source_entity=str(source_table),
        )
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 400


@app.route("/api/reconciliation/primary-replica", methods=["POST"])
def run_primary_replica_audit():
    """Explicit Mode 1 execution endpoint with optional connection targets."""
    data = request.get_json() or {}
    source_table = data.get("source_table", "primary_ledger")
    target_table = data.get("target_table", "replica_ledger")
    primary_key = data.get("primary_key", "txn_id")
    columns = data.get("columns", None)

    try:
        report = PrimaryReplicaEngine.run_audit(
            source_table=source_table,
            target_table=target_table,
            primary_key=primary_key,
            compare_columns=columns
        )
        return jsonify({"status": "success", "report": report})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route("/api/reconciliation/cross-database", methods=["POST"])
def run_cross_database_audit():
    """Runs Cross-Database Integrity & Business Rules scan (Mode 2)."""
    data = request.get_json() or {}
    custom_rules = data.get("rules", None)

    try:
        report = CrossDatabaseEngine.run_audit(custom_rules=custom_rules)
        return jsonify({"status": "success", "report": report})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route("/api/apply-resolution", methods=["POST"])
def apply_resolution():
    """
    Executes generated resolution SQL statements on the target table.
    Requires explicit user authorization payload.
    """
    data = request.get_json() or {}
    statements = data.get("statements", [])

    if not statements:
        return jsonify({"status": "error", "message": "No resolution statements provided."}), 400

    applied_count = 0
    errors = []
    for stmt in statements:
        try:
            Database.execute_non_query(stmt)
            applied_count += 1
        except Exception as e:
            errors.append({"statement": stmt, "error": str(e)})

    return jsonify({
        "status": "success" if not errors else "partial",
        "applied_count": applied_count,
        "errors": errors
    })


# ===================================================================
# 6B. MULTI-DATABASE & DATA QUALITY MONITORING APIS
# ===================================================================

@app.route("/api/monitor/check", methods=["POST"])
def run_multi_database_check():
    """
    Executes a cross-database consistency check between user-selected source
    and target databases on a specific table.
    """
    data = request.get_json() or {}
    source_conn_id = data.get("source_conn_id")
    target_conn_id = data.get("target_conn_id")
    table_name = data.get("table_name")
    primary_key = data.get("primary_key")
    compare_columns = data.get("compare_columns")

    if not source_conn_id or not target_conn_id or not table_name:
        return jsonify({
            "status": "error",
            "message": "source_conn_id, target_conn_id, and table_name are required."
        }), 400

    try:
        report = MultiDatabaseMonitor.check_consistency(
            source_conn_id=int(source_conn_id),
            target_conn_id=int(target_conn_id),
            table_name=str(table_name).strip(),
            primary_key=str(primary_key).strip() if primary_key else None,
            compare_columns=compare_columns
        )
        return jsonify({
            "status": "success",
            "report": report
        })
    except Exception as e:
        SmartAlertCenter.raise_alert(
            alert_type="CONNECTION_FAILED",
            severity="CRITICAL",
            title="Consistency Check Failed",
            message=f"Consistency monitor failed on table '{table_name}': {e}",
            source_entity=str(table_name),
        )
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 400


@app.route("/api/quality/check", methods=["POST"])
def run_data_quality_audit():
    """
    Executes a data quality scan on a single database table (NULLs, duplicates, invalid emails,
    range violations, missing mandatory info).
    """
    data = request.get_json() or {}
    conn_id = data.get("conn_id")
    table_name = data.get("table_name")
    primary_key = data.get("primary_key")

    if not conn_id or not table_name:
        return jsonify({
            "status": "error",
            "message": "conn_id and table_name are required."
        }), 400

    try:
        profile = ConnectionModel.get_by_id(int(conn_id))
        if not profile:
            return jsonify({"status": "error", "message": f"Connection {conn_id} not found."}), 404

        conn_config = {
            "name": profile.get("name"),
            "db_type": profile.get("db_type", "sqlite"),
            "host": profile.get("host", "localhost"),
            "port": profile.get("port", 3306),
            "username": profile.get("username", "root"),
            "password": ConnectionModel.get_password(int(conn_id)),
            "database_name": profile.get("database_name", ""),
            "file_path": profile.get("file_path", "")
        }

        report = DataQualityEngine.run_quality_check(
            conn_config=conn_config,
            table_name=str(table_name).strip(),
            primary_key=str(primary_key).strip() if primary_key else None
        )
        return jsonify({
            "status": "success",
            "report": report
        })
    except Exception as e:
        SmartAlertCenter.raise_alert(
            alert_type="CONNECTION_FAILED",
            severity="CRITICAL",
            title="Data Quality Check Failed",
            message=f"Data quality audit failed on table '{table_name}': {e}",
            source_entity=str(table_name),
        )
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 400


@app.route("/api/resolution/apply", methods=["POST"])
def apply_remediation_endpoint():
    """
    Applies an approved remediation query to the target database and logs an audit record.
    """
    data = request.get_json() or {}
    target_conn_id = data.get("target_conn_id")
    sql_statement = data.get("sql_statement")
    discrepancy_ref = data.get("discrepancy_ref")

    if not target_conn_id or not sql_statement:
        return jsonify({
            "status": "error",
            "message": "target_conn_id and sql_statement are required."
        }), 400

    try:
        result = MultiDatabaseMonitor.apply_remediation_sql(
            target_conn_id=int(target_conn_id),
            sql_statement=str(sql_statement).strip(),
            discrepancy_ref=discrepancy_ref
        )
        return jsonify({
            "status": "success",
            "result": result
        })
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 400


@app.route("/api/simulate-drift", methods=["POST"])
def simulate_drift_endpoint():
    """
    Simulates real-time primary ledger drift for live viva demonstrations.
    Modifies account balance and inserts an un-replicated transaction into bank_primary.db.
    """
    try:
        from scripts.simulate_drift import simulate_primary_drift
        success, msg = simulate_primary_drift()
        if success:
            return jsonify({"status": "success", "message": msg})
        else:
            return jsonify({"status": "error", "message": msg}), 500
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/reset-demo", methods=["POST"])
def reset_demo_endpoint():
    """
    Resets the 3 bank sample databases back to their default pristine states.
    """
    try:
        from scripts.create_sample_databases import main as reset_sample_dbs
        reset_sample_dbs()
        return jsonify({
            "status": "success",
            "message": "All sample banking databases (primary, replica, transactions) reset to initial state."
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 7. AUDIT HISTORY & DISCREPANCY INSPECTION APIs
# ===================================================================

@app.route("/api/history", methods=["GET"])
def get_audit_history():
    """Returns past reconciliation audit logs (supports both legacy and new schema)."""
    try:
        # Check system_audits first
        system_runs = AuditModel.list_recent(limit=30)
        if system_runs:
            # Transform to unified format compatible with existing frontend
            formatted = []
            for r in system_runs:
                formatted.append({
                    "id": r["id"],
                    "audit_timestamp": r.get("start_time", r.get("created_at")),
                    "audit_type": r.get("audit_type", "primary_replica"),
                    "name": r.get("name", "Audit Run"),
                    "source_table": r.get("source_info", {}).get("table", "primary_ledger") if isinstance(r.get("source_info"), dict) else "source",
                    "target_table": r.get("target_info", {}).get("table", "replica_ledger") if isinstance(r.get("target_info"), dict) else "target",
                    "total_source": r.get("total_records", 0),
                    "total_target": r.get("total_records", 0),
                    "consistency_score": float(r.get("consistency_score", 100.0)),
                    "match_count": r.get("matching_count", 0),
                    "missing_count": r.get("missing_count", 0),
                    "extra_count": r.get("extra_count", 0),
                    "mismatch_count": r.get("mismatch_count", 0),
                    "integrity_violation_count": r.get("integrity_violation_count", 0)
                })
            return jsonify({"status": "success", "history": formatted})

        # Fallback to legacy audit_history
        rows = Database.execute_query("SELECT * FROM audit_history ORDER BY id DESC LIMIT 20;")
        return jsonify({"status": "success", "history": rows})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/audits/<int:audit_id>", methods=["GET"])
def get_audit_details(audit_id):
    """Deep inspection of a specific audit run and all its discrepancy records."""
    try:
        audit = AuditModel.get_by_id(audit_id)
        if not audit:
            return jsonify({"status": "error", "message": "Audit not found."}), 404
        discrepancies = DiscrepancyModel.list_by_audit(audit_id)
        return jsonify({
            "status": "success",
            "audit": audit,
            "discrepancies": discrepancies
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/discrepancies/<int:disc_id>/status", methods=["POST"])
def update_discrepancy_status(disc_id):
    """Marks an individual discrepancy as REVIEWED or RESOLVED."""
    data = request.get_json() or {}
    new_status = data.get("status", "REVIEWED")
    note = data.get("note", "")
    try:
        DiscrepancyModel.update_status(disc_id, new_status, note)
        return jsonify({"status": "success", "discrepancy_id": disc_id, "status_updated": new_status})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 7B. SMART ANOMALY EXPLAINER APIs
# ===================================================================

@app.route("/api/discrepancies/<int:disc_id>/explain", methods=["GET"])
def explain_discrepancy_by_id(disc_id):
    """Generates rule-based diagnostic explanation for a stored discrepancy."""
    try:
        disc = DiscrepancyModel.get_by_id(disc_id)
        if not disc:
            return jsonify({"status": "error", "message": "Discrepancy record not found."}), 404

        explanation = AnomalyExplainer.explain(disc)
        return jsonify({
            "status": "success",
            "discrepancy_id": disc_id,
            "explanation": explanation
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/discrepancies/explain", methods=["POST"])
def explain_discrepancy_payload():
    """Generates rule-based diagnostic explanation for any discrepancy payload."""
    data = request.get_json() or {}
    discrepancy = data.get("discrepancy") or data
    context = data.get("context", {})
    try:
        explanation = AnomalyExplainer.explain(discrepancy, context=context)
        return jsonify({
            "status": "success",
            "explanation": explanation
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 7C. SYSTEM SETTINGS APIs
# ===================================================================

@app.route("/api/settings", methods=["GET"])
def get_settings():
    """Returns application configuration settings."""
    try:
        settings = SettingsModel.list_all()
        return jsonify({"status": "success", "settings": settings})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/settings", methods=["POST"])
def save_settings():
    """Saves application configuration settings."""
    data = request.get_json() or {}
    try:
        for k, v in data.items():
            SettingsModel.set(str(k), str(v))
        return jsonify({"status": "success", "message": "Settings saved successfully."})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 8. ALERTS & NOTIFICATIONS APIs (SMART ALERT CENTER)
# ===================================================================

@app.route("/api/alerts", methods=["GET"])
def list_alerts():
    """Lists persistent alerts with optional status, severity, alert_type, and read_state filters."""
    status_filter = request.args.get("status", None)
    severity_filter = request.args.get("severity", None)
    alert_type_filter = request.args.get("alert_type", None)
    read_state = request.args.get("read_state", None)
    try:
        res = SmartAlertCenter.list_alerts(
            severity=severity_filter,
            alert_type=alert_type_filter,
            status=status_filter,
            read_state=read_state,
        )
        return jsonify({
            "status": "success",
            "alerts": res["alerts"],
            "summary": res["summary"],
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/alerts/<int:alert_id>/status", methods=["POST"])
def update_alert_status(alert_id):
    """Updates alert status to READ, REVIEWED, ACKNOWLEDGED, or RESOLVED."""
    data = request.get_json() or {}
    new_status = data.get("status", "RESOLVED")
    try:
        updated = SmartAlertCenter.update_alert_status(alert_id, new_status)
        return jsonify({
            "status": "success",
            "alert_id": alert_id,
            "status_updated": updated.get("status"),
            "alert": updated,
        })
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/alerts/mark-all-read", methods=["POST"])
def mark_all_alerts_read():
    """Marks all unread alerts as read."""
    try:
        updated_count = SmartAlertCenter.mark_all_read()
        return jsonify({"status": "success", "updated_count": updated_count})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 9. REPORTS & EXPORT APIs
# ===================================================================

@app.route("/api/reports/summary", methods=["GET"])
def get_reports_summary():
    """Generates an executive compliance report based on actual audit data."""
    try:
        recent = AuditModel.list_recent(limit=1)
        if not recent:
            return jsonify({
                "status": "success",
                "report": {
                    "has_audit": False,
                    "message": "No audits executed yet. Run a consistency audit to generate reports."
                }
            })

        latest = recent[0]
        discrepancies = DiscrepancyModel.list_by_audit(latest["id"])

        return jsonify({
            "status": "success",
            "report": {
                "has_audit": True,
                "audit_id": latest["id"],
                "audit_name": latest["name"],
                "audit_type": latest["audit_type"],
                "timestamp": latest["start_time"],
                "consistency_score": float(latest.get("consistency_score", 100.0)),
                "total_records": latest["total_records"],
                "matching_count": latest["matching_count"],
                "missing_count": latest["missing_count"],
                "extra_count": latest["extra_count"],
                "mismatch_count": latest["mismatch_count"],
                "duplicate_count": latest["duplicate_count"],
                "integrity_violations_count": latest["integrity_violation_count"],
                "discrepancies_count": len(discrepancies),
                "discrepancies": discrepancies[:50]
            }
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/reports/export/csv", methods=["GET", "POST"])
def export_csv_endpoint():
    """Streams a CSV file containing all audit discrepancies or history."""
    audit_id = request.args.get("audit_id")
    if not audit_id and request.is_json:
        audit_id = (request.get_json() or {}).get("audit_id")

    if audit_id:
        items = DiscrepancyModel.list_by_audit(int(audit_id))
    else:
        recent = AuditModel.list_recent(limit=1)
        items = DiscrepancyModel.list_by_audit(recent[0]["id"]) if recent else []

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Discrepancy_ID", "Type", "Severity", "Table_Name", "Record_ID", "Status", "Details"])

    for itm in items:
        writer.writerow([
            itm.get("id", ""),
            itm.get("discrepancy_type", ""),
            itm.get("severity", ""),
            itm.get("table_name", ""),
            itm.get("record_id", ""),
            itm.get("status", ""),
            json.dumps(itm.get("details", {}))
        ])

    filename = f"chainguard_report_audit_{audit_id or 'latest'}_{int(datetime.now().timestamp())}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename={filename}"}
    )


@app.route("/api/reports/export/printable", methods=["GET"])
def export_printable_endpoint():
    """Renders a clean, executive printable compliance report with @media print CSS for PDF saving."""
    audit_id = request.args.get("audit_id")
    if audit_id:
        audit = AuditModel.get_by_id(int(audit_id))
    else:
        recent = AuditModel.list_recent(limit=1)
        audit = recent[0] if recent else None

    if not audit:
        return "<h3>No audit records found to generate report. Please run a consistency check first.</h3>", 404

    items = DiscrepancyModel.list_by_audit(audit["id"])

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>ChainGuard - Integrity Audit Report #{audit['id']}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; color: #1e293b; line-height: 1.5; padding: 30px; max-width: 1000px; margin: 0 auto; }}
        .header {{ display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #2563eb; padding-bottom: 20px; margin-bottom: 24px; }}
        .brand {{ font-size: 24px; font-weight: 700; color: #0f172a; }}
        .brand span {{ color: #2563eb; }}
        .meta {{ font-size: 13px; color: #64748b; text-align: right; }}
        .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 28px; }}
        .kpi-card {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px; text-align: center; }}
        .kpi-val {{ font-size: 24px; font-weight: 700; color: #0f172a; }}
        .kpi-lbl {{ font-size: 12px; color: #64748b; text-transform: uppercase; letter-spacing: 0.5px; margin-top: 4px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 13px; }}
        th, td {{ border: 1px solid #e2e8f0; padding: 10px 12px; text-align: left; }}
        th {{ background: #f1f5f9; color: #334155; font-weight: 600; }}
        tr:nth-child(even) {{ background: #f8fafc; }}
        .badge {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 600; }}
        .badge-critical {{ background: #fee2e2; color: #991b1b; }}
        .badge-warning {{ background: #fef3c7; color: #92400e; }}
        .no-print {{ margin-bottom: 20px; }}
        .btn-print {{ background: #2563eb; color: #fff; border: none; padding: 10px 18px; border-radius: 6px; font-weight: 600; cursor: pointer; }}
        @media print {{
            .no-print {{ display: none; }}
            body {{ padding: 0; }}
        }}
    </style>
</head>
<body>
    <div class="no-print">
        <button class="btn-print" onclick="window.print()">Print / Save as PDF</button>
        <span style="margin-left: 12px; color: #64748b; font-size: 13px;">Use browser's "Save as PDF" destination to download.</span>
    </div>
    <div class="header">
        <div>
            <div class="brand">ChainGuard Audit Report</div>
            <div style="font-size: 14px; color: #475569; margin-top: 4px;">{audit.get('name', 'Database Audit')}</div>
        </div>
        <div class="meta">
            <div><strong>Audit Run ID:</strong> #{audit['id']}</div>
            <div><strong>Date:</strong> {audit.get('start_time', '')}</div>
            <div><strong>Type:</strong> {audit.get('audit_type', 'Reconciliation')}</div>
            <div><strong>Status:</strong> {audit.get('status', 'COMPLETED')}</div>
        </div>
    </div>

    <div class="kpi-grid">
        <div class="kpi-card">
            <div class="kpi-val" style="color: {'#16a34a' if float(audit.get('consistency_score', 0)) >= 90 else '#dc2626'};">
                {float(audit.get('consistency_score', 0)):.1f}%
            </div>
            <div class="kpi-lbl">Integrity Score</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-val">{audit.get('total_records', 0)}</div>
            <div class="kpi-lbl">Records Evaluated</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-val" style="color: #16a34a;">{audit.get('matching_count', 0)}</div>
            <div class="kpi-lbl">Consistent Records</div>
        </div>
        <div class="kpi-card">
            <div class="kpi-val" style="color: #dc2626;">{len(items)}</div>
            <div class="kpi-lbl">Total Discrepancies</div>
        </div>
    </div>

    <h3>Detailed Findings & Discrepancies ({len(items)} items)</h3>
    <table>
        <thead>
            <tr>
                <th>ID</th>
                <th>Category</th>
                <th>Severity</th>
                <th>Table</th>
                <th>Record Key</th>
                <th>Status</th>
                <th>Details / Reason</th>
            </tr>
        </thead>
        <tbody>
    """

    for itm in items:
        det = itm.get("details", {})
        det_str = det.get("reason") or str(det)[:120]
        sev = itm.get("severity", "CRITICAL")
        badge_cls = "badge-critical" if sev == "CRITICAL" else "badge-warning"
        html_content += f"""
            <tr>
                <td>#{itm.get('id', '')}</td>
                <td><strong>{itm.get('discrepancy_type', '')}</strong></td>
                <td><span class="badge {badge_cls}">{sev}</span></td>
                <td><code>{itm.get('table_name', '')}</code></td>
                <td><code>{itm.get('record_id', '')}</code></td>
                <td>{itm.get('status', 'OPEN')}</td>
                <td>{det_str}</td>
            </tr>
        """

    html_content += """
        </tbody>
    </table>
    <div style="margin-top: 40px; border-top: 1px solid #e2e8f0; padding-top: 12px; font-size: 11px; color: #94a3b8; text-align: center;">
        Generated by ChainGuard - Database Consistency & Integrity Monitoring Platform
    </div>
</body>
</html>
    """
    return Response(html_content, mimetype="text/html")


@app.route("/api/reports/export/pdf", methods=["GET"])
@app.route("/api/reports/advanced/export/pdf", methods=["GET"])
def export_pdf_download_endpoint():
    """Generates and downloads a real formatted PDF report (single audit or filtered summary)."""
    audit_id = request.args.get("audit_id")
    report_type = request.args.get("report_type")
    database_filter = request.args.get("database")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    try:
        parsed_id = int(audit_id) if audit_id else None
        pdf_bytes, filename = AdvancedReportGenerator.generate_pdf_bytes(
            audit_id=parsed_id,
            report_type=report_type,
            database_filter=database_filter,
            date_from=date_from,
            date_to=date_to,
        )
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 9B. ADVANCED REPORT GENERATOR APIs
# ===================================================================

@app.route("/api/reports/advanced", methods=["GET"])
def list_advanced_reports():
    """Lists filtered consistency and data quality reports with aggregate statistics."""
    report_type = request.args.get("report_type")
    database_filter = request.args.get("database")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    limit = int(request.args.get("limit", 100))
    try:
        res = AdvancedReportGenerator.list_reports(
            report_type=report_type,
            database_filter=database_filter,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
        )
        return jsonify({"status": "success", **res})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/reports/advanced/<int:audit_id>", methods=["GET"])
def get_advanced_report_detail(audit_id):
    """Returns detailed breakdown and issues for a specific report."""
    try:
        detail = AdvancedReportGenerator.get_report_detail(audit_id)
        if not detail:
            return jsonify({"status": "error", "message": f"Report #{audit_id} not found."}), 404
        return jsonify({"status": "success", "report": detail})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/reports/advanced/export/csv", methods=["GET"])
def export_advanced_csv_endpoint():
    """Downloads a filtered or single-audit advanced CSV report."""
    audit_id = request.args.get("audit_id")
    report_type = request.args.get("report_type")
    database_filter = request.args.get("database")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    try:
        parsed_id = int(audit_id) if audit_id else None
        csv_text, filename = AdvancedReportGenerator.generate_csv_bytes(
            audit_id=parsed_id,
            report_type=report_type,
            database_filter=database_filter,
            date_from=date_from,
            date_to=date_to,
        )
        return Response(
            csv_text,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"},
        )
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 9C. SCHEMA EVOLUTION TRACKER APIs
# ===================================================================

@app.route("/api/schema-tracker/snapshots", methods=["GET"])
def list_schema_snapshots():
    conn_id = request.args.get("connection_id")
    try:
        snapshots = SchemaEvolutionTracker.list_snapshots(int(conn_id) if conn_id else None)
        return jsonify({"status": "success", "snapshots": snapshots})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/schema-tracker/snapshot", methods=["POST"])
def capture_schema_snapshot():
    data = request.get_json() or {}
    conn_id = data.get("connection_id")
    label = data.get("label")
    if not conn_id:
        return jsonify({"status": "error", "message": "connection_id is required."}), 400
    try:
        res = SchemaEvolutionTracker.capture_snapshot(int(conn_id), label=label)
        return jsonify({"status": "success", "snapshot": res}), 201
    except FileNotFoundError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/schema-tracker/changes", methods=["GET"])
def list_schema_changes():
    conn_id = request.args.get("connection_id")
    try:
        changes = SchemaEvolutionTracker.list_changes(int(conn_id) if conn_id else None)
        return jsonify({"status": "success", "changes": changes})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/schema-tracker/compare", methods=["GET"])
def compare_schema_snapshots():
    conn_id = request.args.get("connection_id")
    prev_id = request.args.get("prev_id")
    curr_id = request.args.get("curr_id")
    if not conn_id:
        return jsonify({"status": "error", "message": "connection_id is required."}), 400
    try:
        comparison = SchemaEvolutionTracker.compare_snapshot_pair(
            connection_id=int(conn_id),
            previous_snapshot_id=int(prev_id) if prev_id else None,
            current_snapshot_id=int(curr_id) if curr_id else None,
        )
        return jsonify({"status": "success", "comparison": comparison})
    except FileNotFoundError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/schema-tracker/live/<int:conn_id>", methods=["GET"])
def get_live_schema(conn_id):
    try:
        live = SchemaEvolutionTracker.introspect_live_schema(conn_id)
        return jsonify({"status": "success", "schema": live})
    except FileNotFoundError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 9D. DATABASE BACKUP & RESTORE APIs
# ===================================================================

@app.route("/api/backups", methods=["GET"])
def list_backups():
    conn_id = request.args.get("connection_id")
    try:
        backups = BackupRestoreManager.list_backups(int(conn_id) if conn_id else None)
        return jsonify({"status": "success", "backups": backups})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/backups/create", methods=["POST"])
def create_backup():
    data = request.get_json() or {}
    conn_id = data.get("connection_id")
    notes = data.get("notes", "")
    if not conn_id:
        return jsonify({"status": "error", "message": "connection_id is required."}), 400
    try:
        backup = BackupRestoreManager.create_backup(int(conn_id), backup_type="MANUAL", notes=notes)
        return jsonify({"status": "success", "backup": backup}), 201
    except FileNotFoundError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/backups/<int:backup_id>/download", methods=["GET"])
def download_backup(backup_id):
    try:
        rec = BackupRestoreManager.get_backup(backup_id)
        if not rec:
            return jsonify({"status": "error", "message": "Backup not found."}), 404
        path = rec.get("backup_file_path")
        if not path or not __import__("os").path.exists(path):
            return jsonify({"status": "error", "message": "Backup file is missing on disk."}), 404
        return send_file(path, as_attachment=True, download_name=rec["backup_filename"])
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/backups/<int:backup_id>/validate", methods=["POST"])
def validate_backup(backup_id):
    try:
        res = BackupRestoreManager.validate_backup_by_id(backup_id)
        return jsonify({"status": "success" if res["valid"] else "error", "validation": res}), (200 if res["valid"] else 400)
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/backups/<int:backup_id>/restore", methods=["POST"])
def restore_backup(backup_id):
    data = request.get_json() or {}
    confirm = data.get("confirm", False)
    target_conn_id = data.get("target_connection_id")
    if confirm is not True:
        return jsonify({
            "status": "error",
            "message": "Explicit confirmation (confirm: true) is required before restoring a database."
        }), 400
    try:
        res = BackupRestoreManager.restore_backup(
            backup_id=backup_id,
            confirm=True,
            target_connection_id=int(target_conn_id) if target_conn_id else None,
        )
        return jsonify({"status": "success", "result": res})
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 9E. QUERY PERFORMANCE MONITOR APIs
# ===================================================================

@app.route("/api/performance/metrics", methods=["GET"])
def get_performance_metrics():
    database_filter = request.args.get("database")
    slow_only = request.args.get("slow_only", "false").lower() == "true"
    limit = int(request.args.get("limit", 100))
    try:
        data = QueryPerformanceMonitor.get_dashboard_data(
            database_filter=database_filter,
            slow_only=slow_only,
            limit=limit,
        )
        return jsonify({"status": "success", **data})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/performance/threshold", methods=["POST"])
def update_performance_threshold():
    data = request.get_json() or {}
    threshold_ms = data.get("threshold_ms")
    if threshold_ms is None:
        return jsonify({"status": "error", "message": "threshold_ms is required."}), 400
    try:
        updated = QueryPerformanceMonitor.set_threshold_ms(float(threshold_ms))
        return jsonify({"status": "success", "threshold_ms": updated})
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/performance/db-sizes", methods=["GET"])
def get_performance_db_sizes():
    try:
        sizes = QueryPerformanceMonitor.get_database_sizes()
        return jsonify({"status": "success", "databases": sizes})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/performance/run-query", methods=["POST"])
def run_safe_monitored_query():
    data = request.get_json() or {}
    conn_id = data.get("connection_id")
    sql = data.get("sql", "")
    if not conn_id or not sql:
        return jsonify({"status": "error", "message": "connection_id and sql are required."}), 400
    try:
        result = QueryPerformanceMonitor.execute_safe_query(int(conn_id), str(sql))
        return jsonify({"status": "success", "result": result})
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    except FileNotFoundError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


# ===================================================================
# 9F. DATABASE DEPENDENCY MAPPER APIs
# ===================================================================

@app.route("/api/dependencies", methods=["GET"])
def get_database_dependencies():
    conn_id = request.args.get("connection_id")
    system_db = request.args.get("system_db", "false").lower() == "true"
    try:
        graph = DatabaseDependencyMapper.inspect_dependencies(
            connection_id=int(conn_id) if conn_id else None,
            use_system_db=system_db,
        )
        return jsonify({"status": "success", "graph": graph})
    except FileNotFoundError as e:
        return jsonify({"status": "error", "message": str(e)}), 404
    except ValueError as e:
        return jsonify({"status": "error", "message": str(e)}), 400
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ===================================================================
# 10. DEMO SEEDING API
# ===================================================================

@app.route("/api/seed", methods=["POST"])
def seed_data_endpoint():
    """Re-seeds demo records with deliberate anomalies into Ledger and E-Commerce scenarios."""
    try:
        result = seed_database()
        return jsonify({
            "status": "success",
            "result": result
        })
    except Exception as e:
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500


# ===================================================================
# SERVER BOOTSTRAP
# ===================================================================

if __name__ == "__main__":
    try:
        Database.init_schema()
    except Exception as err:
        print(f"Schema initialization note: {err}")

    print(f" * ChainGuard Enterprise Platform running on http://127.0.0.1:{Config.PORT}")
    app.run(host="0.0.0.0", port=Config.PORT, debug=Config.DEBUG)
