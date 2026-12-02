"""
ChainGuard Multi-Database Consistency Monitor & Resolver Engine
==============================================================
Orchestrates consistency monitoring between user-selected source and target databases.
Detects:
1. Missing records in target
2. Extra records in target
3. Column-level value mismatches
4. Duplicate records
5. Record count differences

Attaches rule-based Smart Issue Explanations and safe remediation SQL.
Supports applying reviewed fixes and persistent audit resolution logging.
"""

import time
from datetime import datetime
from typing import List, Dict, Any, Optional
from database import Database, ConnectionManager
from models import ConnectionModel, AuditModel, DiscrepancyModel, AlertModel
from reconciliation.primary_replica import PrimaryReplicaEngine
from reconciliation.explainer import AnomalyExplainer


def _escape_val(val: Any) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, (int, float)):
        return str(val)
    s = str(val).replace("'", "''")
    return f"'{s}'"


class MultiDatabaseMonitor:
    """Manages cross-database consistency checks between arbitrary connection profiles."""

    @classmethod
    def check_consistency(
        cls,
        source_conn_id: int,
        target_conn_id: int,
        table_name: str,
        primary_key: Optional[str] = None,
        compare_columns: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Runs consistency check between source_conn and target_conn on table_name.
        """
        # Resolve connection configs
        src_profile = ConnectionModel.get_by_id(source_conn_id)
        if not src_profile:
            raise ValueError(f"Source connection ID {source_conn_id} not found.")

        tgt_profile = ConnectionModel.get_by_id(target_conn_id)
        if not tgt_profile:
            raise ValueError(f"Target connection ID {target_conn_id} not found.")

        src_conn_config = {
            "db_type": src_profile.get("db_type", "sqlite"),
            "host": src_profile.get("host", "localhost"),
            "port": src_profile.get("port", 3306),
            "username": src_profile.get("username", "root"),
            "password": ConnectionModel.get_password(source_conn_id),
            "database_name": src_profile.get("database_name", ""),
            "file_path": src_profile.get("file_path", "")
        }

        tgt_conn_config = {
            "db_type": tgt_profile.get("db_type", "sqlite"),
            "host": tgt_profile.get("host", "localhost"),
            "port": tgt_profile.get("port", 3306),
            "username": tgt_profile.get("username", "root"),
            "password": ConnectionModel.get_password(target_conn_id),
            "database_name": tgt_profile.get("database_name", ""),
            "file_path": tgt_profile.get("file_path", "")
        }

        # Auto-detect primary key if not supplied
        if not primary_key:
            src_schema = ConnectionManager.inspect_table_schema(src_conn_config, table_name)
            pks = src_schema.get("primary_keys", [])
            if pks:
                primary_key = pks[0]
            else:
                cols = [c["name"] for c in src_schema.get("columns", [])]
                primary_key = cols[0] if cols else "id"

        # Execute primary-replica engine audit
        report = PrimaryReplicaEngine.run_audit(
            source_table=table_name,
            target_table=table_name,
            primary_key=primary_key,
            compare_columns=compare_columns,
            source_conn_config=src_conn_config,
            target_conn_config=tgt_conn_config,
            source_db_name=src_profile.get("name"),
            target_db_name=tgt_profile.get("name"),
        )

        # Enhance each discrepancy with full explanations and executable remediation SQL
        discrepancies = report.get("discrepancies", {})
        unified_findings: List[Dict[str, Any]] = []

        context = {
            "source_table": table_name,
            "target_table": table_name,
            "primary_key": primary_key,
            "source_db": src_profile.get("name"),
            "target_db": tgt_profile.get("name")
        }

        # 1. Missing Records
        for rec in discrepancies.get("missing", []):
            rec_id = str(rec.get(primary_key, "N/A"))
            expl = AnomalyExplainer.explain({
                "discrepancy_type": "MISSING",
                "table_name": table_name,
                "record_id": rec_id,
                "details": rec
            }, context)

            cols = [c for c in rec.keys() if c != "rowid"]
            cols_str = ", ".join(cols)
            vals_str = ", ".join([_escape_val(rec[c]) for c in cols])
            remediation_sql = f"INSERT INTO {table_name} ({cols_str}) VALUES ({vals_str});"

            finding = {
                "id": f"MISSING_{rec_id}",
                "category": "MISSING_IN_TARGET",
                "severity": "CRITICAL",
                "record_id": rec_id,
                "table_name": table_name,
                "source_db": src_profile.get("name"),
                "target_db": tgt_profile.get("name"),
                "summary": f"Record '{rec_id}' missing in target database '{tgt_profile.get('name')}'.",
                "details": rec,
                "source_value": "Record Exists",
                "target_value": "NOT FOUND",
                "explanation": expl,
                "suggested_sql": remediation_sql,
                "target_conn_id": target_conn_id
            }
            unified_findings.append(finding)

        # 2. Extra Records
        for rec in discrepancies.get("extra", []):
            rec_id = str(rec.get(primary_key, "N/A"))
            expl = AnomalyExplainer.explain({
                "discrepancy_type": "EXTRA",
                "table_name": table_name,
                "record_id": rec_id,
                "details": rec
            }, context)

            remediation_sql = f"DELETE FROM {table_name} WHERE {primary_key} = '{rec_id}';"

            finding = {
                "id": f"EXTRA_{rec_id}",
                "category": "EXTRA_IN_TARGET",
                "severity": "CRITICAL",
                "record_id": rec_id,
                "table_name": table_name,
                "source_db": src_profile.get("name"),
                "target_db": tgt_profile.get("name"),
                "summary": f"Extra phantom record '{rec_id}' found in target database.",
                "details": rec,
                "source_value": "NOT FOUND",
                "target_value": "Record Exists",
                "explanation": expl,
                "suggested_sql": remediation_sql,
                "target_conn_id": target_conn_id
            }
            unified_findings.append(finding)

        # 3. Column Value Mismatches
        for item in discrepancies.get("mismatched", []):
            rec_id = str(item.get("key", "N/A"))
            diffs = item.get("differences", [])
            diff_summary = "; ".join([f"{d['column']}: '{d['source_value']}' vs '{d['target_value']}'" for d in diffs])

            expl = AnomalyExplainer.explain({
                "discrepancy_type": "VALUE_MISMATCH",
                "table_name": table_name,
                "record_id": rec_id,
                "details": item
            }, context)

            set_clauses = [f"{d['column']} = {_escape_val(d['source_value'])}" for d in diffs]
            remediation_sql = f"UPDATE {table_name} SET {', '.join(set_clauses)} WHERE {primary_key} = '{rec_id}';"

            finding = {
                "id": f"MISMATCH_{rec_id}",
                "category": "VALUE_MISMATCH",
                "severity": "CRITICAL" if any("balance" in d["column"] or "status" in d["column"] for d in diffs) else "WARNING",
                "record_id": rec_id,
                "table_name": table_name,
                "source_db": src_profile.get("name"),
                "target_db": tgt_profile.get("name"),
                "summary": f"Field value mismatch on record '{rec_id}' ({diff_summary})",
                "differences": diffs,
                "source_value": ", ".join([f"{d['column']}={d['source_value']}" for d in diffs]),
                "target_value": ", ".join([f"{d['column']}={d['target_value']}" for d in diffs]),
                "explanation": expl,
                "suggested_sql": remediation_sql,
                "target_conn_id": target_conn_id
            }
            unified_findings.append(finding)

        # 4. Duplicate Records
        for dup in discrepancies.get("duplicates", []):
            rec_key = str(dup.get("key", "N/A"))
            count = dup.get("count", 2)
            location = dup.get("location", "target")
            target_profile_name = tgt_profile.get("name") if location == "target" else src_profile.get("name")

            expl = AnomalyExplainer.explain({
                "discrepancy_type": "DUPLICATE",
                "table_name": table_name,
                "record_id": rec_key,
                "details": dup
            }, context)

            remediation_sql = f"DELETE FROM {table_name} WHERE rowid NOT IN (SELECT min(rowid) FROM {table_name} WHERE {primary_key} = '{rec_key}') AND {primary_key} = '{rec_key}';"

            finding = {
                "id": f"DUP_{rec_key}",
                "category": "DUPLICATE_RECORD",
                "severity": "CRITICAL",
                "record_id": rec_key,
                "table_name": table_name,
                "source_db": src_profile.get("name"),
                "target_db": target_profile_name,
                "summary": f"Identifier '{rec_key}' duplicated {count} times in {location} database.",
                "details": dup,
                "source_value": f"{count} instances" if location == "source" else "1 instance",
                "target_value": f"{count} instances" if location == "target" else "1 instance",
                "explanation": expl,
                "suggested_sql": remediation_sql,
                "target_conn_id": target_conn_id if location == "target" else source_conn_id
            }
            unified_findings.append(finding)

        report["source_database"] = src_profile.get("name")
        report["target_database"] = tgt_profile.get("name")
        report["findings"] = unified_findings
        report["total_findings"] = len(unified_findings)

        return report

    @classmethod
    def apply_remediation_sql(
        cls,
        target_conn_id: int,
        sql_statement: str,
        discrepancy_ref: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Safely executes a reviewed remediation query on the target database and logs audit entry.
        """
        profile = ConnectionModel.get_by_id(target_conn_id)
        if not profile:
            raise ValueError(f"Target connection profile ID {target_conn_id} not found.")

        cleaned_sql = sql_statement.strip()
        upper_sql = cleaned_sql.upper()
        if any(upper_sql.startswith(cmd) for cmd in ["DROP", "TRUNCATE", "ALTER", "CREATE"]):
            raise ValueError("Destructive DDL statements (DROP, TRUNCATE, ALTER) are strictly prohibited.")

        conn_config = {
            "db_type": profile.get("db_type", "sqlite"),
            "host": profile.get("host", "localhost"),
            "port": profile.get("port", 3306),
            "username": profile.get("username", "root"),
            "password": ConnectionModel.get_password(target_conn_id),
            "database_name": profile.get("database_name", ""),
            "file_path": profile.get("file_path", "")
        }

        conn = ConnectionManager.get_connection_for_config(conn_config)
        rows_affected = 0
        try:
            if (conn_config.get("db_type") or "sqlite").lower() == "sqlite":
                cur = conn.cursor()
                cur.execute(cleaned_sql)
                rows_affected = cur.rowcount
                conn.commit()
            else:
                with conn.cursor() as cur:
                    rows_affected = cur.execute(cleaned_sql)
                conn.commit()
        finally:
            conn.close()

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        AuditModel.create({
            "audit_type": "resolution_applied",
            "name": f"Remediation Applied: {profile.get('name')}",
            "status": "COMPLETED",
            "start_time": now,
            "end_time": now,
            "duration_ms": 1,
            "source_info": {"target_database": profile.get("name"), "ref": discrepancy_ref},
            "target_info": {"sql": cleaned_sql, "rows_affected": rows_affected},
            "total_records": rows_affected,
            "matching_count": rows_affected,
            "missing_count": 0,
            "extra_count": 0,
            "duplicate_count": 0,
            "mismatch_count": 0,
            "integrity_violation_count": 0,
            "consistency_score": 100.0,
            "summary_json": {"status": "SUCCESS", "rows_affected": rows_affected, "sql": cleaned_sql}
        })

        return {
            "success": True,
            "database": profile.get("name"),
            "rows_affected": rows_affected,
            "executed_sql": cleaned_sql,
            "message": f"Successfully applied resolution to '{profile.get('name')}'. Affected rows: {rows_affected}."
        }
