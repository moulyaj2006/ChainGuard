"""
ChainGuard Query Performance Monitor Service
Tracks SQL execution durations, identifies slow queries against a configurable threshold,
inspects SQLite database file sizes, and provides a strict read-only SQL benchmarker.
"""

import os
import re
import time
import sqlite3
from pathlib import Path
from typing import Dict, Any, List, Optional
from config import Config
from database import Database, ConnectionManager, _record_query_metric, _sanitize_sql_preview
from models import ConnectionModel, SettingsModel


READ_ONLY_PRAGMAS = {
    "TABLE_INFO",
    "FOREIGN_KEY_LIST",
    "INDEX_LIST",
    "INDEX_INFO",
    "DATABASE_LIST",
    "TABLE_LIST",
    "INTEGRITY_CHECK",
    "QUICK_CHECK",
    "COMPILE_OPTIONS",
    "PAGE_COUNT",
    "PAGE_SIZE",
}

FORBIDDEN_SQL_TOKENS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "REPLACE",
    "ATTACH",
    "DETACH",
    "VACUUM",
    "REINDEX",
    "TRUNCATE",
    "GRANT",
    "REVOKE",
}


class QueryPerformanceMonitor:
    """Provides query latency telemetry, threshold management, DB sizes, and safe read-only SQL execution."""

    DEFAULT_THRESHOLD_MS = 50.0

    @classmethod
    def get_threshold_ms(cls) -> float:
        raw = SettingsModel.get("slow_query_threshold_ms", str(cls.DEFAULT_THRESHOLD_MS))
        try:
            val = float(raw)
            return val if val > 0 else cls.DEFAULT_THRESHOLD_MS
        except (TypeError, ValueError):
            return cls.DEFAULT_THRESHOLD_MS

    @classmethod
    def set_threshold_ms(cls, threshold_ms: float) -> float:
        val = float(threshold_ms)
        if val <= 0 or val > 600000:
            raise ValueError("Slow-query threshold must be between 0.1 ms and 600,000 ms.")
        SettingsModel.set(
            "slow_query_threshold_ms",
            str(round(val, 2)),
            "Threshold in milliseconds above which SQL queries are flagged as slow.",
        )
        # Re-evaluate is_slow flag on existing logs so historical view stays consistent with threshold
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        Database.execute_non_query(
            f"UPDATE query_performance_logs SET is_slow = CASE WHEN execution_time_ms >= {ph} THEN 1 ELSE 0 END, threshold_ms = {ph};",
            (val, val),
        )
        return round(val, 2)

    @classmethod
    def get_database_sizes(cls) -> List[Dict[str, Any]]:
        """Collects file sizes, table counts, and storage page metadata for monitored SQLite databases."""
        conns = ConnectionModel.list_all()
        seen_paths = set()
        results: List[Dict[str, Any]] = []

        candidates = []
        for c in conns:
            if (c.get("db_type") or "sqlite").lower() == "sqlite" and c.get("file_path"):
                candidates.append({
                    "connection_id": c["id"],
                    "name": c["name"],
                    "database_name": c.get("database_name") or os.path.basename(c["file_path"]),
                    "file_path": c["file_path"],
                    "role": "Monitored DB",
                })

        # Include ChainGuard internal system DB as well
        candidates.append({
            "connection_id": None,
            "name": "ChainGuard System Metadata DB",
            "database_name": os.path.basename(Config.SQLITE_PATH),
            "file_path": Config.SQLITE_PATH,
            "role": "System DB",
        })

        for item in candidates:
            fp = os.path.abspath(item["file_path"])
            if fp in seen_paths:
                continue
            seen_paths.add(fp)

            exists = os.path.exists(fp)
            size_bytes = os.path.getsize(fp) if exists else 0
            table_count = 0
            page_count = 0
            page_size = 0
            status = "connected" if exists else "missing"

            if exists:
                try:
                    uri = Path(fp).resolve().as_uri() + "?mode=ro"
                    conn = sqlite3.connect(uri, uri=True, timeout=3.0)
                    try:
                        cur = conn.cursor()
                        cur.execute(
                            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';"
                        )
                        table_count = cur.fetchone()[0]
                        cur.execute("PRAGMA page_count;")
                        page_count = cur.fetchone()[0]
                        cur.execute("PRAGMA page_size;")
                        page_size = cur.fetchone()[0]
                    finally:
                        conn.close()
                except Exception:
                    status = "error"

            results.append({
                "connection_id": item["connection_id"],
                "name": item["name"],
                "database_name": item["database_name"],
                "file_path": fp,
                "role": item["role"],
                "exists": exists,
                "status": status,
                "size_bytes": size_bytes,
                "size_kb": round(size_bytes / 1024.0, 2),
                "size_mb": round(size_bytes / (1024.0 * 1024.0), 4),
                "table_count": table_count,
                "page_count": page_count,
                "page_size": page_size,
            })

        return results

    @classmethod
    def get_dashboard_data(
        cls,
        database_filter: Optional[str] = None,
        slow_only: bool = False,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """Returns query performance KPIs, chart datasets, DB sizes, and recent query history."""
        threshold_ms = cls.get_threshold_ms()
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"

        clauses = []
        params = []
        if database_filter and database_filter.lower() not in ("all", ""):
            clauses.append(f"database_name = {ph}")
            params.append(database_filter.strip())
        if slow_only:
            clauses.append(f"execution_time_ms >= {ph}")
            params.append(threshold_ms)

        where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        logs = Database.execute_query(
            f"SELECT * FROM query_performance_logs{where_sql} ORDER BY id DESC LIMIT {int(limit)};",
            tuple(params) if params else None,
        )

        # Compute statistics across all matching logs (or last 500)
        all_logs = Database.execute_query(
            f"SELECT database_name, query_type, execution_time_ms, status, executed_at FROM query_performance_logs{where_sql} ORDER BY id DESC LIMIT 500;",
            tuple(params) if params else None,
        )

        durations = [float(r.get("execution_time_ms") or 0.0) for r in all_logs]
        total_queries = len(all_logs)
        slow_count = sum(1 for d in durations if d >= threshold_ms)
        avg_ms = round(sum(durations) / total_queries, 2) if total_queries else 0.0
        max_ms = round(max(durations), 2) if durations else 0.0
        min_ms = round(min(durations), 2) if durations else 0.0

        for r in logs:
            r["is_slow"] = 1 if float(r.get("execution_time_ms") or 0.0) >= threshold_ms else 0

        # Breakdown by database for bar chart
        by_db: Dict[str, List[float]] = {}
        for r in all_logs:
            dbn = r.get("database_name") or "unknown"
            by_db.setdefault(dbn, []).append(float(r.get("execution_time_ms") or 0.0))

        db_chart = [
            {
                "database": k,
                "count": len(v),
                "avg_ms": round(sum(v) / len(v), 2),
                "max_ms": round(max(v), 2),
                "slow_count": sum(1 for x in v if x >= threshold_ms),
            }
            for k, v in sorted(by_db.items())
        ]

        # Recent timeline series (last 20 queries chronological)
        timeline = [
            {
                "id": r.get("id"),
                "label": f"#{r.get('id')}",
                "ms": round(float(r.get("execution_time_ms") or 0.0), 2),
                "is_slow": float(r.get("execution_time_ms") or 0.0) >= threshold_ms,
                "database": r.get("database_name"),
            }
            for r in reversed(logs[:20])
        ]

        db_sizes = cls.get_database_sizes()
        total_storage_kb = round(sum(d["size_kb"] for d in db_sizes), 2)
        distinct_dbs = sorted({d["database_name"] for d in db_sizes} | set(by_db.keys()))

        return {
            "threshold_ms": threshold_ms,
            "stats": {
                "total_queries": total_queries,
                "slow_queries": slow_count,
                "avg_execution_ms": avg_ms,
                "max_execution_ms": max_ms,
                "min_execution_ms": min_ms,
                "total_storage_kb": total_storage_kb,
                "monitored_db_count": len(db_sizes),
            },
            "db_chart": db_chart,
            "timeline": timeline,
            "database_sizes": db_sizes,
            "database_options": distinct_dbs,
            "logs": logs,
        }

    @classmethod
    def validate_safe_readonly_sql(cls, sql: str) -> str:
        """
        Validates that user-provided SQL is strictly a single read-only SELECT / EXPLAIN / read PRAGMA statement.
        """
        if not sql or not isinstance(sql, str):
            raise ValueError("SQL query cannot be empty.")

        cleaned = sql.strip()
        # Strip trailing single semicolon
        if cleaned.endswith(";"):
            cleaned = cleaned[:-1].strip()
        if not cleaned:
            raise ValueError("SQL query cannot be empty.")

        # Reject multi-statement queries or SQL comments
        if ";" in cleaned:
            raise ValueError("Multiple SQL statements separated by ';' are not permitted.")
        if "--" in cleaned or "/*" in cleaned or "*/" in cleaned:
            raise ValueError("SQL comments (-- or /* */) are not allowed in monitored queries.")

        # Strip single-quoted string literals before keyword scanning
        no_strings = re.sub(r"'([^']|'')*'", "''", cleaned)
        tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", no_strings.upper())
        if not tokens:
            raise ValueError("Invalid SQL statement.")

        first = tokens[0]
        if first not in ("SELECT", "WITH", "EXPLAIN", "PRAGMA"):
            raise ValueError(
                f"Only read-only SELECT, WITH, EXPLAIN, or read-only PRAGMA queries are allowed (got '{first}')."
            )

        for tok in tokens:
            if tok in FORBIDDEN_SQL_TOKENS:
                raise ValueError(f"Write or DDL keyword '{tok}' is strictly prohibited in Query Performance Monitor.")

        if first == "PRAGMA":
            if "=" in no_strings:
                raise ValueError("Modifying PRAGMA settings is prohibited; only read-only PRAGMA inspection is allowed.")
            pragma_name = tokens[1] if len(tokens) > 1 else ""
            if pragma_name not in READ_ONLY_PRAGMAS:
                raise ValueError(f"PRAGMA '{pragma_name}' is not in the allowed read-only whitelist.")

        return cleaned

    @classmethod
    def execute_safe_query(cls, connection_id: int, sql: str, row_limit: int = 200) -> Dict[str, Any]:
        """Executes a validated read-only SQL query against a SQLite connection and logs performance."""
        validated_sql = cls.validate_safe_readonly_sql(sql)
        profile = ConnectionModel.get_by_id(int(connection_id))
        if not profile:
            raise ValueError(f"Database connection ID {connection_id} not found.")
        if (profile.get("db_type") or "sqlite").lower() != "sqlite":
            raise ValueError("Interactive safe query runner currently supports SQLite connections.")

        cfg = {
            "id": profile["id"],
            "name": profile["name"],
            "db_type": "sqlite",
            "database_name": profile.get("database_name") or os.path.basename(profile.get("file_path") or ""),
            "file_path": profile.get("file_path") or Config.SQLITE_PATH,
        }

        start = time.perf_counter()
        conn = ConnectionManager.get_connection_for_config(cfg, read_only=True)
        try:
            cur = conn.cursor()
            cur.execute(validated_sql)
            fetched = cur.fetchmany(row_limit + 1)
            truncated = len(fetched) > row_limit
            rows = [dict(r) for r in fetched[:row_limit]]
            columns = [desc[0] for desc in cur.description] if cur.description else (list(rows[0].keys()) if rows else [])
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)

            threshold_ms = cls.get_threshold_ms()
            q_type = validated_sql.split()[0].upper()
            _record_query_metric(
                database_name=cfg["database_name"],
                operation_name="Safe Read-Only Runner",
                query_type=f"SAFE_{q_type}",
                query_preview=_sanitize_sql_preview(validated_sql),
                execution_time_ms=elapsed_ms,
                rows_returned=len(rows),
                connection_id=cfg["id"],
            )

            return {
                "database_name": cfg["database_name"],
                "connection_name": cfg["name"],
                "query_preview": _sanitize_sql_preview(validated_sql),
                "execution_time_ms": elapsed_ms,
                "threshold_ms": threshold_ms,
                "is_slow": elapsed_ms >= threshold_ms,
                "columns": columns,
                "rows": rows,
                "row_count": len(rows),
                "truncated": truncated,
            }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 3)
            _record_query_metric(
                database_name=cfg["database_name"],
                operation_name="Safe Read-Only Runner",
                query_type="SAFE_QUERY",
                query_preview=_sanitize_sql_preview(validated_sql),
                execution_time_ms=elapsed_ms,
                rows_returned=0,
                connection_id=cfg["id"],
                status="ERROR",
                error_message=str(exc),
            )
            raise
        finally:
            conn.close()
