"""
ChainGuard Database Backup & Restore Service
Provides safe SQLite online backups, SHA-256 integrity verification,
backup validation, pre-restore preservation, and confirmation-guarded restoration.
"""

import os
import sqlite3
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from config import BASE_DIR
from database import Database
from models import ConnectionModel
from services.alert_center import SmartAlertCenter

BACKUP_DIR = Path(BASE_DIR) / "backups"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class BackupRestoreManager:
    """Manages SQLite database backups, validation, and safe restoration."""

    @classmethod
    def ensure_backup_dir(cls) -> Path:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        return BACKUP_DIR

    @classmethod
    def _resolve_target(cls, connection_id: int) -> Dict[str, Any]:
        profile = ConnectionModel.get_by_id(int(connection_id))
        if not profile:
            raise ValueError(f"Database connection ID {connection_id} not found.")
        if (profile.get("db_type") or "sqlite").lower() != "sqlite":
            raise ValueError("Database Backup & Restore supports SQLite database files.")
        file_path = profile.get("file_path") or ""
        if not file_path:
            raise ValueError("Selected connection does not specify a SQLite file path.")
        return profile

    @classmethod
    def create_backup(
        cls,
        connection_id: int,
        backup_type: str = "MANUAL",
        notes: str = "",
    ) -> Dict[str, Any]:
        """Creates a transactionally consistent backup of the selected SQLite database."""
        cls.ensure_backup_dir()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ts_slug = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:19]
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"

        profile = cls._resolve_target(connection_id)
        db_name = profile.get("database_name") or os.path.basename(profile["file_path"])
        src_path = Path(profile["file_path"])
        safe_stem = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in Path(db_name).stem)
        prefix = "prerestore_" if backup_type == "PRE_RESTORE" else ""
        backup_filename = f"{prefix}{safe_stem}_{ts_slug}.db"
        backup_path = BACKUP_DIR / backup_filename

        try:
            if not src_path.exists():
                raise FileNotFoundError(f"Source database file not found: {src_path}")

            # Open source read-only and copy via SQLite online backup API
            src_uri = src_path.resolve().as_uri() + "?mode=ro"
            src_conn = sqlite3.connect(src_uri, uri=True, timeout=10.0)
            dst_conn = sqlite3.connect(str(backup_path), timeout=10.0)
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()

            size_bytes = backup_path.stat().st_size
            checksum = _sha256_file(backup_path)

            Database.execute_non_query(
                f"""
                INSERT INTO database_backups (
                    connection_id, database_name, source_file_path, backup_filename,
                    backup_file_path, file_size_bytes, checksum_sha256, backup_type,
                    status, notes, created_at
                ) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph});
                """,
                (
                    int(connection_id),
                    db_name,
                    str(src_path),
                    backup_filename,
                    str(backup_path),
                    size_bytes,
                    checksum,
                    backup_type,
                    "COMPLETED",
                    notes or f"{backup_type} backup of {profile.get('name')}",
                    now,
                ),
            )
            row_id = Database.execute_query("SELECT MAX(id) AS max_id FROM database_backups;")[0]["max_id"]

            return {
                "id": row_id,
                "connection_id": int(connection_id),
                "connection_name": profile.get("name"),
                "database_name": db_name,
                "backup_filename": backup_filename,
                "backup_file_path": str(backup_path),
                "file_size_bytes": size_bytes,
                "checksum_sha256": checksum,
                "backup_type": backup_type,
                "status": "COMPLETED",
                "created_at": now,
            }
        except Exception as exc:
            if backup_path.exists():
                try:
                    backup_path.unlink()
                except Exception:
                    pass

            # Record failed backup attempt and raise Smart Alert
            try:
                Database.execute_non_query(
                    f"""
                    INSERT INTO database_backups (
                        connection_id, database_name, source_file_path, backup_filename,
                        backup_file_path, file_size_bytes, checksum_sha256, backup_type,
                        status, notes, created_at
                    ) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph});
                    """,
                    (
                        int(connection_id),
                        db_name,
                        str(src_path),
                        backup_filename,
                        str(backup_path),
                        0,
                        "",
                        backup_type,
                        "FAILED",
                        f"Backup failed: {exc}",
                        now,
                    ),
                )
            except Exception:
                pass

            SmartAlertCenter.raise_alert(
                alert_type="BACKUP_FAILED",
                severity="CRITICAL",
                title=f"Database Backup Failed: {db_name}",
                message=f"Backup operation failed for '{profile.get('name')}' ({src_path}): {exc}",
                source_entity=db_name,
            )
            raise

    @classmethod
    def list_backups(cls, connection_id: Optional[int] = None) -> List[Dict[str, Any]]:
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        if connection_id:
            rows = Database.execute_query(
                f"SELECT * FROM database_backups WHERE connection_id = {ph} ORDER BY id DESC;",
                (int(connection_id),),
            )
        else:
            rows = Database.execute_query("SELECT * FROM database_backups ORDER BY id DESC LIMIT 200;")
        for r in rows:
            r["file_exists"] = bool(r.get("backup_file_path") and os.path.exists(r["backup_file_path"]))
            r["file_size_kb"] = round((r.get("file_size_bytes") or 0) / 1024.0, 2)
        return rows

    @classmethod
    def get_backup(cls, backup_id: int) -> Optional[Dict[str, Any]]:
        ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
        rows = Database.execute_query(f"SELECT * FROM database_backups WHERE id = {ph};", (int(backup_id),))
        return rows[0] if rows else None

    @classmethod
    def validate_backup_file(cls, backup_path: Path, expected_sha256: Optional[str] = None) -> Dict[str, Any]:
        """Validates SQLite header, checksum (if provided), PRAGMA integrity_check, and user tables."""
        if not backup_path.exists() or not backup_path.is_file():
            return {"valid": False, "error": f"Backup file not found: {backup_path}"}

        size = backup_path.stat().st_size
        if size < 100:
            return {"valid": False, "error": "Backup file is empty or truncated (< 100 bytes)."}

        with open(backup_path, "rb") as f:
            header = f.read(16)
        if header != b"SQLite format 3\x00":
            return {"valid": False, "error": "Invalid SQLite file header. File is not a valid SQLite 3 database."}

        actual_sha = _sha256_file(backup_path)
        if expected_sha256 and actual_sha != expected_sha256:
            return {
                "valid": False,
                "error": "Backup checksum mismatch: file may have been corrupted or modified after creation.",
            }

        try:
            uri = backup_path.resolve().as_uri() + "?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=5.0)
            try:
                cur = conn.cursor()
                cur.execute("PRAGMA integrity_check;")
                res = cur.fetchone()
                if not res or str(res[0]).lower() != "ok":
                    return {"valid": False, "error": f"SQLite integrity check failed: {res}"}

                cur.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
                )
                tables = [r[0] for r in cur.fetchall()]
                if not tables:
                    return {"valid": False, "error": "Backup database contains zero user tables."}

                return {
                    "valid": True,
                    "size_bytes": size,
                    "checksum_sha256": actual_sha,
                    "tables": tables,
                    "table_count": len(tables),
                }
            finally:
                conn.close()
        except Exception as exc:
            return {"valid": False, "error": f"Failed to open or verify backup SQLite file: {exc}"}

    @classmethod
    def validate_backup_by_id(cls, backup_id: int) -> Dict[str, Any]:
        rec = cls.get_backup(backup_id)
        if not rec:
            raise ValueError(f"Backup record #{backup_id} not found.")
        return cls.validate_backup_file(Path(rec["backup_file_path"]), expected_sha256=rec.get("checksum_sha256"))

    @classmethod
    def restore_backup(
        cls,
        backup_id: int,
        confirm: bool = False,
        target_connection_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Restores a validated backup into the target database after:
        1. Requiring explicit user confirmation (confirm=True).
        2. Validating the backup file integrity and checksum.
        3. Preserving the current target database via a PRE_RESTORE backup.
        """
        if confirm is not True:
            raise ValueError("Explicit user confirmation is required before overwriting the target database.")

        rec = cls.get_backup(backup_id)
        if not rec:
            raise ValueError(f"Backup record #{backup_id} not found.")

        backup_path = Path(rec["backup_file_path"])
        validation = cls.validate_backup_file(backup_path, expected_sha256=rec.get("checksum_sha256"))
        if not validation["valid"]:
            SmartAlertCenter.raise_alert(
                alert_type="BACKUP_FAILED",
                severity="CRITICAL",
                title=f"Backup Validation Failed Before Restore (#{backup_id})",
                message=validation["error"],
                source_entity=rec.get("database_name", "Database"),
            )
            raise ValueError(f"Backup validation failed: {validation['error']}")

        target_conn_id = target_connection_id or rec.get("connection_id")
        target_path_str = rec.get("source_file_path")
        target_db_name = rec.get("database_name", "database.db")

        if target_conn_id:
            profile = cls._resolve_target(int(target_conn_id))
            target_path_str = profile["file_path"]
            target_db_name = profile.get("database_name") or os.path.basename(target_path_str)

        if not target_path_str:
            raise ValueError("Target database file path could not be determined.")

        target_path = Path(target_path_str)
        pre_restore_backup = None

        try:
            # Preserve existing database before performing restore
            if target_path.exists() and target_conn_id:
                pre_restore_backup = cls.create_backup(
                    connection_id=int(target_conn_id),
                    backup_type="PRE_RESTORE",
                    notes=f"Automatic safety backup before restoring from {rec['backup_filename']}",
                )

            target_path.parent.mkdir(parents=True, exist_ok=True)
            src_uri = backup_path.resolve().as_uri() + "?mode=ro"
            src_conn = sqlite3.connect(src_uri, uri=True, timeout=10.0)
            dst_conn = sqlite3.connect(str(target_path), timeout=10.0)
            try:
                src_conn.backup(dst_conn)
                dst_conn.commit()
            finally:
                dst_conn.close()
                src_conn.close()

            # Verify restored target passes integrity_check
            post_check = cls.validate_backup_file(target_path)
            if not post_check["valid"]:
                raise RuntimeError(f"Post-restore integrity check failed: {post_check['error']}")

            ph = "?" if Database.get_active_engine() == "sqlite" else "%s"
            Database.execute_non_query(
                f"UPDATE database_backups SET status = 'RESTORED' WHERE id = {ph};",
                (int(backup_id),),
            )

            SmartAlertCenter.raise_alert(
                alert_type="BACKUP_RESTORED",
                severity="INFO",
                title=f"Database Restored: {target_db_name}",
                message=(
                    f"Restored '{target_db_name}' from backup '{rec['backup_filename']}'. "
                    + (
                        f"Previous state preserved as '{pre_restore_backup['backup_filename']}'."
                        if pre_restore_backup
                        else ""
                    )
                ),
                source_entity=target_db_name,
            )

            return {
                "restored": True,
                "backup_id": int(backup_id),
                "backup_filename": rec["backup_filename"],
                "target_database": target_db_name,
                "target_path": str(target_path),
                "tables_restored": post_check["tables"],
                "pre_restore_backup": pre_restore_backup,
                "message": f"Successfully restored '{target_db_name}' from '{rec['backup_filename']}'.",
            }
        except Exception as exc:
            SmartAlertCenter.raise_alert(
                alert_type="BACKUP_FAILED",
                severity="CRITICAL",
                title=f"Database Restore Failed: {target_db_name}",
                message=f"Restore from '{rec['backup_filename']}' failed: {exc}",
                source_entity=target_db_name,
            )
            raise
