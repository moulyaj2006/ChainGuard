"""
Database Connection and Abstraction Layer for ChainGuard
Provides unified access to MySQL, SQLite, and PostgreSQL with automatic fallback
and multi-database dynamic connection management.
"""

import os
import re
import time
import sqlite3
import threading
import pymysql
import pymysql.cursors
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from config import Config

_perf_local = threading.local()


def _sanitize_sql_preview(sql: str, max_len: int = 300) -> str:
    """Redacts sensitive tokens/credentials and truncates SQL for safe performance logging."""
    if not sql:
        return ""
    cleaned = " ".join(str(sql).split())
    cleaned = re.sub(
        r"(?i)(password|passwd|pwd|secret|token|api_key)\s*=\s*('[^']*'|\"[^\"]*\"|\S+)",
        r"\1=***",
        cleaned,
    )
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


def _record_query_metric(
    database_name: str,
    operation_name: str,
    query_type: str,
    query_preview: str,
    execution_time_ms: float,
    rows_returned: int = 0,
    connection_id: Optional[int] = None,
    status: str = "SUCCESS",
    error_message: Optional[str] = None,
) -> None:
    """Persists query timing metrics to query_performance_logs without recursing."""
    if getattr(_perf_local, "logging_active", False):
        return
    _perf_local.logging_active = True
    try:
        if not os.path.exists(Config.SQLITE_PATH):
            return
        conn = sqlite3.connect(Config.SQLITE_PATH, timeout=2.0)
        try:
            cur = conn.cursor()
            # Ensure target table exists before logging
            cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='query_performance_logs';"
            )
            if not cur.fetchone():
                return
            threshold_ms = 50.0
            cur.execute(
                "SELECT setting_value FROM system_settings WHERE setting_key='slow_query_threshold_ms';"
            )
            row = cur.fetchone()
            if row and row[0]:
                try:
                    threshold_ms = float(row[0])
                except (TypeError, ValueError):
                    threshold_ms = 50.0
            is_slow = 1 if execution_time_ms >= threshold_ms else 0
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                """
                INSERT INTO query_performance_logs (
                    connection_id, database_name, operation_name, query_type,
                    query_preview, execution_time_ms, rows_returned,
                    is_slow, threshold_ms, status, error_message, executed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    connection_id,
                    str(database_name or os.path.basename(Config.SQLITE_PATH)),
                    str(operation_name or "SQL Operation"),
                    str(query_type or "SELECT"),
                    _sanitize_sql_preview(query_preview),
                    round(float(execution_time_ms), 3),
                    int(rows_returned or 0),
                    is_slow,
                    threshold_ms,
                    status,
                    _sanitize_sql_preview(error_message, 250) if error_message else None,
                    now,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    except Exception:
        # Performance logging must never disrupt primary database operations
        pass
    finally:
        _perf_local.logging_active = False


class Database:
    """Unified internal database interface supporting MySQL and SQLite."""

    _active_engine: str = "sqlite"
    _connection_error: Optional[str] = None

    @classmethod
    def get_active_engine(cls) -> str:
        """Returns the currently active database engine ('mysql' or 'sqlite')."""
        return cls._active_engine

    @classmethod
    def get_connection_info(cls) -> Dict[str, Any]:
        """Returns metadata about the active connection for the dashboard header."""
        if cls._active_engine == "mysql":
            return {
                "engine": "mysql",
                "label": "MySQL 8.0",
                "host": Config.DB_HOST,
                "port": Config.DB_PORT,
                "database": Config.DB_NAME,
                "user": Config.DB_USER,
                "status": "connected",
                "warning": None
            }
        else:
            return {
                "engine": "sqlite",
                "label": "SQLite 3",
                "database": os.path.basename(Config.SQLITE_PATH),
                "path": Config.SQLITE_PATH,
                "status": "connected",
                "warning": cls._connection_error
            }

    @classmethod
    def _create_mysql_db_if_needed(cls):
        """Attempts to create the target MySQL database if it doesn't exist."""
        conn = pymysql.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            autocommit=True
        )
        try:
            with conn.cursor() as cursor:
                cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
        finally:
            conn.close()

    @classmethod
    def get_connection(cls):
        """
        Retrieves a database connection.
        If DB_TYPE is 'mysql', attempts MySQL connection.
        Falls back to SQLite if MySQL is unavailable or misconfigured.
        """
        if Config.DB_TYPE == "mysql":
            try:
                cls._create_mysql_db_if_needed()
                conn = pymysql.connect(
                    host=Config.DB_HOST,
                    port=Config.DB_PORT,
                    user=Config.DB_USER,
                    password=Config.DB_PASSWORD,
                    database=Config.DB_NAME,
                    cursorclass=pymysql.cursors.DictCursor,
                    autocommit=True
                )
                cls._active_engine = "mysql"
                cls._connection_error = None
                return conn
            except Exception as e:
                cls._active_engine = "sqlite"
                cls._connection_error = (
                    f"MySQL connection failed ({e}). Automatically running in SQLite fallback mode."
                )
                return cls._get_sqlite_connection()
        else:
            cls._active_engine = "sqlite"
            cls._connection_error = None
            return cls._get_sqlite_connection()

    @classmethod
    def _get_sqlite_connection(cls) -> sqlite3.Connection:
        """Returns an SQLite connection configured with Row factory."""
        conn = sqlite3.connect(Config.SQLITE_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    @classmethod
    def execute_query(cls, query: str, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """Executes a SELECT query and returns records as a list of dictionaries."""
        start = time.perf_counter()
        conn = cls.get_connection()
        db_label = Config.DB_NAME if cls._active_engine == "mysql" else os.path.basename(Config.SQLITE_PATH)
        try:
            if cls._active_engine == "mysql":
                with conn.cursor() as cursor:
                    cursor.execute(query, params or ())
                    result = cursor.fetchall()
                    rows = result if result is not None else []
            else:
                cursor = conn.cursor()
                cursor.execute(query, params or ())
                fetched = cursor.fetchall()
                rows = [dict(row) for row in fetched]
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            q_upper = (query or "").strip().upper()
            q_type = "PRAGMA" if q_upper.startswith("PRAGMA") else "SELECT"
            if "query_performance_logs" not in (query or ""):
                _record_query_metric(
                    database_name=db_label,
                    operation_name="Internal Query",
                    query_type=q_type,
                    query_preview=query,
                    execution_time_ms=elapsed_ms,
                    rows_returned=len(rows),
                )
            return rows
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            if "query_performance_logs" not in (query or ""):
                _record_query_metric(
                    database_name=db_label,
                    operation_name="Internal Query",
                    query_type="SELECT",
                    query_preview=query,
                    execution_time_ms=elapsed_ms,
                    rows_returned=0,
                    status="ERROR",
                    error_message=str(exc),
                )
            raise
        finally:
            conn.close()

    @classmethod
    def execute_non_query(cls, query: str, params: Optional[Tuple] = None) -> int:
        """Executes INSERT, UPDATE, DELETE queries and returns affected rows."""
        start = time.perf_counter()
        conn = cls.get_connection()
        db_label = Config.DB_NAME if cls._active_engine == "mysql" else os.path.basename(Config.SQLITE_PATH)
        try:
            if cls._active_engine == "mysql":
                with conn.cursor() as cursor:
                    affected = cursor.execute(query, params or ())
            else:
                cursor = conn.cursor()
                cursor.execute(query, params or ())
                conn.commit()
                affected = cursor.rowcount
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            q_upper = (query or "").strip().upper().split()[0] if (query or "").strip() else "DML"
            if "query_performance_logs" not in (query or ""):
                _record_query_metric(
                    database_name=db_label,
                    operation_name="Internal Write",
                    query_type=q_upper[:30],
                    query_preview=query,
                    execution_time_ms=elapsed_ms,
                    rows_returned=max(0, affected or 0),
                )
            return affected
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            if "query_performance_logs" not in (query or ""):
                _record_query_metric(
                    database_name=db_label,
                    operation_name="Internal Write",
                    query_type="DML",
                    query_preview=query,
                    execution_time_ms=elapsed_ms,
                    rows_returned=0,
                    status="ERROR",
                    error_message=str(exc),
                )
            raise
        finally:
            conn.close()

    @classmethod
    def list_tables(cls) -> List[str]:
        """Returns the list of tables available in the current database."""
        conn = cls.get_connection()
        try:
            if cls._active_engine == "mysql":
                with conn.cursor() as cursor:
                    cursor.execute("SHOW TABLES;")
                    rows = cursor.fetchall()
                    tables = []
                    for row in rows:
                        tables.append(list(row.values())[0])
                    return tables
            else:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
                return [row["name"] for row in cursor.fetchall()]
        finally:
            conn.close()

    @classmethod
    def get_columns(cls, table_name: str) -> List[str]:
        """Returns column names for a specified table."""
        safe_name = "".join([c for c in table_name if c.isalnum() or c == "_"])
        conn = cls.get_connection()
        try:
            if cls._active_engine == "mysql":
                with conn.cursor() as cursor:
                    cursor.execute(f"DESCRIBE `{safe_name}`;")
                    rows = cursor.fetchall()
                    return [row["Field"] for row in rows]
            else:
                cursor = conn.cursor()
                cursor.execute(f"PRAGMA table_info({safe_name});")
                rows = cursor.fetchall()
                return [row["name"] for row in rows]
        finally:
            conn.close()

    @classmethod
    def init_schema(cls) -> None:
        """Initializes tables from schema.sql for the active engine and seeds default rules."""
        schema_file = Path(__file__).resolve().parent / "schema.sql"
        if not schema_file.exists():
            return

        with open(schema_file, "r", encoding="utf-8") as f:
            sql_script = f.read()

        conn = cls.get_connection()
        try:
            if cls._active_engine == "mysql":
                with conn.cursor() as cursor:
                    for statement in sql_script.split(";"):
                        stmt = statement.strip()
                        if stmt:
                            try:
                                cursor.execute(stmt + ";")
                            except Exception:
                                pass
            else:
                cursor = conn.cursor()
                cursor.executescript(sql_script)
                conn.commit()
        finally:
            conn.close()

        # Migrate existing tables safely if upgrading an existing database
        cls._migrate_existing_tables()

        # Seed default business validation rules if not present
        cls._seed_default_validation_rules()
        cls._seed_default_connections_if_empty()
        cls._seed_default_settings()

    @classmethod
    def _migrate_existing_tables(cls) -> None:
        """Adds new columns safely to existing tables without altering existing records."""
        if cls._active_engine == "sqlite":
            conn = cls.get_connection()
            try:
                cur = conn.cursor()
                cur.execute("PRAGMA table_info(system_alerts);")
                existing_cols = {row["name"] for row in cur.fetchall()}
                if existing_cols:
                    if "is_read" not in existing_cols:
                        cur.execute("ALTER TABLE system_alerts ADD COLUMN is_read INTEGER DEFAULT 0;")
                    if "resolved_at" not in existing_cols:
                        cur.execute("ALTER TABLE system_alerts ADD COLUMN resolved_at VARCHAR(50);")
                    conn.commit()
            except Exception:
                pass
            finally:
                conn.close()

    @classmethod
    def _seed_default_settings(cls) -> None:
        """Seeds default application settings such as slow_query_threshold_ms."""
        try:
            existing = cls.execute_query(
                "SELECT setting_key FROM system_settings WHERE setting_key = ?;"
                if cls._active_engine == "sqlite" else
                "SELECT setting_key FROM system_settings WHERE setting_key = %s;",
                ("slow_query_threshold_ms",),
            )
            if not existing:
                now = time.strftime("%Y-%m-%d %H:%M:%S")
                q = (
                    "INSERT INTO system_settings (setting_key, setting_value, description, updated_at) VALUES (?, ?, ?, ?);"
                    if cls._active_engine == "sqlite"
                    else "INSERT INTO system_settings (setting_key, setting_value, description, updated_at) VALUES (%s, %s, %s, %s);"
                )
                cls.execute_non_query(
                    q,
                    (
                        "slow_query_threshold_ms",
                        "50",
                        "Threshold in milliseconds above which SQL queries are flagged as slow.",
                        now,
                    ),
                )
        except Exception:
            pass

    @classmethod
    def _seed_default_validation_rules(cls) -> None:
        """Ensures default cross-database validation rules are pre-populated."""
        rules = [
            (
                "RULE_FK_ORDERS_CUSTOMER",
                "Order Customer Foreign Key Reference",
                "Ensures every order references an active, existing customer record.",
                "referential",
                '{"source_table": "ec_orders", "source_col": "customer_id", "target_table": "ec_customers", "target_col": "customer_id"}',
                "CRITICAL",
                1
            ),
            (
                "RULE_FK_ITEMS_PRODUCT",
                "Order Item Product Reference",
                "Ensures line items in orders map to valid products in catalog.",
                "referential",
                '{"source_table": "ec_order_items", "source_col": "product_id", "target_table": "ec_products", "target_col": "product_id"}',
                "CRITICAL",
                1
            ),
            (
                "RULE_FIN_ORDER_PAYMENT_MATCH",
                "Order Total vs Payment Amount Equality",
                "Verifies that recorded payments match order grand total within currency tolerance.",
                "financial",
                '{"order_table": "ec_orders", "payment_table": "ec_payments", "tolerance": 0.01}',
                "CRITICAL",
                1
            ),
            (
                "RULE_STATE_COMPLETED_PAID",
                "Completed Order Settlement Verification",
                "Validates that orders marked COMPLETED have settled payments. Excludes PENDING orders.",
                "workflow",
                '{"order_status": "COMPLETED", "required_payment_status": "SETTLED"}',
                "CRITICAL",
                1
            ),
            (
                "RULE_INV_STOCK_RESERVED",
                "Inventory Stock Ledger Balancing",
                "Verifies that inventory reserved quantities correspond accurately to unfulfilled orders.",
                "inventory",
                '{"inventory_table": "ec_inventory", "product_table": "ec_products"}',
                "WARNING",
                1
            ),
            (
                "RULE_DUP_TXN_DETECTION",
                "Duplicate Transaction Detection",
                "Identifies duplicate payments or repeated transaction keys in databases.",
                "duplicates",
                '{"tables": ["ec_payments", "primary_ledger", "replica_ledger"]}',
                "WARNING",
                1
            )
        ]

        for rule in rules:
            existing = cls.execute_query(
                "SELECT id FROM system_validation_rules WHERE rule_code = ?;"
                if cls._active_engine == "sqlite" else
                "SELECT id FROM system_validation_rules WHERE rule_code = %s;",
                (rule[0],)
            )
            if not existing:
                now = time.strftime("%Y-%m-%d %H:%M:%S")
                param = (rule[0], rule[1], rule[2], rule[3], rule[4], rule[5], rule[6], now)
                q = """
                    INSERT INTO system_validation_rules (rule_code, name, description, rule_type, parameters_json, severity, is_enabled, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """ if cls._active_engine == "sqlite" else """
                    INSERT INTO system_validation_rules (rule_code, name, description, rule_type, parameters_json, severity, is_enabled, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                """
                cls.execute_non_query(q, param)

    @classmethod
    def _seed_default_connections_if_empty(cls) -> None:
        """Seeds default connection profiles for Primary Ledger and Replica Ledger."""
        existing = cls.execute_query("SELECT id FROM system_connections LIMIT 1;")
        if not existing:
            now = time.strftime("%Y-%m-%d %H:%M:%S")
            conns = [
                ("Primary Source Node (Ledger)", "sqlite", "localhost", 3306, "root", "", "chainguard.db", Config.SQLITE_PATH, "connected", now),
                ("Replica Target Node (Ledger)", "sqlite", "localhost", 3306, "root", "", "chainguard.db", Config.SQLITE_PATH, "connected", now),
                ("E-Commerce Microservices Node", "sqlite", "localhost", 3306, "root", "", "chainguard.db", Config.SQLITE_PATH, "connected", now)
            ]
            for c in conns:
                param = (c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7], c[8], c[9], None, now)
                q = """
                    INSERT INTO system_connections (name, db_type, host, port, username, password_enc, database_name, file_path, status, last_tested, error_message, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """ if cls._active_engine == "sqlite" else """
                    INSERT INTO system_connections (name, db_type, host, port, username, password_enc, database_name, file_path, status, last_tested, error_message, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
                """
                cls.execute_non_query(q, param)


class ConnectionManager:
    """
    Manages multi-database connectivity across SQLite, MySQL, and PostgreSQL.
    Provides schema inspection, live connection testing, and query routing.
    """

    @classmethod
    def test_connection(
        cls,
        db_type: str,
        host: str = "localhost",
        port: int = 3306,
        username: str = "root",
        password: str = "",
        database_name: str = "",
        file_path: str = ""
    ) -> Dict[str, Any]:
        """
        Performs a live connection test to the target database and measures latency.
        Returns latency in milliseconds, server version, and status.
        """
        db_type = (db_type or "sqlite").strip().lower()
        start = time.perf_counter()

        if db_type == "sqlite":
            path = file_path if file_path else Config.SQLITE_PATH
            try:
                if file_path and file_path != ":memory:" and not os.path.exists(path):
                    raise FileNotFoundError(f"SQLite database file not found: {path}")
                conn = sqlite3.connect(path, timeout=5.0)
                cur = conn.cursor()
                cur.execute("SELECT sqlite_version();")
                ver = cur.fetchone()[0]
                conn.close()
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                return {
                    "success": True,
                    "engine": "sqlite",
                    "version": f"SQLite {ver}",
                    "latency_ms": latency_ms,
                    "message": f"Successfully connected to SQLite database ({latency_ms} ms)"
                }
            except Exception as e:
                return {
                    "success": False,
                    "engine": "sqlite",
                    "error": str(e),
                    "message": f"SQLite connection failed: {e}"
                }

        elif db_type == "mysql":
            try:
                conn = pymysql.connect(
                    host=host or "localhost",
                    port=int(port) if port else 3306,
                    user=username or "root",
                    password=password,
                    database=database_name or None,
                    connect_timeout=5,
                    cursorclass=pymysql.cursors.DictCursor
                )
                with conn.cursor() as cursor:
                    cursor.execute("SELECT VERSION() as ver;")
                    ver = cursor.fetchone()["ver"]
                conn.close()
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                return {
                    "success": True,
                    "engine": "mysql",
                    "version": f"MySQL {ver}",
                    "latency_ms": latency_ms,
                    "message": f"Successfully connected to MySQL database ({latency_ms} ms)"
                }
            except Exception as e:
                return {
                    "success": False,
                    "engine": "mysql",
                    "error": str(e),
                    "message": f"MySQL connection failed: {e}"
                }

        elif db_type == "postgresql":
            # Attempt psycopg2 connection
            try:
                import psycopg2
                conn = psycopg2.connect(
                    host=host or "localhost",
                    port=int(port) if port else 5432,
                    user=username or "postgres",
                    password=password,
                    dbname=database_name or "postgres",
                    connect_timeout=5
                )
                cur = conn.cursor()
                cur.execute("SELECT version();")
                ver = cur.fetchone()[0]
                conn.close()
                latency_ms = round((time.perf_counter() - start) * 1000, 2)
                return {
                    "success": True,
                    "engine": "postgresql",
                    "version": ver.split()[1] if ver else "PostgreSQL",
                    "latency_ms": latency_ms,
                    "message": f"Successfully connected to PostgreSQL database ({latency_ms} ms)"
                }
            except ModuleNotFoundError:
                return {
                    "success": False,
                    "engine": "postgresql",
                    "error": "DriverNotInstalled",
                    "message": "PostgreSQL driver (psycopg2) is not installed in the environment."
                }
            except Exception as e:
                return {
                    "success": False,
                    "engine": "postgresql",
                    "error": str(e),
                    "message": f"PostgreSQL connection failed: {e}"
                }
        else:
            return {
                "success": False,
                "error": f"Unsupported database type: {db_type}"
            }

    @classmethod
    def get_connection_for_config(cls, conn_config: Dict[str, Any], read_only: bool = False):
        """Returns a connection object based on a connection configuration dictionary."""
        db_type = (conn_config.get("db_type") or "sqlite").lower()

        if db_type == "sqlite":
            explicit_path = conn_config.get("file_path")
            path = explicit_path or Config.SQLITE_PATH
            if explicit_path and explicit_path != ":memory:" and not os.path.exists(path):
                raise FileNotFoundError(f"SQLite database file not found: {path}")
            if read_only and path != ":memory:":
                uri = Path(path).resolve().as_uri() + "?mode=ro"
                conn = sqlite3.connect(uri, uri=True, timeout=5.0)
            else:
                conn = sqlite3.connect(path, timeout=5.0)
            conn.row_factory = sqlite3.Row
            return conn
        elif db_type == "mysql":
            return pymysql.connect(
                host=conn_config.get("host", "localhost"),
                port=int(conn_config.get("port", 3306)),
                user=conn_config.get("username", "root"),
                password=conn_config.get("password", ""),
                database=conn_config.get("database_name", ""),
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=True
            )
        elif db_type == "postgresql":
            import psycopg2
            import psycopg2.extras
            return psycopg2.connect(
                host=conn_config.get("host", "localhost"),
                port=int(conn_config.get("port", 5432)),
                user=conn_config.get("username", "postgres"),
                password=conn_config.get("password", ""),
                dbname=conn_config.get("database_name", "postgres"),
                cursor_factory=psycopg2.extras.DictCursor
            )
        raise ValueError(f"Unsupported database engine: {db_type}")

    @classmethod
    def execute_query(cls, conn_config: Dict[str, Any], query: str, params: Optional[Tuple] = None) -> List[Dict[str, Any]]:
        """Executes a query on a specified database connection profile and records execution timing."""
        start = time.perf_counter()
        db_type = (conn_config.get("db_type") or "sqlite").lower()
        db_label = conn_config.get("database_name") or conn_config.get("name") or os.path.basename(conn_config.get("file_path") or Config.SQLITE_PATH)
        conn_id = conn_config.get("id")
        conn = cls.get_connection_for_config(conn_config)
        try:
            if db_type == "sqlite":
                cursor = conn.cursor()
                cursor.execute(query, params or ())
                rows = cursor.fetchall()
                result = [dict(r) for r in rows]
            elif db_type == "mysql":
                with conn.cursor() as cursor:
                    cursor.execute(query, params or ())
                    rows = cursor.fetchall()
                    result = rows if rows is not None else []
            elif db_type == "postgresql":
                with conn.cursor() as cursor:
                    cursor.execute(query, params or ())
                    rows = cursor.fetchall()
                    result = [dict(r) for r in rows] if rows else []
            else:
                result = []

            elapsed_ms = (time.perf_counter() - start) * 1000.0
            q_upper = (query or "").strip().upper()
            q_type = "PRAGMA" if q_upper.startswith("PRAGMA") else "SELECT"
            _record_query_metric(
                database_name=db_label,
                operation_name="Target Node Query",
                query_type=q_type,
                query_preview=query,
                execution_time_ms=elapsed_ms,
                rows_returned=len(result),
                connection_id=conn_id,
            )
            return result
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            _record_query_metric(
                database_name=db_label,
                operation_name="Target Node Query",
                query_type="SELECT",
                query_preview=query,
                execution_time_ms=elapsed_ms,
                rows_returned=0,
                connection_id=conn_id,
                status="ERROR",
                error_message=str(exc),
            )
            raise
        finally:
            conn.close()

    @classmethod
    def list_tables(cls, conn_config: Dict[str, Any]) -> List[str]:
        """Lists tables present in a specific connection target."""
        db_type = (conn_config.get("db_type") or "sqlite").lower()
        conn = cls.get_connection_for_config(conn_config)
        try:
            if db_type == "sqlite":
                cur = conn.cursor()
                cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
                return [r["name"] for r in cur.fetchall()]
            elif db_type == "mysql":
                with conn.cursor() as cur:
                    cur.execute("SHOW TABLES;")
                    rows = cur.fetchall()
                    return [list(r.values())[0] for r in rows]
            elif db_type == "postgresql":
                with conn.cursor() as cur:
                    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public';")
                    return [r[0] for r in cur.fetchall()]
        finally:
            conn.close()

    @classmethod
    def inspect_table_schema(cls, conn_config: Dict[str, Any], table_name: str) -> Dict[str, Any]:
        """
        Inspects table columns, data types, primary keys, and foreign keys.
        Returns a rich metadata dictionary for the Schema Analyzer.
        """
        db_type = (conn_config.get("db_type") or "sqlite").lower()
        safe_name = "".join([c for c in table_name if c.isalnum() or c == "_"])
        conn = cls.get_connection_for_config(conn_config)

        columns = []
        primary_keys = []
        foreign_keys = []
        row_count = 0

        try:
            if db_type == "sqlite":
                cur = conn.cursor()
                cur.execute(f"PRAGMA table_info({safe_name});")
                for row in cur.fetchall():
                    col_name = row["name"]
                    col_type = row["type"]
                    is_pk = bool(row["pk"])
                    is_null = not bool(row["notnull"])
                    if is_pk:
                        primary_keys.append(col_name)
                    columns.append({
                        "name": col_name,
                        "data_type": col_type,
                        "is_primary_key": is_pk,
                        "is_nullable": is_null,
                        "default_value": row["dflt_value"]
                    })

                # Foreign keys
                cur.execute(f"PRAGMA foreign_key_list({safe_name});")
                for fk in cur.fetchall():
                    foreign_keys.append({
                        "from_column": fk["from"],
                        "to_table": fk["table"],
                        "to_column": fk["to"]
                    })

                # Row count
                try:
                    cur.execute(f"SELECT COUNT(*) as cnt FROM {safe_name};")
                    row_count = cur.fetchone()["cnt"]
                except Exception:
                    pass

            elif db_type == "mysql":
                with conn.cursor() as cur:
                    cur.execute(f"DESCRIBE `{safe_name}`;")
                    for row in cur.fetchall():
                        col_name = row["Field"]
                        col_type = row["Type"]
                        is_pk = row["Key"] == "PRI"
                        is_null = row["Null"] == "YES"
                        if is_pk:
                            primary_keys.append(col_name)
                        columns.append({
                            "name": col_name,
                            "data_type": col_type,
                            "is_primary_key": is_pk,
                            "is_nullable": is_null,
                            "default_value": row["Default"]
                        })

                    try:
                        cur.execute(f"SELECT COUNT(*) as cnt FROM `{safe_name}`;")
                        row_count = cur.fetchone()["cnt"]
                    except Exception:
                        pass

            return {
                "table_name": table_name,
                "engine": db_type,
                "row_count": row_count,
                "primary_keys": primary_keys,
                "columns": columns,
                "foreign_keys": foreign_keys
            }
        finally:
            conn.close()
