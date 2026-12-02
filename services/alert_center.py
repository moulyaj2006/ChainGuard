"""
ChainGuard Smart Alert Center Service
Centralized alert generation, filtering, severity tracking, and read/resolved workflows.
"""

from typing import List, Dict, Any, Optional
from database import Database
from models import AlertModel


class SmartAlertCenter:
    """Manages persistent system alerts across all monitoring modules."""

    VALID_SEVERITIES = {"CRITICAL", "WARNING", "INFO"}
    VALID_STATUSES = {"UNRESOLVED", "READ", "REVIEWED", "ACKNOWLEDGED", "RESOLVED"}

    @classmethod
    def raise_alert(
        cls,
        alert_type: str,
        severity: str,
        title: str,
        message: str,
        source_entity: str = "System",
        audit_id: Optional[int] = None,
    ) -> int:
        """Creates and persists a structured alert in system_alerts."""
        sev = str(severity or "INFO").strip().upper()
        if sev == "INFORMATION":
            sev = "INFO"
        if sev not in cls.VALID_SEVERITIES:
            sev = "INFO"

        return AlertModel.create({
            "audit_id": audit_id,
            "alert_type": str(alert_type or "SYSTEM_EVENT").strip().upper(),
            "severity": sev,
            "title": str(title or "System Alert")[:200],
            "message": str(message or ""),
            "source_entity": str(source_entity or "System")[:100],
        })

    @classmethod
    def list_alerts(
        cls,
        severity: Optional[str] = None,
        alert_type: Optional[str] = None,
        status: Optional[str] = None,
        read_state: Optional[str] = None,
        limit: int = 200,
    ) -> Dict[str, Any]:
        """Lists alerts with optional filtering and returns summary statistics."""
        sev_f = severity.strip().upper() if severity and severity.strip().upper() != "ALL" else None
        if sev_f == "INFORMATION":
            sev_f = "INFO"
        type_f = alert_type.strip().upper() if alert_type and alert_type.strip().upper() != "ALL" else None
        status_f = status.strip().upper() if status and status.strip().upper() != "ALL" else None

        alerts = AlertModel.list_all(
            status_filter=status_f,
            severity_filter=sev_f,
            alert_type_filter=type_f,
            limit=limit,
        )

        if read_state == "UNREAD":
            alerts = [a for a in alerts if not a.get("is_read")]
        elif read_state == "READ":
            alerts = [a for a in alerts if a.get("is_read")]

        all_rows = AlertModel.list_all(limit=1000)
        summary = {
            "total": len(all_rows),
            "unread": sum(1 for a in all_rows if not a.get("is_read") and a.get("status") != "RESOLVED"),
            "unresolved": sum(1 for a in all_rows if a.get("status") == "UNRESOLVED"),
            "resolved": sum(1 for a in all_rows if a.get("status") == "RESOLVED"),
            "critical": sum(1 for a in all_rows if a.get("severity") == "CRITICAL" and a.get("status") != "RESOLVED"),
            "warning": sum(1 for a in all_rows if a.get("severity") == "WARNING" and a.get("status") != "RESOLVED"),
            "info": sum(1 for a in all_rows if a.get("severity") == "INFO" and a.get("status") != "RESOLVED"),
            "alert_types": sorted({a.get("alert_type", "UNKNOWN") for a in all_rows if a.get("alert_type")}),
        }

        return {
            "alerts": alerts,
            "summary": summary,
        }

    @classmethod
    def update_alert_status(cls, alert_id: int, action: str) -> Dict[str, Any]:
        """Marks an alert as READ, REVIEWED, or RESOLVED."""
        existing = AlertModel.get_by_id(alert_id)
        if not existing:
            raise ValueError(f"Alert #{alert_id} not found.")

        norm = str(action or "").strip().upper()
        if norm == "READ":
            AlertModel.mark_read(alert_id)
        elif norm in cls.VALID_STATUSES:
            AlertModel.update_status(alert_id, norm)
        else:
            raise ValueError(f"Unsupported alert status '{action}'.")

        updated = AlertModel.get_by_id(alert_id)
        return updated or existing

    @classmethod
    def mark_all_read(cls) -> int:
        """Marks all unread alerts as read."""
        return AlertModel.mark_all_read()
