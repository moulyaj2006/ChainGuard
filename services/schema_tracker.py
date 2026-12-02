"""
ChainGuard Schema Evolution Tracker Service
Read-only inspection of SQLite database schemas using sqlite_master & PRAGMA commands.
Captures immutable schema snapshots and detects added/removed tables, added/removed columns,
data type changes, and constraint changes without ever modifying target schemas.
"""

import os
import re
import json
import hashlib
from datetime import datetime
from typing import Dict, Any, List, Optional
from database import Database, ConnectionManager
from models import ConnectionModel
from services.alert_center import SmartAlertCenter


def _extract_check_constraints(create_sql: Optional[str]) -> List[str]:
    """Extracts CHECK(...) clauses from a table DDL statement for comparison."""
    if not create_sql:
        return []
    matches = re.findall(r"CHECK\s*\(([^;]+?)\)", create_sql, flags=re.IGNORECASE)
    return sorted([" ".join(m.split()) for m in matches])


class SchemaEvolutionTracker:
    """Tracks database schema snapshots and structural evolution across time."""

    @classmethod
    def _get_sqlite_conn_config(cls, connection_id: int) -> Dict[str, Any]:
        profile = ConnectionModel.get_by_id(int(connection_id))
        if not profile:
            raise ValueError(f"Database connection ID {connection_id} not found.")
        if (profile.get("db_type") or "sqlite").lower() != "sqlite":
            raise ValueError("Schema Evolution Tracker supports SQLite databases via PRAGMA introspection.")
        file_path = profile.get("file_path") or ""
        if file_path and file_path != ":memory:" and not os.path.exists(file_path):
            SmartAlertCenter.raise_alert(
                alert_type="CONNECTION_FAILED",
                severity="CRITICAL",
                title=f"Database File Missing: {profile.get('name')}",
                message=f"Cannot inspect schema because SQLite file '{file_path}' does not exist.",
                source_entity=profile.get("database_name") or profile.get("name"),
            )
            raise FileNotFoundError(f"SQLite database file not found: {file_path}")
        return {
            "id": profile["id"],
            "name": profile.get("name"),
            "db_type": "sqlite",
            "database_name": profile.get("database_name") or os.path.basename(file_path),
            "file_path": file_path,
        }

    @classmethod
    def introspect_live_schema(cls, connection_id: int) -> Dict[str, Any]:
        """
        Inspects the live SQLite schema in strict read-only mode using sqlite_master and PRAGMAs.
        Never modifies target database schemas.
        """
        cfg = cls._get_sqlite_conn_config(connection_id)
        conn = ConnectionManager.get_connection_for_config(cfg, read_only=True)
        try:
            cur = conn.cursor()
            cur.execute(
                "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name ASC;"
            )
            table_rows = cur.fetchall()
            tables: Dict[str, Any] = {}

            for trow in table_rows:
                tname = trow["name"]
                create_sql = trow["sql"] or ""
                safe_tname = tname.replace('"', '""')

                cur.execute(f'PRAGMA table_info("{safe_tname}");')
                col_rows = cur.fetchall()
                columns: Dict[str, Any] = {}
                for c in col_rows:
                    columns[c["name"]] = {
                        "cid": c["cid"],
                        "name": c["name"],
                        "type": (c["type"] or "ANY").upper(),
                        "notnull": bool(c["notnull"]),
                        "default": c["dflt_value"],
                        "pk": int(c["pk"] or 0),
                    }

                cur.execute(f'PRAGMA foreign_key_list("{safe_tname}");')
                fk_list = [
                    {
                        "id": fk["id"],
                        "from": fk["from"],
                        "to_table": fk["table"],
                        "to_column": fk["to"],
                        "on_update": fk["on_update"],
                        "on_delete": fk["on_delete"],
                    }
                    for fk in cur.fetchall()
                ]

                cur.execute(f'PRAGMA index_list("{safe_tname}");')
                unique_cols = set()
                indexes = []
                for idx in cur.fetchall():
                    idx_name = idx["name"]
                    safe_idx = idx_name.replace('"', '""')
                    cur.execute(f'PRAGMA index_info("{safe_idx}");')
                    idx_cols = [ir["name"] for ir in cur.fetchall() if ir["name"]]
                    is_unique = bool(idx["unique"])
                    if is_unique and len(idx_cols) == 1:
                        unique_cols.add(idx_cols[0])
                    indexes.append({
                        "name": idx_name,
                        "unique": is_unique,
                        "columns": idx_cols,
                    })

                for cname, cinfo in columns.items():
                    cinfo["unique"] = cname in unique_cols

                tables[tname] = {
                    "table_name": tname,
                    "columns": columns,
                    "foreign_keys": fk_list,
                    "indexes": indexes,
                    "check_constraints": _extract_check_constraints(create_sql),
                }

            canonical = json.dumps(tables, sort_keys=True)
            schema_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            return {
                "connection_id": cfg["id"],
                "connection_name": cfg["name"],
                "database_name": cfg["database_name"],
                "table_count": len(tables),
                "schema_hash": schema_hash,
                "tables": tables,
            }
        finally:
            conn.close()

    @classmethod
    def compare_schemas(cls, prev_tables: Dict[str, Any], curr_tables: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Computes structured schema differences between two schema snapshots."""
        changes: List[Dict[str, Any]] = []
        prev_names = set(prev_tables.keys())
        curr_names = set(curr_tables.keys())

        # 1. Added Tables
        for tname in sorted(curr_names - prev_names):
            cols = list(curr_tables[tname].get("columns", {}).keys())
            changes.append({
                "change_type": "TABLE_ADDED",
                "table_name": tname,
                "column_name": None,
                "old_value": None,
                "new_value": f"{len(cols)} columns: {', '.join(cols)}",
                "severity": "INFO",
                "details": {"columns": cols},
            })

        # 2. Removed Tables
        for tname in sorted(prev_names - curr_names):
            cols = list(prev_tables[tname].get("columns", {}).keys())
            changes.append({
                "change_type": "TABLE_REMOVED",
                "table_name": tname,
                "column_name": None,
                "old_value": f"{len(cols)} columns: {', '.join(cols)}",
                "new_value": None,
                "severity": "CRITICAL",
                "details": {"removed_columns": cols},
            })

        # 3. Column & Constraint Differences on Common Tables
        for tname in sorted(prev_names & curr_names):
            p_tbl = prev_tables[tname]
            c_tbl = curr_tables[tname]
            p_cols = p_tbl.get("columns", {})
            c_cols = c_tbl.get("columns", {})

            p_col_names = set(p_cols.keys())
            c_col_names = set(c_cols.keys())

            for cname in sorted(c_col_names - p_col_names):
                cdef = c_cols[cname]
                changes.append({
                    "change_type": "COLUMN_ADDED",
                    "table_name": tname,
                    "column_name": cname,
                    "old_value": None,
                    "new_value": f"{cdef.get('type')} {'NOT NULL' if cdef.get('notnull') else 'NULLABLE'}",
                    "severity": "INFO",
                    "details": cdef,
                })

            for cname in sorted(p_col_names - c_col_names):
                pdef = p_cols[cname]
                changes.append({
                    "change_type": "COLUMN_REMOVED",
                    "table_name": tname,
                    "column_name": cname,
                    "old_value": f"{pdef.get('type')} {'NOT NULL' if pdef.get('notnull') else 'NULLABLE'}",
                    "new_value": None,
                    "severity": "CRITICAL",
                    "details": pdef,
                })

            for cname in sorted(p_col_names & c_col_names):
                pdef = p_cols[cname]
                cdef = c_cols[cname]

                # Data type change
                if (pdef.get("type") or "") != (cdef.get("type") or ""):
                    changes.append({
                        "change_type": "COLUMN_TYPE_CHANGED",
                        "table_name": tname,
                        "column_name": cname,
                        "old_value": pdef.get("type"),
                        "new_value": cdef.get("type"),
                        "severity": "WARNING",
                        "details": {"previous": pdef, "current": cdef},
                    })

                # Column-level constraint changes (NOT NULL, PK, UNIQUE, DEFAULT)
                p_constraints = []
                c_constraints = []
                if bool(pdef.get("pk")) != bool(cdef.get("pk")):
                    p_constraints.append(f"PK={bool(pdef.get('pk'))}")
                    c_constraints.append(f"PK={bool(cdef.get('pk'))}")
                if bool(pdef.get("notnull")) != bool(cdef.get("notnull")):
                    p_constraints.append("NOT NULL" if pdef.get("notnull") else "NULLABLE")
                    c_constraints.append("NOT NULL" if cdef.get("notnull") else "NULLABLE")
                if bool(pdef.get("unique")) != bool(cdef.get("unique")):
                    p_constraints.append(f"UNIQUE={bool(pdef.get('unique'))}")
                    c_constraints.append(f"UNIQUE={bool(cdef.get('unique'))}")
                if str(pdef.get("default")) != str(cdef.get("default")):
                    p_constraints.append(f"DEFAULT={pdef.get('default')}")
                    c_constraints.append(f"DEFAULT={cdef.get('default')}")

                if p_constraints or c_constraints:
                    changes.append({
                        "change_type": "COLUMN_CONSTRAINT_CHANGED",
                        "table_name": tname,
                        "column_name": cname,
                        "old_value": ", ".join(p_constraints),
                        "new_value": ", ".join(c_constraints),
                        "severity": "WARNING",
                        "details": {"previous": pdef, "current": cdef},
                    })

            # Table-level Foreign Key & CHECK constraint changes
            p_fks = json.dumps(p_tbl.get("foreign_keys", []), sort_keys=True)
            c_fks = json.dumps(c_tbl.get("foreign_keys", []), sort_keys=True)
            if p_fks != c_fks:
                changes.append({
                    "change_type": "FOREIGN_KEY_CHANGED",
                    "table_name": tname,
                    "column_name": None,
                    "old_value": f"{len(p_tbl.get('foreign_keys', []))} FK(s)",
                    "new_value": f"{len(c_tbl.get('foreign_keys', []))} FK(s)",
                    "severity": "WARNING",
                    "details": {
                        "previous_fks": p_tbl.get("foreign_keys", []),
                        "current_fks": c_tbl.get("foreign_keys", []),
                    },
                })

            p_chk = p_tbl.get("check_constraints", [])
            c_chk = c_tbl.get("check_constraints", [])
            if p_chk != c_chk:
                changes.append({
                    "change_type": "CHECK_CONSTRAINT_CHANGED",
                    "table_name": tname,
                    "column_name": None,
                    "old_value": "; ".join(p_chk) if p_chk else "None",
                    "new_value": "; ".join(c_chk) if c_chk else "None",
                    "severity": "WARNING",
                    "details": {"previous_checks": p_chk, "current_checks": c_chk},
                })

        return changes

    @classmethod
    def capture_snapshot(cls, connection_id: int, label: Optional[str] = None) -> Dict[str, Any]:
        """
        Captures a new schema snapshot, compares against the previous snapshot for that connection,
        persists any detected changes, and raises Smart Alerts if schema evolution occurred.
        """
        live = cls.introspect_live_schema(connection_id)
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"

        prev_rows = Database.execute_query(
            f"SELECT * FROM schema_snapshots WHERE connection_id = {ph} ORDER BY id DESC LIMIT 1;",
            (connection_id,),
        )
        prev_snapshot = prev_rows[0] if prev_rows else None

        snap_label = label or f"Snapshot {now}"
        Database.execute_non_query(
            f"""
            INSERT INTO schema_snapshots (
                connection_id, database_name, snapshot_label, schema_json,
                table_count, schema_hash, created_at
            ) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph});
            """,
            (
                connection_id,
                live["database_name"],
                snap_label,
                json.dumps(live["tables"]),
                live["table_count"],
                live["schema_hash"],
                now,
            ),
        )
        curr_id_row = Database.execute_query("SELECT MAX(id) AS max_id FROM schema_snapshots;")
        curr_snapshot_id = curr_id_row[0]["max_id"]

        detected_changes: List[Dict[str, Any]] = []
        if prev_snapshot:
            prev_tables = json.loads(prev_snapshot["schema_json"])
            detected_changes = cls.compare_schemas(prev_tables, live["tables"])
            for ch in detected_changes:
                Database.execute_non_query(
                    f"""
                    INSERT INTO schema_changes (
                        connection_id, previous_snapshot_id, current_snapshot_id,
                        change_type, table_name, column_name, old_value, new_value,
                        severity, details_json, detected_at
                    ) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph});
                    """,
                    (
                        connection_id,
                        prev_snapshot["id"],
                        curr_snapshot_id,
                        ch["change_type"],
                        ch["table_name"],
                        ch.get("column_name"),
                        ch.get("old_value"),
                        ch.get("new_value"),
                        ch.get("severity", "WARNING"),
                        json.dumps(ch.get("details", {})),
                        now,
                    ),
                )

            if detected_changes:
                has_crit = any(c["severity"] == "CRITICAL" for c in detected_changes)
                SmartAlertCenter.raise_alert(
                    alert_type="SCHEMA_CHANGE_DETECTED",
                    severity="CRITICAL" if has_crit else "WARNING",
                    title=f"Schema Evolution Detected in {live['database_name']}",
                    message=(
                        f"Detected {len(detected_changes)} schema change(s) comparing snapshot #{curr_snapshot_id} "
                        f"against #{prev_snapshot['id']}."
                    ),
                    source_entity=live["database_name"],
                )

        return {
            "snapshot_id": curr_snapshot_id,
            "previous_snapshot_id": prev_snapshot["id"] if prev_snapshot else None,
            "connection_id": connection_id,
            "database_name": live["database_name"],
            "snapshot_label": snap_label,
            "table_count": live["table_count"],
            "schema_hash": live["schema_hash"],
            "created_at": now,
            "changes_detected": len(detected_changes),
            "changes": detected_changes,
            "is_baseline": prev_snapshot is None,
        }

    @classmethod
    def list_snapshots(cls, connection_id: Optional[int] = None) -> List[Dict[str, Any]]:
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        if connection_id:
            rows = Database.execute_query(
                f"SELECT id, connection_id, database_name, snapshot_label, table_count, schema_hash, created_at "
                f"FROM schema_snapshots WHERE connection_id = {ph} ORDER BY id DESC;",
                (int(connection_id),),
            )
        else:
            rows = Database.execute_query(
                "SELECT id, connection_id, database_name, snapshot_label, table_count, schema_hash, created_at "
                "FROM schema_snapshots ORDER BY id DESC LIMIT 100;"
            )
        return rows

    @classmethod
    def list_changes(cls, connection_id: Optional[int] = None, limit: int = 100) -> List[Dict[str, Any]]:
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        if connection_id:
            rows = Database.execute_query(
                f"SELECT * FROM schema_changes WHERE connection_id = {ph} ORDER BY id DESC LIMIT {int(limit)};",
                (int(connection_id),),
            )
        else:
            rows = Database.execute_query(
                f"SELECT * FROM schema_changes ORDER BY id DESC LIMIT {int(limit)};"
            )
        for r in rows:
            if isinstance(r.get("details_json"), str):
                try:
                    r["details"] = json.loads(r["details_json"])
                except Exception:
                    r["details"] = {}
        return rows

    @classmethod
    def compare_snapshot_pair(
        cls,
        connection_id: int,
        previous_snapshot_id: Optional[int] = None,
        current_snapshot_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Compares two saved snapshots OR the latest saved snapshot against the live database schema.
        """
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        snaps = Database.execute_query(
            f"SELECT * FROM schema_snapshots WHERE connection_id = {ph} ORDER BY id DESC;",
            (int(connection_id),),
        )

        if previous_snapshot_id and current_snapshot_id:
            prev = next((s for s in snaps if s["id"] == int(previous_snapshot_id)), None)
            curr = next((s for s in snaps if s["id"] == int(current_snapshot_id)), None)
            if not prev or not curr:
                raise ValueError("Selected snapshot ID(s) not found for this database.")
            prev_tables = json.loads(prev["schema_json"])
            curr_tables = json.loads(curr["schema_json"])
            changes = cls.compare_schemas(prev_tables, curr_tables)
            return {
                "mode": "snapshot_to_snapshot",
                "previous_label": f"#{prev['id']} ({prev['created_at']})",
                "current_label": f"#{curr['id']} ({curr['created_at']})",
                "previous_tables": prev_tables,
                "current_tables": curr_tables,
                "changes": changes,
            }

        # Default: compare latest snapshot vs live schema
        live = cls.introspect_live_schema(int(connection_id))
        if not snaps:
            return {
                "mode": "no_baseline",
                "previous_label": "No baseline snapshot yet",
                "current_label": f"Live Schema ({live['database_name']})",
                "previous_tables": {},
                "current_tables": live["tables"],
                "changes": [],
            }

        latest = snaps[0]
        prev_tables = json.loads(latest["schema_json"])
        changes = cls.compare_schemas(prev_tables, live["tables"])
        return {
            "mode": "snapshot_to_live",
            "previous_snapshot_id": latest["id"],
            "previous_label": f"Snapshot #{latest['id']} ({latest['created_at']})",
            "current_label": f"Live Schema ({live['database_name']})",
            "previous_tables": prev_tables,
            "current_tables": live["tables"],
            "changes": changes,
        }
