"""
Data Models and Persistent Storage Layer for ChainGuard Platform
Manages system entities: connections, cross-database relationships, validation rules,
audits, granular discrepancies, alerts, and settings.
"""

import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from database import Database


class ConnectionModel:
    """Manages database connection definitions stored in system_connections."""

    @classmethod
    def list_all(cls) -> List[Dict[str, Any]]:
        rows = Database.execute_query(
            "SELECT id, name, db_type, host, port, username, database_name, file_path, status, last_tested, error_message, created_at FROM system_connections ORDER BY id ASC;"
        )
        return rows

    @classmethod
    def get_by_id(cls, conn_id: int) -> Optional[Dict[str, Any]]:
        rows = Database.execute_query(
            "SELECT id, name, db_type, host, port, username, database_name, file_path, status, last_tested, error_message, created_at FROM system_connections WHERE id = ?;"
            if Database.get_active_engine() == "sqlite" else
            "SELECT id, name, db_type, host, port, username, database_name, file_path, status, last_tested, error_message, created_at FROM system_connections WHERE id = %s;",
            (conn_id,)
        )
        return rows[0] if rows else None

    @classmethod
    def get_password(cls, conn_id: int) -> str:
        rows = Database.execute_query(
            "SELECT password_enc FROM system_connections WHERE id = ?;"
            if Database.get_active_engine() == "sqlite" else
            "SELECT password_enc FROM system_connections WHERE id = %s;",
            (conn_id,)
        )
        return rows[0].get("password_enc", "") if rows else ""

    @classmethod
    def create(cls, data: Dict[str, Any]) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        param = (
            data["name"],
            data.get("db_type", "sqlite"),
            data.get("host", "localhost"),
            int(data.get("port", 3306)),
            data.get("username", "root"),
            data.get("password", ""),
            data["database_name"],
            data.get("file_path", ""),
            "untested",
            None,
            None,
            now
        )
        q = """
            INSERT INTO system_connections (name, db_type, host, port, username, password_enc, database_name, file_path, status, last_tested, error_message, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """ if Database.get_active_engine() == "sqlite" else """
            INSERT INTO system_connections (name, db_type, host, port, username, password_enc, database_name, file_path, status, last_tested, error_message, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        Database.execute_non_query(q, param)
        last_id = Database.execute_query("SELECT MAX(id) as max_id FROM system_connections;")
        return last_id[0]["max_id"] if last_id else 1

    @classmethod
    def update(cls, conn_id: int, data: Dict[str, Any]) -> bool:
        fields = []
        vals = []
        for key in ["name", "db_type", "host", "port", "username", "database_name", "file_path"]:
            if key in data:
                fields.append(f"{key} = ?" if Database.get_active_engine() == "sqlite" else f"{key} = %s")
                vals.append(data[key])
        if "password" in data and data["password"]:
            fields.append("password_enc = ?" if Database.get_active_engine() == "sqlite" else "password_enc = %s")
            vals.append(data["password"])
        if not fields:
            return False
        vals.append(conn_id)
        sql = f"UPDATE system_connections SET {', '.join(fields)} WHERE id = ?;" if Database.get_active_engine() == "sqlite" else f"UPDATE system_connections SET {', '.join(fields)} WHERE id = %s;"
        Database.execute_non_query(sql, tuple(vals))
        return True

    @classmethod
    def update_status(cls, conn_id: int, status: str, error_message: Optional[str] = None) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        q = """
            UPDATE system_connections SET status = ?, last_tested = ?, error_message = ? WHERE id = ?;
        """ if Database.get_active_engine() == "sqlite" else """
            UPDATE system_connections SET status = %s, last_tested = %s, error_message = %s WHERE id = %s;
        """
        Database.execute_non_query(q, (status, now, error_message, conn_id))

    @classmethod
    def delete(cls, conn_id: int) -> bool:
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        # Clean up dependent tracking records when deleting a connection (SQLite FK cascade may be off)
        for tbl in ("schema_changes", "schema_snapshots"):
            try:
                Database.execute_non_query(f"DELETE FROM {tbl} WHERE connection_id = {ph};", (conn_id,))
            except Exception:
                pass
        Database.execute_non_query(f"DELETE FROM system_connections WHERE id = {ph};", (conn_id,))
        return True


class RelationshipModel:
    """Manages cross-database relationships defined in system_relationships."""

    @classmethod
    def list_all(cls) -> List[Dict[str, Any]]:
        return Database.execute_query(
            "SELECT * FROM system_relationships ORDER BY id ASC;"
        )

    @classmethod
    def create(cls, data: Dict[str, Any]) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        param = (
            data["name"],
            data.get("source_conn_id"),
            data["source_table"],
            data["source_column"],
            data.get("target_conn_id"),
            data["target_table"],
            data["target_column"],
            data.get("relationship_type", "foreign_key"),
            data.get("description", ""),
            1 if data.get("is_active", True) else 0,
            now
        )
        q = """
            INSERT INTO system_relationships (name, source_conn_id, source_table, source_column, target_conn_id, target_table, target_column, relationship_type, description, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """ if Database.get_active_engine() == "sqlite" else """
            INSERT INTO system_relationships (name, source_conn_id, source_table, source_column, target_conn_id, target_table, target_column, relationship_type, description, is_active, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        Database.execute_non_query(q, param)
        last_id = Database.execute_query("SELECT MAX(id) as max_id FROM system_relationships;")
        return last_id[0]["max_id"] if last_id else 1

    @classmethod
    def delete(cls, rel_id: int) -> bool:
        q = "DELETE FROM system_relationships WHERE id = ?;" if Database.get_active_engine() == "sqlite" else "DELETE FROM system_relationships WHERE id = %s;"
        Database.execute_non_query(q, (rel_id,))
        return True


class ValidationRuleModel:
    """Manages configurable business rules in system_validation_rules."""

    @classmethod
    def list_all(cls) -> List[Dict[str, Any]]:
        rows = Database.execute_query(
            "SELECT * FROM system_validation_rules ORDER BY id ASC;"
        )
        for r in rows:
            if isinstance(r.get("parameters_json"), str):
                try:
                    r["parameters"] = json.loads(r["parameters_json"])
                except Exception:
                    r["parameters"] = {}
            else:
                r["parameters"] = r.get("parameters_json") or {}
        return rows

    @classmethod
    def get_by_code(cls, rule_code: str) -> Optional[Dict[str, Any]]:
        rows = Database.execute_query(
            "SELECT * FROM system_validation_rules WHERE rule_code = ?;"
            if Database.get_active_engine() == "sqlite" else
            "SELECT * FROM system_validation_rules WHERE rule_code = %s;",
            (rule_code,)
        )
        if not rows:
            return None
        r = rows[0]
        try:
            r["parameters"] = json.loads(r["parameters_json"]) if isinstance(r.get("parameters_json"), str) else {}
        except Exception:
            r["parameters"] = {}
        return r

    @classmethod
    def toggle(cls, rule_id: int, is_enabled: bool) -> bool:
        q = "UPDATE system_validation_rules SET is_enabled = ? WHERE id = ?;" if Database.get_active_engine() == "sqlite" else "UPDATE system_validation_rules SET is_enabled = %s WHERE id = %s;"
        Database.execute_non_query(q, (1 if is_enabled else 0, rule_id))
        return True

    @classmethod
    def update_parameters(cls, rule_id: int, parameters: Dict[str, Any]) -> bool:
        params_str = json.dumps(parameters)
        q = "UPDATE system_validation_rules SET parameters_json = ? WHERE id = ?;" if Database.get_active_engine() == "sqlite" else "UPDATE system_validation_rules SET parameters_json = %s WHERE id = %s;"
        Database.execute_non_query(q, (params_str, rule_id))
        return True


class AuditModel:
    """Manages persistent audit records in system_audits."""

    @classmethod
    def create(cls, data: Dict[str, Any]) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        param = (
            data.get("audit_type", "primary_replica"),
            data.get("name", "Consistency Audit"),
            data.get("status", "COMPLETED"),
            data.get("start_time", now),
            data.get("end_time", now),
            data.get("duration_ms", 0),
            json.dumps(data.get("source_info", {})),
            json.dumps(data.get("target_info", {})),
            data.get("total_records", 0),
            data.get("matching_count", 0),
            data.get("missing_count", 0),
            data.get("extra_count", 0),
            data.get("duplicate_count", 0),
            data.get("mismatch_count", 0),
            data.get("integrity_violation_count", 0),
            data.get("consistency_score", 100.0),
            json.dumps(data.get("summary_json", {})),
            now
        )
        q = """
            INSERT INTO system_audits (
                audit_type, name, status, start_time, end_time, duration_ms,
                source_info, target_info, total_records, matching_count,
                missing_count, extra_count, duplicate_count, mismatch_count,
                integrity_violation_count, consistency_score, summary_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """ if Database.get_active_engine() == "sqlite" else """
            INSERT INTO system_audits (
                audit_type, name, status, start_time, end_time, duration_ms,
                source_info, target_info, total_records, matching_count,
                missing_count, extra_count, duplicate_count, mismatch_count,
                integrity_violation_count, consistency_score, summary_json, created_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        Database.execute_non_query(q, param)
        last_id = Database.execute_query("SELECT MAX(id) as max_id FROM system_audits;")
        return last_id[0]["max_id"] if last_id else 1

    @classmethod
    def list_recent(cls, limit: int = 50) -> List[Dict[str, Any]]:
        rows = Database.execute_query(
            f"SELECT * FROM system_audits ORDER BY id DESC LIMIT {int(limit)};"
        )
        for r in rows:
            for k in ["source_info", "target_info", "summary_json"]:
                if isinstance(r.get(k), str):
                    try:
                        r[k] = json.loads(r[k])
                    except Exception:
                        pass
        return rows

    @classmethod
    def get_by_id(cls, audit_id: int) -> Optional[Dict[str, Any]]:
        rows = Database.execute_query(
            "SELECT * FROM system_audits WHERE id = ?;"
            if Database.get_active_engine() == "sqlite" else
            "SELECT * FROM system_audits WHERE id = %s;",
            (audit_id,)
        )
        if not rows:
            return None
        r = rows[0]
        for k in ["source_info", "target_info", "summary_json"]:
            if isinstance(r.get(k), str):
                try:
                    r[k] = json.loads(r[k])
                except Exception:
                    pass
        return r


class DiscrepancyModel:
    """Manages individual discrepancy findings in system_discrepancies."""

    @classmethod
    def record_many(cls, audit_id: int, items: List[Dict[str, Any]]) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for item in items:
            param = (
                audit_id,
                item.get("discrepancy_type", "VALUE_MISMATCH"),
                item.get("severity", "CRITICAL"),
                item.get("table_name", "unknown"),
                str(item.get("record_id", "N/A")),
                json.dumps(item.get("details", {})),
                "OPEN",
                now
            )
            q = """
                INSERT INTO system_discrepancies (audit_id, discrepancy_type, severity, table_name, record_id, details_json, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """ if Database.get_active_engine() == "sqlite" else """
                INSERT INTO system_discrepancies (audit_id, discrepancy_type, severity, table_name, record_id, details_json, status, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
            """
            Database.execute_non_query(q, param)

    @classmethod
    def list_by_audit(cls, audit_id: int) -> List[Dict[str, Any]]:
        rows = Database.execute_query(
            "SELECT * FROM system_discrepancies WHERE audit_id = ? ORDER BY id ASC;"
            if Database.get_active_engine() == "sqlite" else
            "SELECT * FROM system_discrepancies WHERE audit_id = %s ORDER BY id ASC;",
            (audit_id,)
        )
        for r in rows:
            if isinstance(r.get("details_json"), str):
                try:
                    r["details"] = json.loads(r["details_json"])
                except Exception:
                    r["details"] = {}
        return rows

    @classmethod
    def get_by_id(cls, disc_id: int) -> Optional[Dict[str, Any]]:
        rows = Database.execute_query(
            "SELECT * FROM system_discrepancies WHERE id = ?;"
            if Database.get_active_engine() == "sqlite" else
            "SELECT * FROM system_discrepancies WHERE id = %s;",
            (disc_id,)
        )
        if not rows:
            return None
        r = rows[0]
        if isinstance(r.get("details_json"), str):
            try:
                r["details"] = json.loads(r["details_json"])
            except Exception:
                r["details"] = {}
        return r

    @classmethod
    def update_status(cls, disc_id: int, status: str, note: Optional[str] = None) -> bool:
        q = "UPDATE system_discrepancies SET status = ?, resolution_note = ? WHERE id = ?;" if Database.get_active_engine() == "sqlite" else "UPDATE system_discrepancies SET status = %s, resolution_note = %s WHERE id = %s;"
        Database.execute_non_query(q, (status, note, disc_id))
        return True


class AlertModel:
    """Manages persistent alert notifications in system_alerts."""

    @classmethod
    def create(cls, data: Dict[str, Any]) -> int:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        severity = str(data.get("severity", "CRITICAL")).upper()
        if severity in ("INFORMATION", "INF"):
            severity = "INFO"
        param = (
            data.get("audit_id"),
            str(data.get("alert_type", "INTEGRITY_DRIFT")).upper(),
            severity,
            data["title"],
            data["message"],
            data.get("source_entity", "Database"),
            "UNRESOLVED",
            0,
            now
        )
        q = """
            INSERT INTO system_alerts (audit_id, alert_type, severity, title, message, source_entity, status, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """ if Database.get_active_engine() == "sqlite" else """
            INSERT INTO system_alerts (audit_id, alert_type, severity, title, message, source_entity, status, is_read, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
        """
        try:
            Database.execute_non_query(q, param)
        except Exception:
            # Fallback if is_read column hasn't been migrated yet
            q_legacy = """
                INSERT INTO system_alerts (audit_id, alert_type, severity, title, message, source_entity, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """ if Database.get_active_engine() == "sqlite" else """
                INSERT INTO system_alerts (audit_id, alert_type, severity, title, message, source_entity, status, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
            """
            Database.execute_non_query(q_legacy, param[:7] + (now,))
        last_id = Database.execute_query("SELECT MAX(id) as max_id FROM system_alerts;")
        return last_id[0]["max_id"] if last_id else 1

    @classmethod
    def list_all(
        cls,
        status_filter: Optional[str] = None,
        severity_filter: Optional[str] = None,
        alert_type_filter: Optional[str] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        clauses = []
        params = []
        if status_filter:
            clauses.append(f"UPPER(status) = {ph}")
            params.append(status_filter.strip().upper())
        if severity_filter:
            clauses.append(f"UPPER(severity) = {ph}")
            params.append(severity_filter.strip().upper())
        if alert_type_filter:
            clauses.append(f"UPPER(alert_type) = {ph}")
            params.append(alert_type_filter.strip().upper())
        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = f" LIMIT {int(limit)}" if limit else ""
        sql = f"SELECT * FROM system_alerts{where_sql} ORDER BY id DESC{limit_sql};"
        rows = Database.execute_query(sql, tuple(params) if params else None)
        for r in rows:
            if "is_read" not in r or r["is_read"] is None:
                r["is_read"] = 1 if r.get("status") in ("REVIEWED", "RESOLVED", "ACKNOWLEDGED", "READ") else 0
        return rows

    @classmethod
    def get_by_id(cls, alert_id: int) -> Optional[Dict[str, Any]]:
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        rows = Database.execute_query(f"SELECT * FROM system_alerts WHERE id = {ph};", (alert_id,))
        return rows[0] if rows else None

    @classmethod
    def update_status(cls, alert_id: int, status: str) -> bool:
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        norm_status = status.strip().upper()
        is_read = 1 if norm_status in ("READ", "REVIEWED", "ACKNOWLEDGED", "RESOLVED") else 0
        resolved_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if norm_status == "RESOLVED" else None
        try:
            q = f"UPDATE system_alerts SET status = {ph}, is_read = {ph}, resolved_at = COALESCE({ph}, resolved_at) WHERE id = {ph};"
            Database.execute_non_query(q, (norm_status, is_read, resolved_at, alert_id))
        except Exception:
            q = f"UPDATE system_alerts SET status = {ph} WHERE id = {ph};"
            Database.execute_non_query(q, (norm_status, alert_id))
        return True

    @classmethod
    def mark_read(cls, alert_id: int) -> bool:
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        alert = cls.get_by_id(alert_id)
        if not alert:
            return False
        new_status = alert.get("status", "UNRESOLVED")
        if new_status == "UNRESOLVED":
            new_status = "REVIEWED"
        try:
            Database.execute_non_query(
                f"UPDATE system_alerts SET is_read = 1, status = {ph} WHERE id = {ph};",
                (new_status, alert_id),
            )
        except Exception:
            Database.execute_non_query(
                f"UPDATE system_alerts SET status = {ph} WHERE id = {ph};",
                (new_status, alert_id),
            )
        return True

    @classmethod
    def mark_all_read(cls) -> int:
        try:
            return Database.execute_non_query(
                "UPDATE system_alerts SET is_read = 1, status = CASE WHEN status = 'UNRESOLVED' THEN 'REVIEWED' ELSE status END WHERE is_read = 0 OR status = 'UNRESOLVED';"
            )
        except Exception:
            return Database.execute_non_query(
                "UPDATE system_alerts SET status = 'REVIEWED' WHERE status = 'UNRESOLVED';"
            )


class SettingsModel:
    """Manages application key-value configuration in system_settings."""

    @classmethod
    def list_all(cls) -> Dict[str, str]:
        rows = Database.execute_query("SELECT setting_key, setting_value FROM system_settings;")
        return {r["setting_key"]: r["setting_value"] for r in rows}

    @classmethod
    def get(cls, key: str, default: Optional[str] = None) -> Optional[str]:
        q = "SELECT setting_value FROM system_settings WHERE setting_key = ?;" if Database.get_active_engine() == "sqlite" else "SELECT setting_value FROM system_settings WHERE setting_key = %s;"
        rows = Database.execute_query(q, (key,))
        return rows[0]["setting_value"] if rows else default

    @classmethod
    def set(cls, key: str, value: str, description: Optional[str] = None) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        existing = cls.get(key)
        if existing is not None:
            q = "UPDATE system_settings SET setting_value = ?, updated_at = ? WHERE setting_key = ?;" if Database.get_active_engine() == "sqlite" else "UPDATE system_settings SET setting_value = %s, updated_at = %s WHERE setting_key = %s;"
            Database.execute_non_query(q, (value, now, key))
        else:
            q = "INSERT INTO system_settings (setting_key, setting_value, description, updated_at) VALUES (?, ?, ?, ?);" if Database.get_active_engine() == "sqlite" else "INSERT INTO system_settings (setting_key, setting_value, description, updated_at) VALUES (%s, %s, %s, %s);"
            Database.execute_non_query(q, (key, value, description, now))
