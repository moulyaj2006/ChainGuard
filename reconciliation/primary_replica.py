"""
Mode 1: Primary–Replica Database Monitoring Engine
Detects missing, extra, duplicate, schema, primary-key, data-type,
and column-level value discrepancies between source and target replica databases.
"""

import time
from datetime import datetime
from typing import List, Dict, Any, Optional
from database import Database, ConnectionManager
from models import AuditModel, DiscrepancyModel, AlertModel
from reconciliation.base import normalize_value, values_are_equal


class PrimaryReplicaEngine:
    """Enterprise Primary–Replica Database Reconciliation Engine."""

    @classmethod
    def run_audit(
        cls,
        source_table: str = "primary_ledger",
        target_table: str = "replica_ledger",
        primary_key: str = "txn_id",
        compare_columns: Optional[List[str]] = None,
        source_conn_config: Optional[Dict[str, Any]] = None,
        target_conn_config: Optional[Dict[str, Any]] = None,
        batch_size: int = 1000,
        source_db_name: Optional[str] = None,
        target_db_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Executes a deep Primary–Replica consistency audit.
        Handles schema drift, data type mismatches, duplicates, and column value diffs.
        """
        start_time = time.perf_counter()
        timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 1. Resolve connection profiles
        src_conn = source_conn_config or {"db_type": Database.get_active_engine()}
        tgt_conn = target_conn_config or {"db_type": Database.get_active_engine()}

        # 2. Inspect schemas on both sides
        src_schema = ConnectionManager.inspect_table_schema(src_conn, source_table)
        tgt_schema = ConnectionManager.inspect_table_schema(tgt_conn, target_table)

        src_cols_dict = {c["name"]: c for c in src_schema.get("columns", [])}
        tgt_cols_dict = {c["name"]: c for c in tgt_schema.get("columns", [])}

        src_cols = list(src_cols_dict.keys())
        tgt_cols = list(tgt_cols_dict.keys())

        # Validate primary key presence
        if primary_key not in src_cols:
            raise ValueError(f"Primary key '{primary_key}' not found in source table '{source_table}'.")
        if primary_key not in tgt_cols:
            raise ValueError(f"Primary key '{primary_key}' not found in target table '{target_table}'.")

        # 3. Schema Differences Analysis
        missing_in_target_cols = [c for c in src_cols if c not in tgt_cols]
        extra_in_target_cols = [c for c in tgt_cols if c not in src_cols]
        common_cols = [c for c in src_cols if c in tgt_cols]

        # Primary Key Consistency check
        pk_mismatch = False
        if src_schema.get("primary_keys") and tgt_schema.get("primary_keys"):
            if set(src_schema["primary_keys"]) != set(tgt_schema["primary_keys"]):
                pk_mismatch = True

        # Data Type Inconsistencies check
        data_type_diffs = []
        for col in common_cols:
            s_type = (src_cols_dict[col].get("data_type") or "").upper()
            t_type = (tgt_cols_dict[col].get("data_type") or "").upper()
            if s_type and t_type and s_type != t_type:
                # Disregard trivial casing or int aliases
                if not (("INT" in s_type and "INT" in t_type) or ("CHAR" in s_type and "CHAR" in t_type)):
                    data_type_diffs.append({
                        "column": col,
                        "source_type": s_type,
                        "target_type": t_type
                    })

        schema_discrepancies = {
            "has_drift": bool(missing_in_target_cols or extra_in_target_cols or data_type_diffs or pk_mismatch),
            "missing_columns_in_target": missing_in_target_cols,
            "extra_columns_in_target": extra_in_target_cols,
            "data_type_mismatches": data_type_diffs,
            "primary_key_mismatch": pk_mismatch,
            "source_pk": src_schema.get("primary_keys", [primary_key]),
            "target_pk": tgt_schema.get("primary_keys", [primary_key])
        }

        # Determine active columns to compare
        if compare_columns:
            active_cols = [c for c in compare_columns if c in common_cols and c != primary_key]
        else:
            active_cols = [c for c in common_cols if c != primary_key]

        # 4. Duplicate Record Detection
        dup_query_src = f"SELECT `{primary_key}` as pk_val, COUNT(*) as cnt FROM `{source_table}` GROUP BY `{primary_key}` HAVING cnt > 1;" if src_conn.get("db_type") == "mysql" else f"SELECT \"{primary_key}\" as pk_val, COUNT(*) as cnt FROM \"{source_table}\" GROUP BY \"{primary_key}\" HAVING cnt > 1;"
        dup_query_tgt = f"SELECT `{primary_key}` as pk_val, COUNT(*) as cnt FROM `{target_table}` GROUP BY `{primary_key}` HAVING cnt > 1;" if tgt_conn.get("db_type") == "mysql" else f"SELECT \"{primary_key}\" as pk_val, COUNT(*) as cnt FROM \"{target_table}\" GROUP BY \"{primary_key}\" HAVING cnt > 1;"

        try:
            dups_src = ConnectionManager.execute_query(src_conn, dup_query_src)
        except Exception:
            dups_src = []
        try:
            dups_tgt = ConnectionManager.execute_query(tgt_conn, dup_query_tgt)
        except Exception:
            dups_tgt = []

        duplicates_list = []
        for d in dups_src:
            duplicates_list.append({"location": "source", "key": d.get("pk_val"), "count": d.get("cnt")})
        for d in dups_tgt:
            duplicates_list.append({"location": "target", "key": d.get("pk_val"), "count": d.get("cnt")})

        duplicates_detail = {
            "source_duplicates": dups_src,
            "target_duplicates": dups_tgt,
            "total_duplicates": len(dups_src) + len(dups_tgt)
        }

        # 5. Fetch Records in Batches & Index
        # Fetching records with primary key index
        source_rows = ConnectionManager.execute_query(src_conn, f"SELECT * FROM `{source_table}`;" if src_conn.get("db_type") == "mysql" else f"SELECT * FROM {source_table};")
        target_rows = ConnectionManager.execute_query(tgt_conn, f"SELECT * FROM `{target_table}`;" if tgt_conn.get("db_type") == "mysql" else f"SELECT * FROM {target_table};")

        source_dict: Dict[str, Dict[str, Any]] = {
            str(r[primary_key]): r for r in source_rows if primary_key in r
        }
        target_dict: Dict[str, Dict[str, Any]] = {
            str(r[primary_key]): r for r in target_rows if primary_key in r
        }

        source_keys = set(source_dict.keys())
        target_keys = set(target_dict.keys())

        # Missing in Target (present in Source, absent in Target)
        missing_keys = sorted(list(source_keys - target_keys))
        missing_records = [source_dict[k] for k in missing_keys]

        # Extra in Target (present in Target, absent in Source)
        extra_keys = sorted(list(target_keys - source_keys))
        extra_records = [target_dict[k] for k in extra_keys]

        # Common Keys: Value differences and exact matches
        common_keys = sorted(list(source_keys & target_keys))
        mismatched_records: List[Dict[str, Any]] = []
        matching_count = 0

        for key in common_keys:
            s_row = source_dict[key]
            t_row = target_dict[key]
            diffs = []

            for col in active_cols:
                s_val = s_row.get(col)
                t_val = t_row.get(col)

                if not values_are_equal(s_val, t_val):
                    diffs.append({
                        "column": col,
                        "source_value": s_val,
                        "target_value": t_val
                    })

            if diffs:
                mismatched_records.append({
                    "key": s_row.get(primary_key, key),
                    "primary_key_col": primary_key,
                    "source_record": s_row,
                    "target_record": t_row,
                    "differences": diffs
                })
            else:
                matching_count += 1

        # 6. Consistency Score Calculation
        total_unique = len(source_keys | target_keys)
        schema_penalty = len(missing_in_target_cols) + len(extra_in_target_cols) + len(data_type_diffs) + (2 if pk_mismatch else 0)
        duplicate_count = duplicates_detail["total_duplicates"]

        if total_unique > 0:
            score = round((matching_count / total_unique) * 100.0, 2)
        else:
            score = 100.0

        # 7. Resolution SQL generation (Compensatory DML)
        resolution_sql = cls._generate_resolution_sql(
            target_table=target_table,
            primary_key=primary_key,
            missing_records=missing_records,
            extra_records=extra_records,
            mismatched_records=mismatched_records
        )

        duration_ms = int((time.perf_counter() - start_time) * 1000)

        # 8. Report Assembly
        report = {
            "timestamp": timestamp_str,
            "engine": Database.get_active_engine(),
            "source_table": source_table,
            "target_table": target_table,
            "primary_key": primary_key,
            "compared_columns": active_cols,
            "duration_ms": duration_ms,
            "summary": {
                "total_source_records": len(source_rows),
                "total_target_records": len(target_rows),
                "total_unique_records": total_unique,
                "matching_count": matching_count,
                "missing_count": len(missing_records),
                "extra_count": len(extra_records),
                "mismatch_count": len(mismatched_records),
                "duplicate_count": duplicate_count,
                "schema_penalties": schema_penalty,
                "consistency_score": score,
                "is_consistent": bool(score == 100.0 and duplicate_count == 0 and schema_penalty == 0)
            },
            "discrepancies": {
                "missing": missing_records,
                "extra": extra_records,
                "mismatched": mismatched_records,
                "duplicates": duplicates_list,
                "schema": schema_discrepancies
            },
            "duplicate_details": duplicates_detail,
            "schema_drift": schema_discrepancies,
            "resolution_sql": resolution_sql
        }

        # 9. Persistent Audit Logging & Alert Generation
        try:
            audit_id = AuditModel.create({
                "audit_type": "primary_replica",
                "name": f"Reconciliation: {source_table} vs {target_table}",
                "status": "COMPLETED",
                "start_time": timestamp_str,
                "end_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "duration_ms": duration_ms,
                "source_info": {
                    "database": source_db_name or src_conn.get("database_name") or src_conn.get("name") or "Primary",
                    "table": source_table,
                    "count": len(source_rows),
                },
                "target_info": {
                    "database": target_db_name or tgt_conn.get("database_name") or tgt_conn.get("name") or "Replica",
                    "table": target_table,
                    "count": len(target_rows),
                },
                "total_records": total_unique,
                "matching_count": matching_count,
                "missing_count": len(missing_records),
                "extra_count": len(extra_records),
                "duplicate_count": duplicate_count,
                "mismatch_count": len(mismatched_records),
                "integrity_violation_count": schema_penalty,
                "consistency_score": score,
                "summary_json": report["summary"]
            })
            report["audit_id"] = audit_id

            # Save granular discrepancies
            disc_items = []
            for m in missing_records:
                disc_items.append({
                    "discrepancy_type": "MISSING",
                    "severity": "CRITICAL",
                    "table_name": target_table,
                    "record_id": m.get(primary_key),
                    "details": m
                })
            for e in extra_records:
                disc_items.append({
                    "discrepancy_type": "EXTRA",
                    "severity": "WARNING",
                    "table_name": target_table,
                    "record_id": e.get(primary_key),
                    "details": e
                })
            for mm in mismatched_records:
                disc_items.append({
                    "discrepancy_type": "VALUE_MISMATCH",
                    "severity": "CRITICAL",
                    "table_name": target_table,
                    "record_id": mm.get("key"),
                    "details": mm
                })

            DiscrepancyModel.record_many(audit_id, disc_items)

            # Generate alerts if critical or warning consistency issues found
            if len(missing_records) > 0 or len(mismatched_records) > 0 or len(extra_records) > 0 or duplicate_count > 0:
                sev = "CRITICAL" if (len(missing_records) > 0 or len(mismatched_records) > 0 or duplicate_count > 0) else "WARNING"
                AlertModel.create({
                    "audit_id": audit_id,
                    "alert_type": "PRIMARY_REPLICA_DRIFT",
                    "severity": sev,
                    "title": f"Replication Drift in `{target_table}`",
                    "message": (
                        f"Detected {len(missing_records)} missing, {len(extra_records)} extra, "
                        f"{len(mismatched_records)} mismatched, and {duplicate_count} duplicate records."
                    ),
                    "source_entity": f"{target_db_name or target_table}.{target_table}" if target_db_name else target_table
                })
            if schema_penalty > 0:
                AlertModel.create({
                    "audit_id": audit_id,
                    "alert_type": "SCHEMA_MISMATCH",
                    "severity": "WARNING",
                    "title": f"Schema Inconsistency on `{target_table}`",
                    "message": f"Found {schema_penalty} schema/type/PK differences.",
                    "source_entity": target_table
                })

            # Also maintain legacy audit_history for existing test compatibility
            cls._save_legacy_history(report)

        except Exception as e:
            print(f"Warning: Audit persistence note: {e}")

        return report

    @classmethod
    def _save_legacy_history(cls, report: Dict[str, Any]) -> None:
        """Records audit in legacy audit_history table for test compatibility."""
        s = report["summary"]
        Database.execute_non_query(
            """
            INSERT INTO audit_history (
                audit_timestamp, source_table, target_table,
                total_source, total_target, missing_count,
                extra_count, mismatch_count, match_count, consistency_score
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """ if Database.get_active_engine() == "sqlite" else """
            INSERT INTO audit_history (
                audit_timestamp, source_table, target_table,
                total_source, total_target, missing_count,
                extra_count, mismatch_count, match_count, consistency_score
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                report["timestamp"],
                report["source_table"],
                report["target_table"],
                s["total_source_records"],
                s["total_target_records"],
                s["missing_count"],
                s["extra_count"],
                s["mismatch_count"],
                s["matching_count"],
                s["consistency_score"]
            )
        )

    @classmethod
    def _generate_resolution_sql(
        cls,
        target_table: str,
        primary_key: str,
        missing_records: List[Dict[str, Any]],
        extra_records: List[Dict[str, Any]],
        mismatched_records: List[Dict[str, Any]]
    ) -> List[str]:
        """Generates exact compensatory SQL statements."""
        statements = []

        # INSERT missing rows into target
        for row in missing_records:
            cols = list(row.keys())
            col_list = ", ".join([f"`{c}`" for c in cols])
            vals = []
            for c in cols:
                v = row[c]
                if v is None:
                    vals.append("NULL")
                elif isinstance(v, (int, float)):
                    vals.append(str(v))
                else:
                    escaped = str(v).replace("'", "''")
                    vals.append(f"'{escaped}'")
            val_list = ", ".join(vals)
            statements.append(f"INSERT INTO `{target_table}` ({col_list}) VALUES ({val_list});")

        # DELETE extra rows from target
        for row in extra_records:
            pk_val = row[primary_key]
            pk_fmt = pk_val if isinstance(pk_val, (int, float)) else f"'{pk_val}'"
            statements.append(f"DELETE FROM `{target_table}` WHERE `{primary_key}` = {pk_fmt};")

        # UPDATE mismatched field values in target
        for item in mismatched_records:
            pk_val = item["key"]
            pk_fmt = pk_val if isinstance(pk_val, (int, float)) else f"'{pk_val}'"
            set_clauses = []
            for diff in item["differences"]:
                col = diff["column"]
                s_val = diff["source_value"]
                if s_val is None:
                    set_clauses.append(f"`{col}` = NULL")
                elif isinstance(s_val, (int, float)):
                    set_clauses.append(f"`{col}` = {s_val}")
                else:
                    escaped = str(s_val).replace("'", "''")
                    set_clauses.append(f"`{col}` = '{escaped}'")
            if set_clauses:
                statements.append(
                    f"UPDATE `{target_table}` SET {', '.join(set_clauses)} WHERE `{primary_key}` = {pk_fmt};"
                )

        return statements
