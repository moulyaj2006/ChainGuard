"""
ChainGuard Advanced Report Generator Service
Generates filtered consistency monitoring and data quality reports with
downloadable CSV and professional ReportLab PDF outputs.
"""

import io
import csv
import json
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
)
from database import Database
from models import AuditModel, DiscrepancyModel, ConnectionModel


def _safe_json(val: Any) -> Dict[str, Any]:
    if isinstance(val, dict):
        return val
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    return {}


class AdvancedReportGenerator:
    """Builds filtered consistency and data quality reports and exports CSV/PDF."""

    CONSISTENCY_TYPES = {"primary_replica", "cross_database", "resolution_applied"}
    QUALITY_TYPES = {"data_quality"}

    @classmethod
    def _normalize_audit_report(cls, audit: Dict[str, Any], include_issues: bool = False) -> Dict[str, Any]:
        src_info = _safe_json(audit.get("source_info"))
        tgt_info = _safe_json(audit.get("target_info"))
        summary_json = _safe_json(audit.get("summary_json"))

        audit_type = (audit.get("audit_type") or "primary_replica").lower()
        report_category = "data_quality" if audit_type == "data_quality" else "consistency"

        source_db = (
            src_info.get("database")
            or src_info.get("source_database")
            or src_info.get("target_database")
            or ("Local ChainGuard DB" if src_info.get("table") else "N/A")
        )
        target_db = (
            tgt_info.get("database")
            or tgt_info.get("target_database")
            or ("Local ChainGuard DB" if tgt_info.get("table") else "N/A")
        )
        if audit_type == "data_quality":
            target_db = source_db

        source_table = src_info.get("table") or ", ".join(src_info.get("entities", [])) or "N/A"
        target_table = tgt_info.get("table") or ", ".join(tgt_info.get("entities", [])) or source_table

        score = float(audit.get("consistency_score") or 0.0)
        total_checked = int(audit.get("total_records") or 0)
        matching = int(audit.get("matching_count") or 0)
        missing = int(audit.get("missing_count") or 0)
        extra = int(audit.get("extra_count") or 0)
        duplicates = int(audit.get("duplicate_count") or 0)
        mismatches = int(audit.get("mismatch_count") or 0)
        integrity_violations = int(audit.get("integrity_violation_count") or 0)

        if audit.get("status") == "FAILED":
            monitoring_status = "FAILED"
        elif score >= 95.0 and (missing + extra + duplicates + mismatches + integrity_violations) == 0:
            monitoring_status = "HEALTHY"
        elif score >= 75.0:
            monitoring_status = "WARNING"
        else:
            monitoring_status = "CRITICAL"

        item: Dict[str, Any] = {
            "audit_id": audit["id"],
            "name": audit.get("name") or f"Audit #{audit['id']}",
            "audit_type": audit_type,
            "report_type": report_category,
            "timestamp": audit.get("start_time") or audit.get("created_at") or "",
            "end_time": audit.get("end_time") or "",
            "duration_ms": int(audit.get("duration_ms") or 0),
            "execution_status": audit.get("status") or "COMPLETED",
            "monitoring_status": monitoring_status,
            "source_database": source_db,
            "target_database": target_db,
            "source_table": source_table,
            "target_table": target_table,
            "total_records_checked": total_checked,
            "matching_records": matching,
            "missing_records": missing,
            "extra_records": extra,
            "duplicate_records": duplicates,
            "mismatched_records": mismatches,
            "integrity_violations": integrity_violations,
            "consistency_score": round(score, 2),
            "summary": summary_json,
        }

        if include_issues:
            raw_issues = DiscrepancyModel.list_by_audit(audit["id"])
            formatted_issues = []
            for d in raw_issues:
                det = _safe_json(d.get("details") or d.get("details_json"))
                desc = (
                    det.get("reason")
                    or det.get("error")
                    or det.get("summary")
                    or (
                        f"Field differences: {', '.join(x.get('column', '') for x in det.get('differences', []))}"
                        if det.get("differences")
                        else ""
                    )
                    or f"{d.get('discrepancy_type', 'ISSUE')} on {d.get('table_name', '')} ({d.get('record_id', '')})"
                )
                formatted_issues.append({
                    "id": d.get("id"),
                    "type": d.get("discrepancy_type", "ISSUE"),
                    "severity": d.get("severity", "WARNING"),
                    "table_name": d.get("table_name", ""),
                    "record_id": d.get("record_id", ""),
                    "status": d.get("status", "OPEN"),
                    "description": desc,
                    "created_at": d.get("created_at", ""),
                })
            item["issues"] = formatted_issues
            item["issues_count"] = len(formatted_issues)

        return item

    @classmethod
    def list_reports(
        cls,
        report_type: Optional[str] = None,
        database_filter: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """Queries and filters audit records into structured report entries."""
        raw_audits = AuditModel.list_recent(limit=500)
        reports = [cls._normalize_audit_report(a, include_issues=False) for a in raw_audits]

        if report_type and report_type.lower() not in ("all", ""):
            rt = report_type.strip().lower()
            if rt == "consistency":
                reports = [r for r in reports if r["report_type"] == "consistency"]
            elif rt == "data_quality":
                reports = [r for r in reports if r["report_type"] == "data_quality"]
            else:
                reports = [r for r in reports if r["audit_type"] == rt]

        if database_filter and database_filter.lower() not in ("all", ""):
            db_q = database_filter.strip().lower()
            reports = [
                r
                for r in reports
                if db_q in r["source_database"].lower()
                or db_q in r["target_database"].lower()
                or db_q in r["name"].lower()
                or db_q in r["source_table"].lower()
                or db_q in r["target_table"].lower()
            ]

        if date_from:
            reports = [r for r in reports if (r["timestamp"][:10] >= date_from)]
        if date_to:
            reports = [r for r in reports if (r["timestamp"][:10] <= date_to)]

        reports = reports[:limit]

        # Collect distinct database names for dropdown filter
        conns = ConnectionModel.list_all()
        db_options = sorted(
            {c.get("name", "") for c in conns if c.get("name")}
            | {c.get("database_name", "") for c in conns if c.get("database_name")}
            | {r["source_database"] for r in reports if r["source_database"] != "N/A"}
        )

        aggregate = {
            "total_reports": len(reports),
            "consistency_reports": sum(1 for r in reports if r["report_type"] == "consistency"),
            "quality_reports": sum(1 for r in reports if r["report_type"] == "data_quality"),
            "avg_score": round(
                sum(r["consistency_score"] for r in reports) / len(reports), 2
            ) if reports else 100.0,
            "total_records_checked": sum(r["total_records_checked"] for r in reports),
            "total_issues_detected": sum(
                r["missing_records"]
                + r["extra_records"]
                + r["duplicate_records"]
                + r["mismatched_records"]
                + r["integrity_violations"]
                for r in reports
            ),
        }

        return {
            "reports": reports,
            "aggregate": aggregate,
            "database_options": db_options,
        }

    @classmethod
    def get_report_detail(cls, audit_id: int) -> Optional[Dict[str, Any]]:
        """Returns full report metadata and granular issue descriptions for an audit."""
        audit = AuditModel.get_by_id(audit_id)
        if not audit:
            return None
        return cls._normalize_audit_report(audit, include_issues=True)

    @classmethod
    def generate_csv_bytes(
        cls,
        audit_id: Optional[int] = None,
        report_type: Optional[str] = None,
        database_filter: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> Tuple[str, str]:
        """Generates a structured CSV report (single audit detailed OR filtered multi-report summary)."""
        output = io.StringIO()
        writer = csv.writer(output)

        if audit_id:
            detail = cls.get_report_detail(int(audit_id))
            if not detail:
                raise ValueError(f"Audit #{audit_id} not found.")

            writer.writerow(["ChainGuard Advanced Monitoring Report"])
            writer.writerow(["Audit ID", detail["audit_id"]])
            writer.writerow(["Report Name", detail["name"]])
            writer.writerow(["Report Type", detail["report_type"].upper()])
            writer.writerow(["Timestamp", detail["timestamp"]])
            writer.writerow(["Source Database", detail["source_database"]])
            writer.writerow(["Target Database", detail["target_database"]])
            writer.writerow(["Source Table", detail["source_table"]])
            writer.writerow(["Target Table", detail["target_table"]])
            writer.writerow(["Monitoring Status", detail["monitoring_status"]])
            writer.writerow(["Score (%)", detail["consistency_score"]])
            writer.writerow(["Total Records Checked", detail["total_records_checked"]])
            writer.writerow(["Matching Records", detail["matching_records"]])
            writer.writerow(["Missing Records", detail["missing_records"]])
            writer.writerow(["Extra Records", detail["extra_records"]])
            writer.writerow(["Duplicates", detail["duplicate_records"]])
            writer.writerow(["Mismatches", detail["mismatched_records"]])
            writer.writerow(["Integrity Violations", detail["integrity_violations"]])
            writer.writerow([])
            writer.writerow(["Issue ID", "Type", "Severity", "Table", "Record ID", "Status", "Description", "Timestamp"])
            for iss in detail.get("issues", []):
                writer.writerow([
                    iss["id"],
                    iss["type"],
                    iss["severity"],
                    iss["table_name"],
                    iss["record_id"],
                    iss["status"],
                    iss["description"],
                    iss["created_at"],
                ])
            filename = f"chainguard_advanced_report_{audit_id}_{int(datetime.now().timestamp())}.csv"
            return output.getvalue(), filename

        # Filtered summary export across reports
        listing = cls.list_reports(
            report_type=report_type,
            database_filter=database_filter,
            date_from=date_from,
            date_to=date_to,
            limit=500,
        )
        writer.writerow([
            "Audit_ID",
            "Report_Name",
            "Report_Type",
            "Source_Database",
            "Target_Database",
            "Source_Table",
            "Target_Table",
            "Records_Checked",
            "Matching",
            "Missing",
            "Extra",
            "Duplicates",
            "Mismatches",
            "Integrity_Violations",
            "Score_Pct",
            "Monitoring_Status",
            "Timestamp",
        ])
        for r in listing["reports"]:
            writer.writerow([
                r["audit_id"],
                r["name"],
                r["report_type"],
                r["source_database"],
                r["target_database"],
                r["source_table"],
                r["target_table"],
                r["total_records_checked"],
                r["matching_records"],
                r["missing_records"],
                r["extra_records"],
                r["duplicate_records"],
                r["mismatched_records"],
                r["integrity_violations"],
                r["consistency_score"],
                r["monitoring_status"],
                r["timestamp"],
            ])
        filename = f"chainguard_filtered_reports_{int(datetime.now().timestamp())}.csv"
        return output.getvalue(), filename

    @classmethod
    def generate_pdf_bytes(
        cls,
        audit_id: Optional[int] = None,
        report_type: Optional[str] = None,
        database_filter: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> Tuple[bytes, str]:
        """Generates a formatted binary PDF report using ReportLab."""
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=0.55 * inch,
            leftMargin=0.55 * inch,
            topMargin=0.55 * inch,
            bottomMargin=0.55 * inch,
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "CGTitle",
            parent=styles["Heading1"],
            fontSize=18,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=4,
        )
        subtitle_style = ParagraphStyle(
            "CGSubtitle",
            parent=styles["Normal"],
            fontSize=10,
            textColor=colors.HexColor("#475569"),
            spaceAfter=10,
        )
        section_style = ParagraphStyle(
            "CGSection",
            parent=styles["Heading2"],
            fontSize=12,
            textColor=colors.HexColor("#1E293B"),
            spaceBefore=10,
            spaceAfter=6,
        )
        cell_style = ParagraphStyle(
            "CGCell",
            parent=styles["Normal"],
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#1E293B"),
        )

        elements: List[Any] = []
        generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if audit_id:
            detail = cls.get_report_detail(int(audit_id))
            if not detail:
                raise ValueError(f"Audit #{audit_id} not found.")

            elements.append(Paragraph("ChainGuard — Monitoring & Integrity Report", title_style))
            elements.append(
                Paragraph(
                    f"<b>{detail['name']}</b> | Audit #{detail['audit_id']} | Generated {generated_at}",
                    subtitle_style,
                )
            )
            elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#4F46E5")))
            elements.append(Spacer(1, 10))

            meta_rows = [
                ["Report Type", detail["report_type"].replace("_", " ").title(), "Monitoring Status", detail["monitoring_status"]],
                ["Source Database", detail["source_database"], "Target Database", detail["target_database"]],
                ["Source Table", detail["source_table"], "Target Table", detail["target_table"]],
                ["Run Timestamp", detail["timestamp"], "Score", f"{detail['consistency_score']}%"],
            ]
            meta_tbl = Table(meta_rows, colWidths=[1.3 * inch, 2.2 * inch, 1.3 * inch, 2.2 * inch])
            meta_tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]))
            elements.append(meta_tbl)
            elements.append(Spacer(1, 12))

            elements.append(Paragraph("Verification Metrics Summary", section_style))
            metrics_data = [
                ["Checked", "Matching", "Missing", "Extra", "Duplicates", "Mismatches", "Integrity"],
                [
                    str(detail["total_records_checked"]),
                    str(detail["matching_records"]),
                    str(detail["missing_records"]),
                    str(detail["extra_records"]),
                    str(detail["duplicate_records"]),
                    str(detail["mismatched_records"]),
                    str(detail["integrity_violations"]),
                ],
            ]
            m_tbl = Table(metrics_data, colWidths=[1.0 * inch] * 7)
            m_tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]))
            elements.append(m_tbl)
            elements.append(Spacer(1, 14))

            issues = detail.get("issues", [])
            elements.append(Paragraph(f"Detected Issues & Findings ({len(issues)})", section_style))
            if not issues:
                elements.append(Paragraph("No discrepancies or quality issues detected in this run.", styles["Normal"]))
            else:
                issue_rows = [["ID", "Type", "Severity", "Table / Record", "Issue Description"]]
                for iss in issues[:100]:
                    issue_rows.append([
                        f"#{iss['id']}",
                        Paragraph(str(iss["type"]), cell_style),
                        str(iss["severity"]),
                        Paragraph(f"{iss['table_name']}<br/>{iss['record_id']}", cell_style),
                        Paragraph(str(iss["description"])[:220], cell_style),
                    ])
                i_tbl = Table(issue_rows, colWidths=[0.55 * inch, 1.15 * inch, 0.8 * inch, 1.45 * inch, 3.05 * inch], repeatRows=1)
                i_tbl.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]))
                elements.append(i_tbl)

            filename = f"chainguard_report_audit_{audit_id}.pdf"
        else:
            listing = cls.list_reports(
                report_type=report_type,
                database_filter=database_filter,
                date_from=date_from,
                date_to=date_to,
                limit=60,
            )
            agg = listing["aggregate"]
            elements.append(Paragraph("ChainGuard — Executive Monitoring Report", title_style))
            elements.append(
                Paragraph(
                    f"Filtered Summary | Generated {generated_at} | Filter: Type={report_type or 'All'}, Database={database_filter or 'All'}",
                    subtitle_style,
                )
            )
            elements.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#4F46E5")))
            elements.append(Spacer(1, 10))

            kpi_data = [
                ["Total Reports", "Consistency", "Data Quality", "Avg Score", "Records Checked", "Total Issues"],
                [
                    str(agg["total_reports"]),
                    str(agg["consistency_reports"]),
                    str(agg["quality_reports"]),
                    f"{agg['avg_score']}%",
                    str(agg["total_records_checked"]),
                    str(agg["total_issues_detected"]),
                ],
            ]
            k_tbl = Table(kpi_data, colWidths=[1.16 * inch] * 6)
            k_tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]))
            elements.append(k_tbl)
            elements.append(Spacer(1, 12))

            elements.append(Paragraph("Audit Runs Breakdown", section_style))
            rows = [["ID", "Type", "Source -> Target", "Checked", "Issues", "Score", "Status", "Timestamp"]]
            for r in listing["reports"]:
                issues_tot = (
                    r["missing_records"]
                    + r["extra_records"]
                    + r["duplicate_records"]
                    + r["mismatched_records"]
                    + r["integrity_violations"]
                )
                rows.append([
                    f"#{r['audit_id']}",
                    r["report_type"],
                    Paragraph(f"{r['source_database']} ({r['source_table']}) -> {r['target_database']}", cell_style),
                    str(r["total_records_checked"]),
                    str(issues_tot),
                    f"{r['consistency_score']}%",
                    r["monitoring_status"],
                    Paragraph(str(r["timestamp"]), cell_style),
                ])
            if len(rows) == 1:
                elements.append(Paragraph("No reports match the selected filters.", styles["Normal"]))
            else:
                r_tbl = Table(
                    rows,
                    colWidths=[0.45 * inch, 0.8 * inch, 2.1 * inch, 0.6 * inch, 0.55 * inch, 0.6 * inch, 0.8 * inch, 1.1 * inch],
                    repeatRows=1,
                )
                r_tbl.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]))
                elements.append(r_tbl)

            filename = f"chainguard_executive_reports_{int(datetime.now().timestamp())}.pdf"

        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes, filename
