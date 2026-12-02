"""
Generates the complete academic DBMS Mini-Project Report for ChainGuard
in both Microsoft Word (.docx) and PDF (.pdf) formats, matching the
Sahyadri College of Engineering & Management V Sem B.E. (CSE) template.

Outputs saved in ChainGuard/docs/:
- ChainGuard_DBMS_Mini_Project_Report.docx
- ChainGuard_DBMS_Mini_Project_Report.pdf
"""

import os
from pathlib import Path
from PIL import Image as PILImage

# python-docx imports
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

# ReportLab imports
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    PageTemplate,
    Frame,
    NextPageTemplate,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image as RLImage,
    Preformatted,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)


# =====================================================================
# REPORT CONTENT DATA (100% SPECIFIC TO CHAINGUARD)
# =====================================================================

PROJECT_TITLE = "ChainGuard – Database Consistency and Integrity Monitoring System"
SHORT_TITLE = "ChainGuard"
COLLEGE_NAME = "SAHYADRI"
COLLEGE_FULL = "COLLEGE OF ENGINEERING & MANAGEMENT"
COLLEGE_SUB = "(An Autonomous Institution)"
COLLEGE_ADDR = "Adyar, Mangaluru – 575007"
DEPT_NAME = "DEPARTMENT OF COMPUTER SCIENCE & ENGINEERING"
COURSE_NAME = "DBMS LABORATORY WITH MINI PROJECT"

STUDENT_1_NAME = "[Student Name 1]"
STUDENT_1_USN = "[USN 1]"
STUDENT_2_NAME = "[Student Name 2]"
STUDENT_2_USN = "[USN 2]"
GUIDE_NAME = "[Guide Name]"
HOD_NAME = "Dr. Mustafa Basthikodi"
PRINCIPAL_NAME = "Dr. S. S. Injaganeri"

ABSTRACT_TEXT = (
    "ChainGuard – Database Consistency and Integrity Monitoring System is a web-based enterprise "
    "database monitoring and diagnostics platform developed to ensure data consistency, structural "
    "reliability, and operational integrity across distributed relational databases. Modern software "
    "systems rely on primary–replica setups, staging pipelines, and decoupled microservice tables "
    "where replication lag, partial transactions, malformed ingestion payloads, and uncoordinated "
    "schema edits silently introduce data drift. ChainGuard addresses this challenge by providing "
    "multi-database connection management, primary–replica reconciliation, cross-database business-rule "
    "validation, automated data quality auditing, rule-based anomaly explanation with safe compensatory "
    "SQL remediation, filtered PDF/CSV reporting, schema evolution tracking, transactionally safe "
    "SQLite backup and restoration, a smart alert center, query performance monitoring, and an "
    "interactive database dependency mapper. "
    "The platform is built using Python 3 and Flask on the backend, HTML5, CSS3, and Vanilla "
    "JavaScript with interactive SVG visualization on the frontend, ReportLab for formatted PDF "
    "reporting, and SQLite 3 (with MySQL 8.x support via PyMySQL) as the relational storage engine. "
    "The system metadata database (chainguard.db) and monitored banking/e-commerce testbeds comprise "
    "over twenty relational tables governed by primary keys, foreign keys, UNIQUE, NOT NULL, and CHECK "
    "constraints, demonstrating core DBMS principles including E-R modelling, ER-to-relational mapping, "
    "normalization up to BCNF, SQL PRAGMA metadata introspection, online backup APIs, and transactional "
    "audit persistence."
)

ACK_PARAS = [
    f"It is with great satisfaction and gratitude that we submit this Mini Project Report on "
    f"“{PROJECT_TITLE.upper()}”. We have completed it as part of the V semester {COURSE_NAME} "
    f"of Bachelor of Engineering in Computer Science & Engineering of Visvesvaraya Technological University, Belagavi.",
    f"We are profoundly indebted to our guide, {GUIDE_NAME}, Assistant Professor, Department of "
    f"Computer Science & Engineering, for innumerable acts of timely advice, technical guidance, "
    f"and encouragement throughout this project.",
    f"We express our sincere gratitude to {HOD_NAME}, HOD & Professor, Department of Computer Science & "
    f"Engineering, for his invaluable support and guidance.",
    f"We sincerely thank {PRINCIPAL_NAME}, Principal, Sahyadri College of Engineering & Management, "
    f"who has been a constant source of inspiration.",
    "Finally, we express our heartfelt thanks to our family and friends for their wishes, encouragement, "
    "and moral support throughout the completion of this work.",
]

TABLE_2_1_ENTITIES = [
    ("SYSTEM_CONNECTIONS", "id, name, db_type, host, port, username, password_enc, database_name, file_path, status, last_tested, error_message, created_at"),
    ("SYSTEM_RELATIONSHIPS", "id, name, source_conn_id, source_table, source_column, target_conn_id, target_table, target_column, relationship_type, description, is_active, created_at"),
    ("SYSTEM_VALIDATION_RULES", "id, rule_code, name, description, rule_type, parameters_json, severity, is_enabled, created_at"),
    ("SYSTEM_AUDITS", "id, audit_type, name, status, start_time, end_time, duration_ms, source_info, target_info, total_records, matching_count, missing_count, extra_count, duplicate_count, mismatch_count, integrity_violation_count, consistency_score, summary_json, created_at"),
    ("SYSTEM_DISCREPANCIES", "id, audit_id, discrepancy_type, severity, table_name, record_id, details_json, status, resolution_note, created_at"),
    ("SYSTEM_ALERTS", "id, audit_id, alert_type, severity, title, message, source_entity, status, is_read, resolved_at, created_at"),
    ("SCHEMA_SNAPSHOTS", "id, connection_id, database_name, snapshot_label, schema_json, table_count, schema_hash, created_at"),
    ("SCHEMA_CHANGES", "id, connection_id, previous_snapshot_id, current_snapshot_id, change_type, table_name, column_name, old_value, new_value, severity, details_json, detected_at"),
    ("DATABASE_BACKUPS", "id, connection_id, database_name, source_file_path, backup_filename, backup_file_path, file_size_bytes, checksum_sha256, backup_type, status, notes, created_at"),
    ("QUERY_PERFORMANCE_LOGS", "id, connection_id, database_name, operation_name, query_type, query_preview, execution_time_ms, rows_returned, is_slow, threshold_ms, status, error_message, executed_at"),
    ("SYSTEM_SETTINGS", "setting_key, setting_value, description, updated_at"),
    ("PRIMARY_LEDGER & REPLICA_LEDGER", "txn_id, account_id, customer_name, amount, currency, status, created_at"),
    ("CUSTOMERS (bank_primary.db)", "customer_id, full_name, email, phone, kyc_status, created_at"),
    ("ACCOUNTS (bank_primary.db)", "account_id, customer_id, account_type, balance, currency, status, updated_at"),
    ("TRANSACTIONS (bank_primary.db)", "txn_id, account_id, amount, txn_type, status, timestamp"),
    ("EMPLOYEES (bank_primary.db)", "employee_id, full_name, department, role, email, status"),
    ("INCOMING_TRANSACTIONS (bank_transactions.db)", "txn_ref, account_ref, customer_ref, amount, currency, txn_channel, sender_email, status, received_at"),
    ("CUSTOMER_STAGING (bank_transactions.db)", "staging_id, full_name, email, phone, national_id, kyc_status, submitted_at"),
    ("EC_CUSTOMERS", "customer_id, name, email, tier, status, created_at"),
    ("EC_PRODUCTS", "product_id, sku, name, unit_price, stock_quantity, status, created_at"),
    ("EC_ORDERS", "order_id, customer_id, order_date, total_amount, order_status, created_at"),
    ("EC_ORDER_ITEMS", "item_id, order_id, product_id, quantity, unit_price, item_total"),
    ("EC_PAYMENTS", "payment_id, order_id, payment_amount, payment_status, payment_method, payment_date"),
    ("EC_INVENTORY", "inventory_id, product_id, quantity_available, quantity_reserved, last_updated"),
    ("EC_SHIPMENTS", "shipment_id, order_id, tracking_number, shipment_status, shipped_date"),
]

TABLE_2_2_RELS = [
    ("1", "CAPTURES", "SYSTEM_CONNECTIONS – SCHEMA_SNAPSHOTS", "1 : N", "schema_snapshots.connection_id (FK)"),
    ("2", "DETECTS", "SCHEMA_SNAPSHOTS – SCHEMA_CHANGES", "1 : N", "schema_changes.previous_snapshot_id, current_snapshot_id (FK)"),
    ("3", "BACKS UP", "SYSTEM_CONNECTIONS – DATABASE_BACKUPS", "1 : N", "database_backups.connection_id (FK)"),
    ("4", "EXECUTES", "SYSTEM_CONNECTIONS – QUERY_PERFORMANCE_LOGS", "1 : N", "query_performance_logs.connection_id (FK)"),
    ("5", "RECORDS", "SYSTEM_AUDITS – SYSTEM_DISCREPANCIES", "1 : N", "system_discrepancies.audit_id (FK)"),
    ("6", "TRIGGERS", "SYSTEM_AUDITS – SYSTEM_ALERTS", "1 : N", "system_alerts.audit_id (FK)"),
    ("7", "LINKS", "SYSTEM_CONNECTIONS – SYSTEM_RELATIONSHIPS", "1 : N", "source_conn_id, target_conn_id (logical FK)"),
    ("8", "OWNS", "CUSTOMERS – ACCOUNTS (bank_primary.db)", "1 : N", "accounts.customer_id (FK)"),
    ("9", "RECORDS", "ACCOUNTS – TRANSACTIONS (bank_primary.db)", "1 : N", "transactions.account_id (FK)"),
    ("10", "PLACES", "EC_CUSTOMERS – EC_ORDERS", "1 : N", "ec_orders.customer_id (logical FK)"),
    ("11", "CONTAINS", "EC_ORDERS – EC_ORDER_ITEMS", "1 : N", "ec_order_items.order_id (logical FK)"),
    ("12", "LINKS", "EC_PRODUCTS – EC_ORDER_ITEMS", "1 : N", "ec_order_items.product_id (logical FK)"),
    ("13", "PAID BY", "EC_ORDERS – EC_PAYMENTS", "1 : N", "ec_payments.order_id (logical FK)"),
    ("14", "TRACKS", "EC_PRODUCTS – EC_INVENTORY", "1 : 1", "ec_inventory.product_id (logical FK)"),
    ("15", "SHIPPED IN", "EC_ORDERS – EC_SHIPMENTS", "1 : N", "ec_shipments.order_id (logical FK)"),
]

TABLE_2_3_FKS = [
    ("schema_snapshots.connection_id", "system_connections.id", "CASCADE", "Snapshots removed when connection profile is deleted"),
    ("schema_changes.connection_id", "system_connections.id", "CASCADE", "Change history removed with its connection"),
    ("schema_changes.previous_snapshot_id", "schema_snapshots.id", "SET NULL", "Change log preserved if older baseline snapshot is pruned"),
    ("schema_changes.current_snapshot_id", "schema_snapshots.id", "CASCADE", "Change entry removed if target snapshot is removed"),
    ("database_backups.connection_id", "system_connections.id", "SET NULL", "Backup history retained even if connection profile is deleted"),
    ("query_performance_logs.connection_id", "system_connections.id", "SET NULL", "Latency telemetry retained when connection is removed"),
    ("accounts.customer_id", "customers.customer_id", "NO ACTION", "Prevents orphaned accounts in bank_primary.db"),
    ("transactions.account_id", "accounts.account_id", "NO ACTION", "Prevents orphaned transactions in bank_primary.db"),
    ("system_discrepancies.audit_id", "system_audits.id", "Application", "Links granular findings to parent audit run"),
    ("system_alerts.audit_id", "system_audits.id", "Application", "Links operational alerts to triggering audit run"),
]

TABLE_3_2_NORM = [
    ("SYSTEM_CONNECTIONS", "Yes", "Yes", "Yes", "Yes", "id is primary key; atomic attributes"),
    ("SYSTEM_RELATIONSHIPS", "Yes", "Yes", "Yes", "Yes", "Single PK id; no transitive dependency"),
    ("SYSTEM_VALIDATION_RULES", "Yes", "Yes", "Yes", "Yes", "id and rule_code are candidate keys"),
    ("SYSTEM_AUDITS", "Yes", "Yes", "Yes*", "Yes*", "consistency_score stored for fast dashboard queries"),
    ("SYSTEM_DISCREPANCIES", "Yes", "Yes", "Yes", "Yes", "Atomic finding records keyed by id"),
    ("SYSTEM_ALERTS", "Yes", "Yes", "Yes", "Yes", "Single PK id; normalized severity & status"),
    ("SCHEMA_SNAPSHOTS", "Yes", "Yes", "Yes", "Yes", "schema_json stores immutable serialized snapshot"),
    ("SCHEMA_CHANGES", "Yes", "Yes", "Yes", "Yes", "Single PK id; references snapshot IDs via FKs"),
    ("DATABASE_BACKUPS", "Yes", "Yes", "Yes", "Yes", "id and backup_filename are candidate keys"),
    ("QUERY_PERFORMANCE_LOGS", "Yes", "Yes", "Yes*", "Yes*", "is_slow derived against threshold_ms for fast filtering"),
    ("SYSTEM_SETTINGS", "Yes", "Yes", "Yes", "Yes", "setting_key is single-attribute PK"),
    ("CUSTOMERS / ACCOUNTS / TRANSACTIONS", "Yes", "Yes", "Yes", "Yes", "Strict 3NF/BCNF banking core with FKs"),
    ("EC_CUSTOMERS / EC_PRODUCTS / EC_ORDERS", "Yes", "Yes", "Yes", "Yes", "Strict 3NF/BCNF e-commerce schema"),
    ("EC_ORDER_ITEMS", "Yes", "Yes", "Yes*", "Yes*", "item_total = quantity * unit_price (controlled)"),
]

TABLE_4_2_APIS = [
    ("Status & Dashboard", "GET /api/status, /api/dashboard/stats, /api/tables", "Connection health, KPI metrics, table catalog"),
    ("Connections", "GET/POST /api/connections, POST /test, GET /<id>/tables, /schema", "Manage, ping-test, and introspect SQLite/MySQL nodes"),
    ("Consistency Monitor", "POST /api/monitor/check, /api/audit, /api/reconciliation/*", "Detect missing, extra, mismatched, and duplicate rows"),
    ("Data Quality", "POST /api/quality/check", "Scan NULLs, duplicate keys, invalid emails, negative bounds"),
    ("Explainer & Fixes", "POST /api/discrepancies/explain, POST /api/resolution/apply", "Rule-based diagnostics and reviewed SQL remediation"),
    ("Advanced Reports", "GET /api/reports/advanced, /<id>, /export/csv, /export/pdf", "Filterable reports and downloadable CSV/PDF exports"),
    ("Schema Tracker", "GET/POST /api/schema-tracker/snapshot(s), /changes, /compare", "Capture snapshots and diff tables/columns/constraints"),
    ("Backup & Restore", "GET /api/backups, POST /create, /validate, /restore, GET /download", "Consistent SQLite backups and confirmation-guarded restore"),
    ("Smart Alert Center", "GET /api/alerts, POST /<id>/status, /mark-all-read", "Severity/type/status filtered alerts and resolution workflow"),
    ("Query Performance", "GET /api/performance/metrics, /db-sizes, POST /threshold, /run-query", "Latency telemetry, DB sizes, threshold, safe SQL runner"),
    ("Dependency Mapper", "GET /api/dependencies", "Extract PK/FK/unique constraints and 1:1, 1:N, M:N graph"),
]

TABLE_5_1_WORKFLOW = [
    ("1", "DBA / Admin", "Registers or tests database connection", "INSERT/UPDATE on system_connections; raises CONNECTION_FAILED alert on error"),
    ("2", "DBA / Admin", "Runs Primary–Replica consistency check", "SELECT from source & target tables; INSERT into system_audits, system_discrepancies, system_alerts"),
    ("3", "DBA / Admin", "Reviews explanation & applies remediation SQL", "Executes reviewed DML on target node; logs audit in system_audits"),
    ("4", "DBA / Admin", "Runs Data Quality audit on staging table", "PRAGMA table_info + SELECT scan; records quality audit, issues, and alert"),
    ("5", "DBA / Admin", "Filters & downloads Advanced PDF/CSV report", "SELECT joining system_audits and system_discrepancies; renders ReportLab PDF / CSV"),
    ("6", "DBA / Admin", "Captures schema snapshot & compares drift", "PRAGMA table_info / foreign_key_list / index_list; INSERT into schema_snapshots & schema_changes"),
    ("7", "DBA / Admin", "Creates backup & restores with confirmation", "SQLite online backup API; INSERT into database_backups; creates PRE_RESTORE safety copy"),
    ("8", "DBA / Admin", "Inspects alerts, performance & dependency map", "SELECT/UPDATE on system_alerts, query_performance_logs; PRAGMA FK/PK graph inspection"),
]

TABLE_5_2_TESTS = [
    ("TC-01", "Dashboard & Navigation", "GET /", "All 5 core + 6 new module views render", "Pass"),
    ("TC-02", "Primary–Replica Audit", "POST /api/audit on primary_ledger vs replica_ledger", "Detects 2 missing, 2 extra, 4 value mismatches", "Pass"),
    ("TC-03", "Multi-DB Accounts Check", "POST /api/monitor/check on bank_primary vs bank_replica", "Detects missing ACC-2008, duplicate ACC-2002, balance drift", "Pass"),
    ("TC-04", "Data Quality Check", "POST /api/quality/check on incoming_transactions", "Detects NULLs, invalid email, negative amount, duplicate, broken ref", "Pass"),
    ("TC-05", "Cross-DB Integrity Audit", "POST /api/reconciliation/cross-database", "Detects broken FKs, order-payment mismatch, inventory deficit", "Pass"),
    ("TC-06", "Smart Remediation Apply", "POST /api/resolution/apply on bank_replica.db", "Updates target row and logs resolution_applied audit", "Pass"),
    ("TC-07", "Advanced PDF & CSV Export", "GET /api/reports/advanced/export/pdf & /csv", "Returns valid %PDF- binary and structured CSV", "Pass"),
    ("TC-08", "Schema Evolution Detection", "Modify table/column/type/constraint & capture v2", "Detects all 6 change types and logs SCHEMA_CHANGE_DETECTED alert", "Pass"),
    ("TC-09", "Backup & Unconfirmed Restore", "POST /api/backups/<id>/restore with confirm=false", "Rejected with HTTP 400; database remains untouched", "Pass"),
    ("TC-10", "Confirmed Backup Restore", "POST /api/backups/<id>/restore with confirm=true", "Creates PRE_RESTORE backup, validates checksum, restores DB", "Pass"),
    ("TC-11", "Safe Read-Only SQL Guard", "POST /api/performance/run-query with DROP/DELETE", "Blocked with HTTP 400; SELECT executes and logs latency", "Pass"),
    ("TC-12", "Dependency Mapper (1:1, 1:N, M:N)", "GET /api/dependencies on primary, replica & test DB", "Maps 1:1, 1:N, M:N bridges; handles tables without FKs", "Pass"),
]


# =====================================================================
# DOCX GENERATION
# =====================================================================

def _set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def _set_table_borders(table):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="334155"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="334155"/>'
        '<w:left w:val="single" w:sz="6" w:space="0" w:color="334155"/>'
        '<w:right w:val="single" w:sz="6" w:space="0" w:color="334155"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="94A3B8"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="94A3B8"/>'
        '</w:tblBorders>'
    )
    tblPr.append(borders)


def _add_footer_to_section(section, num_format="decimal", restart=False):
    section.different_first_page_header_footer = False
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:top w:val="single" w:sz="6" w:space="4" w:color="334155"/></w:pBdr>')
    pPr.append(pBdr)
    r_left = p.add_run("Department of Computer Science and Engineering, Mangaluru\t\t")
    r_left.font.name = "Times New Roman"
    r_left.font.size = Pt(9.5)

    # Add right tab stop at 6.5 in
    tabs = parse_xml(f'<w:tabs {nsdecls("w")}><w:tab w:val="right" w:pos="9360"/></w:tabs>')
    pPr.append(tabs)

    fldSimple = OxmlElement("w:fldSimple")
    fldSimple.set(qn("w:instr"), "PAGE")
    p._p.append(fldSimple)

    sectPr = section._sectPr
    pgNumType = OxmlElement("w:pgNumType")
    pgNumType.set(qn("w:fmt"), num_format)
    if restart:
        pgNumType.set(qn("w:start"), "1")
    sectPr.append(pgNumType)


def _add_p(doc, text="", bold=False, italic=False, size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_before=0, space_after=6):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.25
    if text:
        r = p.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = bold
        r.italic = italic
    return p


def _add_bullet(doc, text, bold_prefix=None):
    p = doc.add_paragraph(style="List Bullet")
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.2
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.font.name = "Times New Roman"
        rb.font.size = Pt(11.5)
        rb.bold = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"
    r.font.size = Pt(11.5)
    return p


def _add_code_block(doc, code_text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Inches(0.25)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.05
    pPr = p._p.get_or_add_pPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="F8FAFC"/>')
    pPr.append(shd)
    r = p.add_run(code_text)
    r.font.name = "Consolas"
    r.font.size = Pt(9.5)
    return p


def _add_styled_table(doc, headers, rows, col_widths=None, caption=None):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl)

    for idx, h in enumerate(headers):
        cell = tbl.rows[0].cells[idx]
        _set_cell_shading(cell, "E2E8F0")
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(str(h))
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)
        r.bold = True

    for r_idx, row in enumerate(rows):
        for c_idx, val in enumerate(row):
            cell = tbl.rows[r_idx + 1].cells[c_idx]
            if r_idx % 2 == 1:
                _set_cell_shading(cell, "F8FAFC")
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(str(val))
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.5)

    if col_widths:
        for row in tbl.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)

    if caption:
        _add_p(doc, caption, bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=4, space_after=10)


def _add_figure(doc, img_path: Path, caption: str, width_in: float = 6.2):
    if img_path.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run()
        run.add_picture(str(img_path), width=Inches(width_in))
        _add_p(doc, caption, bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_before=2, space_after=10)


def build_docx():
    doc = Document()
    for s in doc.sections:
        s.top_margin = Inches(0.85)
        s.bottom_margin = Inches(0.85)
        s.left_margin = Inches(0.95)
        s.right_margin = Inches(0.95)

    # ---------------- COVER PAGE (Section 0 - unnumbered) ----------------
    _add_p(doc, "[Insert Sahyadri College Crest / Logo Here]", italic=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)
    _add_p(doc, COLLEGE_NAME, bold=True, size=16, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _add_p(doc, COLLEGE_FULL, bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _add_p(doc, COLLEGE_SUB, bold=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _add_p(doc, COLLEGE_ADDR, bold=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=18)
    _add_p(doc, DEPT_NAME, bold=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=30)

    _add_p(doc, "A PROJECT REPORT", bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
    _add_p(doc, "ON", bold=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    _add_p(doc, PROJECT_TITLE, bold=True, size=17, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    _add_p(doc, "BY", bold=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8)

    by_p = _add_p(doc, f"{STUDENT_1_NAME}\t\t{STUDENT_1_USN}\n{STUDENT_2_NAME}\t\t{STUDENT_2_USN}", bold=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=22)

    _add_p(doc, "Under the guidance of", size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _add_p(doc, GUIDE_NAME, bold=True, size=12.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _add_p(doc, "Assistant Professor,\nDept. of CSE", size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=36)

    _add_p(doc, "In the partial fulfillment of the requirement for V Sem. B. E. (CSE)", size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    _add_p(doc, COURSE_NAME, bold=True, size=13, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=0)

    # ---------------- CERTIFICATE PAGE ----------------
    doc.add_page_break()
    _add_p(doc, COLLEGE_NAME, bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _add_p(doc, COLLEGE_FULL, bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _add_p(doc, "An Autonomous Institution", bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=2)
    _add_p(doc, COLLEGE_ADDR, bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    _add_p(doc, DEPT_NAME, bold=True, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=20)
    _add_p(doc, "CERTIFICATE", bold=True, italic=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=16)

    cert_p = _add_p(
        doc,
        f"This is to certify that the project entitled “{PROJECT_TITLE.upper()}” is submitted in partial "
        f"fulfillment for the requirement of V sem. B. E. (Computer Science & Engineering), “{COURSE_NAME}” "
        f"during the year 2026–27 is a result of bonafide work carried out by",
        size=12,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after=22,
    )
    _add_p(doc, f"{STUDENT_1_NAME}\t\t{STUDENT_1_USN}\n{STUDENT_2_NAME}\t\t{STUDENT_2_USN}", size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=48)

    sig_tbl = doc.add_table(rows=1, cols=2)
    sig_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    c0, c1 = sig_tbl.rows[0].cells[0], sig_tbl.rows[0].cells[1]
    p0 = c0.paragraphs[0]
    p0.add_run(f"………………………………\n{GUIDE_NAME}\nAsst. Prof. Dept. of CS&E\nSCEM, Mangaluru").font.name = "Times New Roman"
    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.add_run(f"………………………………\n{HOD_NAME}\nHOD, Dept. of CS&E\nSCEM, Mangaluru").font.name = "Times New Roman"

    _add_p(doc, "\nSignature of the Examiners\n1. ……………………………\n2. ……………………………", bold=True, size=11.5, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=28)

    # ---------------- ROMAN FRONT MATTER SECTION (i, ii, iii) ----------------
    sec_roman = doc.add_section(docx.enum.section.WD_SECTION.NEW_PAGE)
    sec_roman.top_margin = Inches(0.85)
    sec_roman.bottom_margin = Inches(0.85)
    sec_roman.left_margin = Inches(0.95)
    sec_roman.right_margin = Inches(0.95)
    _add_footer_to_section(sec_roman, num_format="lowerRoman", restart=True)

    _add_p(doc, "ABSTRACT", bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)
    _add_p(doc, ABSTRACT_TEXT, size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=12)

    doc.add_page_break()
    _add_p(doc, "ACKNOWLEDGEMENT", bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)
    for para in ACK_PARAS:
        _add_p(doc, para, size=12, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=10)

    ack_tbl = doc.add_table(rows=1, cols=2)
    ack_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    a0 = ack_tbl.rows[0].cells[0].paragraphs[0]
    r0 = a0.add_run(f"{STUDENT_1_NAME}\n{STUDENT_1_USN}\nV Sem, B.E., CSE\nSCEM, Mangaluru")
    r0.font.name = "Times New Roman"; r0.bold = True; r0.font.size = Pt(11.5)
    a1 = ack_tbl.rows[0].cells[1].paragraphs[0]
    a1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r1 = a1.add_run(f"{STUDENT_2_NAME}\n{STUDENT_2_USN}\nV Sem, B.E., CSE\nSCEM, Mangaluru")
    r1.font.name = "Times New Roman"; r1.bold = True; r1.font.size = Pt(11.5)

    doc.add_page_break()
    _add_p(doc, "PAGE INDEX", bold=True, size=14, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=14)
    toc_rows = [
        ("1.", "Introduction", "1"),
        ("2.", "Design", "4"),
        ("2.1.", "E-R diagram", "4"),
        ("2.2.", "Relational schema (ER to relational schema)", "7"),
        ("2.3.", "Schema diagram", "9"),
        ("3.", "Normalization", "12"),
        ("4.", "Implementation", "15"),
        ("5.", "Results", "23"),
        ("6.", "Conclusion", "28"),
        ("7.", "References", "29"),
    ]
    _add_styled_table(doc, ["Chapter No.", "Topic", "Page No."], toc_rows, col_widths=[1.1, 4.2, 1.1])

    # ---------------- MAIN BODY SECTION (Arabic 1, 2, 3...) ----------------
    sec_body = doc.add_section(docx.enum.section.WD_SECTION.NEW_PAGE)
    sec_body.top_margin = Inches(0.85)
    sec_body.bottom_margin = Inches(0.85)
    sec_body.left_margin = Inches(0.95)
    sec_body.right_margin = Inches(0.95)
    _add_footer_to_section(sec_body, num_format="decimal", restart=True)

    # CHAPTER 1
    _add_p(doc, "CHAPTER 1", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4)
    _add_p(doc, "INTRODUCTION", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)

    _add_p(doc, "1.1 INTRODUCTION TO DATABASE MANAGEMENT SYSTEM", bold=True, size=12, space_after=4)
    _add_p(
        doc,
        "A Database Management System (DBMS) is software that stores, organizes, and retrieves data in a "
        "structured and consistent manner while enforcing constraints, concurrency control, and access rules. "
        "In a relational DBMS, data is represented as relations (tables) composed of tuples (rows) and attributes "
        "(columns), and inter-table links are maintained using primary keys and foreign keys. Structured Query "
        "Language (SQL) provides Data Definition Language (DDL), Data Manipulation Language (DML), and metadata "
        "inspection capabilities.",
    )
    _add_p(
        doc,
        "ChainGuard – Database Consistency and Integrity Monitoring System leverages relational DBMS architecture "
        "to store managed connection profiles, cross-database relationship rules, validation policies, persistent "
        "audit runs, granular discrepancy records, system alerts, immutable schema snapshots, schema change logs, "
        "database backup records, and query execution performance telemetry.",
    )

    _add_p(doc, "1.2 SQLITE 3 AND MYSQL (Database)", bold=True, size=12, space_before=8, space_after=4)
    _add_p(
        doc,
        "SQLite 3 is a self-contained, serverless, ACID-compliant relational database engine widely used for "
        "embedded and analytical storage, featuring rich metadata inspection via sqlite_master and PRAGMA commands "
        "(table_info, foreign_key_list, index_list, integrity_check) as well as a built-in Online Backup API. "
        "ChainGuard stores its platform metadata in chainguard.db and monitors three realistic banking databases "
        "(bank_primary.db, bank_replica.db, bank_transactions.db) alongside an e-commerce cross-database testbed. "
        "The abstraction layer in database.py also supports MySQL 8.x via PyMySQL with automatic SQLite fallback.",
    )

    _add_p(doc, "1.3 PYTHON AND FLASK (Backend Technology)", bold=True, size=12, space_before=8, space_after=4)
    _add_p(
        doc,
        "Python 3 and Flask provide the server-side REST API and modular service layer. Core reconciliation engines "
        "reside in the reconciliation package (PrimaryReplicaEngine, CrossDatabaseEngine, DataQualityEngine, "
        "MultiDatabaseMonitor, and AnomalyExplainer), while governance and diagnostic services reside in the "
        "services package (AdvancedReportGenerator, SchemaEvolutionTracker, BackupRestoreManager, SmartAlertCenter, "
        "QueryPerformanceMonitor, and DatabaseDependencyMapper). ReportLab generates formatted binary PDF reports.",
    )

    _add_p(doc, "1.4 HTML5, CSS3 AND JAVASCRIPT (Frontend Technology)", bold=True, size=12, space_before=8, space_after=4)
    _add_p(
        doc,
        "The user interface is a responsive Single-Page Application (SPA) built with semantic HTML5, modern SaaS "
        "CSS3 styling, and modular Vanilla JavaScript (dashboard.js and modules_v4.js). It renders live KPI "
        "gauges, interactive discrepancy resolution modals, side-by-side schema comparison panes, SVG latency "
        "charts, and an interactive zoomable Entity-Relationship Dependency Mapper.",
    )

    _add_p(doc, "1.5 SYSTEM REQUIREMENTS", bold=True, size=12, space_before=8, space_after=4)
    _add_styled_table(
        doc,
        ["Component", "Specification"],
        [
            ("Processor", "Intel(R) Core(TM) i3 / i5 or equivalent x64 CPU"),
            ("RAM", "8 GB"),
            ("Hard Disk", "256 GB SSD / 1 TB HDD"),
            ("Input Device", "Standard keyboard and mouse"),
            ("Output Device", "Monitor (1280x720 or higher)"),
        ],
        col_widths=[2.0, 4.4],
        caption="Table 1.1 Hardware Specification",
    )
    _add_styled_table(
        doc,
        ["Component", "Specification"],
        [
            ("Database", "SQLite 3 (chainguard.db + banking DBs), MySQL 8.x optional"),
            ("Backend Technologies", "Python 3.10+, Flask 3.x, PyMySQL, ReportLab, python-dotenv"),
            ("Frontend Technologies", "HTML5, CSS3, Vanilla JavaScript (ES6+), SVG Diagrams"),
            ("Testing Framework", "pytest 8.x / 9.x (40 automated unit & integration tests)"),
            ("IDE / OS / Browser", "Visual Studio Code, Windows 11, Google Chrome / Edge"),
        ],
        col_widths=[2.0, 4.4],
        caption="Table 1.2 Software Specification",
    )

    _add_p(doc, "1.6 PROJECT OVERVIEW", bold=True, size=12, space_before=8, space_after=4)
    _add_p(
        doc,
        "Problem statement: In distributed banking and enterprise platforms, replicas, staging tables, and "
        "microservice databases frequently drift apart due to dropped CDC events, network timeouts, unvalidated "
        "third-party inputs, or uncoordinated DDL schema migrations. Administrators lack a unified, non-destructive "
        "tool to detect drift, diagnose root causes, track schema evolution, safeguard backups, and monitor query latency.",
    )
    _add_p(
        doc,
        "Existing system: Database administrators rely on manual ad-hoc SQL queries, disconnected spreadsheet exports, "
        "and static scripts that neither explain anomalies nor preserve audit trails, backup checksums, or schema baselines.",
    )
    _add_p(
        doc,
        "Proposed system: ChainGuard centralizes consistency monitoring, data quality verification, rule-based "
        "remediation, PDF/CSV compliance reporting, schema evolution tracking, verified backup/restore, smart alerting, "
        "query performance telemetry, and visual dependency mapping into a unified web application.",
    )
    _add_p(doc, "Objectives:", bold=True, size=11.5, space_after=2)
    _add_bullet(doc, "Compare primary and replica tables across databases to detect missing, extra, duplicate, and mismatched rows.")
    _add_bullet(doc, "Audit individual ingestion tables for NULLs, duplicate identifiers, invalid emails, negative amounts, and broken references.")
    _add_bullet(doc, "Track schema evolution via read-only PRAGMA snapshots, verify backups safely with pre-restore preservation, raise real-time alerts, monitor SQL latency, and visualize FK dependencies.")

    _add_p(doc, "Scope & Assumptions:", bold=True, size=11.5, space_before=6, space_after=2)
    _add_bullet(doc, "Each registered database connection is stored once in system_connections and referenced across audits, snapshots, backups, and performance logs.")
    _add_bullet(doc, "All schema inspection, dependency mapping, and interactive SQL benchmarking operate strictly in read-only mode so monitored databases are never altered accidentally.")
    _add_bullet(doc, "Database restoration requires explicit user confirmation and automatically preserves a PRE_RESTORE backup before overwriting.")

    # CHAPTER 2
    doc.add_page_break()
    _add_p(doc, "CHAPTER 2", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4)
    _add_p(doc, "DESIGN", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)

    _add_p(doc, "2.1 E-R DIAGRAM", bold=True, size=12, space_after=4)
    _add_p(
        doc,
        "An Entity-Relationship (E-R) model captures the entities, attributes, and relationship cardinalities of the "
        "ChainGuard database architecture. Figure 2.1.1 illustrates the core ChainGuard Platform E-R model stored in "
        "chainguard.db (covering connections, audits, discrepancies, alerts, schema snapshots/changes, backups, and "
        "query performance logs), while Figure 2.1.2 illustrates the monitored Banking Core and E-Commerce testbed domains. "
        "Complete attribute lists are summarized in Table 2.1.",
    )
    _add_figure(doc, DOCS_DIR / "ChainGuard_ER_Diagram.png", "Figure 2.1.1 E-R Diagram of ChainGuard System Platform (with Attributes)", width_in=6.4)
    _add_figure(doc, DOCS_DIR / "ChainGuard_ER_Diagram_Domain.png", "Figure 2.1.2 E-R Diagram of Monitored Banking & E-Commerce Databases", width_in=6.4)

    _add_styled_table(doc, ["Entity", "Attributes"], TABLE_2_1_ENTITIES, col_widths=[2.1, 4.3], caption="Table 2.1 Entities and Attributes")
    _add_styled_table(doc, ["No.", "Relationship", "Entities", "Cardinality", "Implemented By"], TABLE_2_2_RELS, col_widths=[0.4, 1.0, 2.0, 0.8, 2.2], caption="Table 2.2 Relationships of ChainGuard")

    _add_p(doc, "2.2 RELATIONAL SCHEMA", bold=True, size=12, space_before=8, space_after=4)
    _add_p(doc, "2.2.1 Mapping of Regular Entity Types: Each regular entity maps to a relational table containing its atomic attributes. Primary keys are underlined and foreign keys are italicized in the schema diagrams.", size=11.5)
    _add_p(doc, "2.2.2 Mapping of Weak Entity Types: Every relation in ChainGuard is assigned an explicit surrogate or natural primary key (such as id, txn_id, customer_id, or setting_key), ensuring independent row addressability.", size=11.5)
    _add_p(doc, "2.2.3 Mapping of Binary 1:1 Relationship Types: One-to-one links (such as EC_PRODUCTS to EC_INVENTORY, or a child table whose FK column is UNIQUE/PK) are enforced by placing a UNIQUE constraint on the foreign key column.", size=11.5)
    _add_p(doc, "2.2.4 Mapping of Binary 1:N Relationship Types: For each 1:N relationship, the primary key of the 'One' side is included as a foreign key on the 'Many' side (e.g., system_connections.id referenced by schema_snapshots.connection_id, database_backups.connection_id, and query_performance_logs.connection_id; customers.customer_id referenced by accounts.customer_id).", size=11.5)
    _add_p(doc, "2.2.5 Mapping of M:N Relationship Types: Multi-valued associations such as validation rules evaluated across audits, or junction tables detected by the Dependency Mapper (combining two parent foreign keys into a composite primary key), are modeled using dedicated associative tables.", size=11.5)
    _add_p(doc, "2.2.6 Referential Integrity: Foreign key constraints and cascading/nullifying actions are summarized in Table 2.3.", size=11.5)

    _add_styled_table(doc, ["Child Table Column", "Parent Table Column", "ON DELETE", "Effect"], TABLE_2_3_FKS, col_widths=[1.8, 1.6, 0.9, 2.1], caption="Table 2.3 Foreign Keys and Referential Integrity")

    _add_p(doc, "2.3 SCHEMA DIAGRAM", bold=True, size=12, space_before=8, space_after=4)
    _add_p(
        doc,
        "The complete relational schema is presented in Figures 2.3.1 and 2.3.2. Primary keys are underlined, foreign "
        "keys are italicized, and directional arrows connect foreign key columns to their referenced primary keys.",
    )
    _add_figure(doc, DOCS_DIR / "ChainGuard_Schema_Diagram_Part1.png", "Figure 2.3.1 Schema Diagram of ChainGuard System Platform (Part 1 of 2)", width_in=6.4)
    _add_figure(doc, DOCS_DIR / "ChainGuard_Schema_Diagram_Part2.png", "Figure 2.3.2 Schema Diagram of Monitored Banking & E-Commerce Databases (Part 2 of 2)", width_in=6.4)

    # CHAPTER 3
    doc.add_page_break()
    _add_p(doc, "CHAPTER 3", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4)
    _add_p(doc, "NORMALIZATION", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    _add_p(
        doc,
        "Normalization eliminates insertion, deletion, and update anomalies by organizing attributes according to "
        "functional dependencies across 1NF, 2NF, 3NF, and Boyce-Codd Normal Form (BCNF). Table 3.1 shows a sample "
        "record from system_connections.",
    )
    _add_styled_table(
        doc,
        ["id", "name", "db_type", "database_name", "status", "created_at"],
        [("1", "Bank Primary Core (Source Node)", "sqlite", "bank_primary.db", "connected", "2026-12-01 06:35:04")],
        col_widths=[0.4, 2.1, 0.7, 1.2, 0.8, 1.2],
        caption="Table 3.1 Sample Record of the system_connections Table",
    )

    _add_p(doc, "Functional Dependency Analysis:", bold=True, size=11.5, space_after=4)
    _add_p(doc, "SYSTEM_CONNECTIONS: FD1: {id} -> {name, db_type, host, port, username, password_enc, database_name, file_path, status, last_tested, error_message, created_at}. Since id is a single-attribute primary key and every determinant is a candidate key, the relation satisfies 1NF, 2NF, 3NF, and BCNF.", size=11.5)
    _add_p(doc, "SCHEMA_SNAPSHOTS & SCHEMA_CHANGES: FD2: {id} -> {connection_id, database_name, snapshot_label, schema_json, table_count, schema_hash, created_at}. FD3: {id} -> {connection_id, previous_snapshot_id, current_snapshot_id, change_type, table_name, column_name, old_value, new_value, severity, details_json, detected_at}. Both relations contain no partial or transitive dependencies and are in BCNF.", size=11.5)
    _add_p(doc, "DATABASE_BACKUPS: FD4: {id} -> {connection_id, database_name, source_file_path, backup_filename, backup_file_path, file_size_bytes, checksum_sha256, backup_type, status, notes, created_at}; {backup_filename} -> {id, ...}. Both id and backup_filename (UNIQUE) are candidate keys, satisfying BCNF.", size=11.5)
    _add_p(doc, "CUSTOMERS, ACCOUNTS, TRANSACTIONS: FD5: {customer_id} -> {full_name, email, phone, kyc_status, created_at}; FD6: {account_id} -> {customer_id, account_type, balance, currency, status, updated_at}; FD7: {txn_id} -> {account_id, amount, txn_type, status, timestamp}. Customer data is never duplicated in accounts or transactions; all three are in BCNF.", size=11.5)
    _add_p(doc, "Controlled Denormalization Notes: In system_audits and query_performance_logs, consistency_score and is_slow are retained as pre-computed fields alongside threshold_ms and record counts to accelerate executive dashboards and historical report queries without expensive runtime recomputation.", size=11.5)

    _add_styled_table(doc, ["Relation", "1NF", "2NF", "3NF", "BCNF", "Remarks"], TABLE_3_2_NORM, col_widths=[2.1, 0.5, 0.5, 0.5, 0.5, 2.3], caption="Table 3.2 Normalization Status of Relations (* controlled derived column)")
    _add_styled_table(
        doc,
        ["Anomaly", "Problem in an Un-normalized Table", "Prevention in ChainGuard"],
        [
            ("Insertion", "Cannot register a database rule or connection without an audit run", "system_connections and system_validation_rules are independent relations"),
            ("Deletion", "Deleting an audit record loses connection metadata", "Connection details reside only in system_connections"),
            ("Update", "Renaming a database requires updating hundreds of audit rows", "Child tables reference connection_id via foreign keys"),
            ("Integrity", "Orphaned schema changes or discrepancies referencing missing parents", "PRIMARY KEY, FOREIGN KEY, UNIQUE, NOT NULL, and CHECK constraints"),
        ],
        col_widths=[1.0, 2.6, 2.8],
        caption="Table 3.3 Anomalies and Their Prevention",
    )

    # CHAPTER 4
    doc.add_page_break()
    _add_p(doc, "CHAPTER 4", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4)
    _add_p(doc, "IMPLEMENTATION", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)

    _add_p(doc, "4.1 TABLE CREATION", bold=True, size=12, space_after=4)
    _add_p(doc, "The relational tables are defined in schema.sql and scripts/create_sample_databases.py and initialized automatically by Database.init_schema(). Key DDL statements are shown below:")
    _add_code_block(
        doc,
        "CREATE TABLE IF NOT EXISTS system_connections (\n"
        "    id INTEGER PRIMARY KEY,\n"
        "    name VARCHAR(100) NOT NULL,\n"
        "    db_type VARCHAR(30) NOT NULL,\n"
        "    host VARCHAR(100) DEFAULT 'localhost',\n"
        "    port INTEGER DEFAULT 3306,\n"
        "    username VARCHAR(100) DEFAULT 'root',\n"
        "    password_enc VARCHAR(255) DEFAULT '',\n"
        "    database_name VARCHAR(100) NOT NULL,\n"
        "    file_path VARCHAR(255) DEFAULT '',\n"
        "    status VARCHAR(30) DEFAULT 'untested',\n"
        "    last_tested VARCHAR(50),\n"
        "    error_message TEXT,\n"
        "    created_at VARCHAR(50) NOT NULL\n"
        ");\n\n"
        "CREATE TABLE IF NOT EXISTS schema_snapshots (\n"
        "    id INTEGER PRIMARY KEY,\n"
        "    connection_id INTEGER NOT NULL,\n"
        "    database_name VARCHAR(150) NOT NULL,\n"
        "    snapshot_label VARCHAR(150),\n"
        "    schema_json TEXT NOT NULL,\n"
        "    table_count INTEGER NOT NULL DEFAULT 0,\n"
        "    schema_hash VARCHAR(64) NOT NULL,\n"
        "    created_at VARCHAR(50) NOT NULL,\n"
        "    FOREIGN KEY (connection_id) REFERENCES system_connections(id) ON DELETE CASCADE\n"
        ");\n\n"
        "CREATE TABLE IF NOT EXISTS database_backups (\n"
        "    id INTEGER PRIMARY KEY,\n"
        "    connection_id INTEGER,\n"
        "    database_name VARCHAR(150) NOT NULL,\n"
        "    source_file_path VARCHAR(500) NOT NULL,\n"
        "    backup_filename VARCHAR(255) NOT NULL UNIQUE,\n"
        "    backup_file_path VARCHAR(500) NOT NULL,\n"
        "    file_size_bytes INTEGER NOT NULL DEFAULT 0,\n"
        "    checksum_sha256 VARCHAR(64) NOT NULL,\n"
        "    backup_type VARCHAR(30) NOT NULL DEFAULT 'MANUAL',\n"
        "    status VARCHAR(30) NOT NULL DEFAULT 'COMPLETED',\n"
        "    notes TEXT,\n"
        "    created_at VARCHAR(50) NOT NULL,\n"
        "    FOREIGN KEY (connection_id) REFERENCES system_connections(id) ON DELETE SET NULL\n"
        ");\n\n"
        "CREATE TABLE IF NOT EXISTS query_performance_logs (\n"
        "    id INTEGER PRIMARY KEY,\n"
        "    connection_id INTEGER,\n"
        "    database_name VARCHAR(150) NOT NULL,\n"
        "    operation_name VARCHAR(150) NOT NULL,\n"
        "    query_type VARCHAR(50) NOT NULL,\n"
        "    query_preview TEXT NOT NULL,\n"
        "    execution_time_ms REAL NOT NULL,\n"
        "    rows_returned INTEGER NOT NULL DEFAULT 0,\n"
        "    is_slow INTEGER NOT NULL DEFAULT 0,\n"
        "    threshold_ms REAL NOT NULL DEFAULT 50.0,\n"
        "    status VARCHAR(20) NOT NULL DEFAULT 'SUCCESS',\n"
        "    error_message TEXT,\n"
        "    executed_at VARCHAR(50) NOT NULL,\n"
        "    FOREIGN KEY (connection_id) REFERENCES system_connections(id) ON DELETE SET NULL\n"
        ");",
    )

    _add_p(doc, "4.2 FUNCTIONALITY", bold=True, size=12, space_before=8, space_after=4)
    _add_p(doc, "4.2.1 Connecting to Database: ChainGuard follows a 3-tier architecture (Presentation Tier: HTML5/CSS3/JS SPA -> Application Tier: Flask REST API + Reconciliation & Governance Services -> Data Tier: SQLite 3 / MySQL 8.x). Read-only inspection opens SQLite files using URI mode (?mode=ro) to guarantee zero accidental writes.", size=11.5)
    _add_styled_table(doc, ["Module", "REST Endpoints", "Function"], TABLE_4_2_APIS, col_widths=[1.4, 2.5, 2.5], caption="Table 4.2 ChainGuard REST API Endpoints")

    _add_p(doc, "4.2.2 Selection & Metadata Introspection:", bold=True, size=11.5, space_after=2)
    _add_code_block(
        doc,
        "-- Detect duplicate primary keys in target table\n"
        "SELECT account_id AS pk_val, COUNT(*) AS cnt\n"
        "FROM accounts GROUP BY account_id HAVING cnt > 1;\n\n"
        "-- Introspect SQLite columns, types, and foreign keys\n"
        "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';\n"
        "PRAGMA table_info('accounts');\n"
        "PRAGMA foreign_key_list('accounts');\n"
        "PRAGMA index_list('accounts');",
    )

    _add_p(doc, "4.2.3 Insertion, Updation & Deletion:", bold=True, size=11.5, space_after=2)
    _add_code_block(
        doc,
        "-- Record new schema snapshot & backup\n"
        "INSERT INTO schema_snapshots (connection_id, database_name, snapshot_label, schema_json, table_count, schema_hash, created_at)\n"
        "VALUES (?, ?, ?, ?, ?, ?, ?);\n\n"
        "-- Mark alert as read/resolved and update slow-query threshold\n"
        "UPDATE system_alerts SET status = 'RESOLVED', is_read = 1, resolved_at = ? WHERE id = ?;\n"
        "UPDATE query_performance_logs SET is_slow = CASE WHEN execution_time_ms >= ? THEN 1 ELSE 0 END;\n\n"
        "-- Compensatory removal of phantom extra record on replica\n"
        "DELETE FROM customers WHERE customer_id = 'CUST-9999';",
    )

    _add_p(doc, "4.2.4 Security & Safety Controls:", bold=True, size=11.5, space_after=2)
    _add_bullet(doc, "Strict read-only SQL validator in QueryPerformanceMonitor rejects INSERT, UPDATE, DELETE, DROP, ALTER, ATTACH, comments, and multi-statement queries.")
    _add_bullet(doc, "Credential redaction sanitizes password/secret tokens before storing SQL previews in query_performance_logs.")
    _add_bullet(doc, "Database restoration validates SQLite header magic bytes, SHA-256 checksum, and PRAGMA integrity_check, creates an automatic PRE_RESTORE backup, and requires explicit confirm=True.")

    _add_p(doc, "4.3 MODULES", bold=True, size=12, space_before=8, space_after=4)
    modules_pseudo = [
        ("4.3.1 Consistency Monitor Module", "START -> Select source DB, target DB, table -> Inspect schemas & PK -> Fetch rows -> Compare missing, extra, duplicate, and column values -> Compute consistency_score -> Persist system_audits, system_discrepancies, system_alerts -> Generate compensatory SQL -> STOP"),
        ("4.3.2 Data Quality Checker Module", "START -> Select target DB & table -> Inspect schema -> Scan rows for NULL mandatory fields, duplicates, RFC 5322 email violations, negative amounts, and broken references -> Compute quality_score -> Persist audit & alerts -> STOP"),
        ("4.3.3 Advanced Report Generator Module", "START -> Apply report_type, database, and date range filters -> Query system_audits & system_discrepancies -> Render summary KPIs & issue descriptions -> Stream CSV or ReportLab binary PDF -> STOP"),
        ("4.3.4 Schema Evolution Tracker Module", "START -> Open target SQLite DB (?mode=ro) -> Run PRAGMA table_info, foreign_key_list, index_list -> Compute SHA-256 schema hash -> Compare against previous snapshot -> Record added/removed tables/columns & type/constraint shifts -> Raise SCHEMA_CHANGE_DETECTED alert -> STOP"),
        ("4.3.5 Database Backup & Restore Module", "START -> Create hot backup via sqlite3.Connection.backup() + SHA-256 -> On restore: require confirm=True -> Validate header, checksum & PRAGMA integrity_check -> Create PRE_RESTORE safety backup -> Restore target & verify integrity -> STOP"),
        ("4.3.6 Smart Alert Center, Query Performance & Dependency Mapper", "START -> Filter alerts by severity/type/status and mark READ/RESOLVED; Measure SQL execution_time_ms against threshold_ms and inspect DB file sizes; Extract PK/FK/unique indexes to render 1:1, 1:N, and M:N SVG ERD graph -> STOP"),
    ]
    for title, body in modules_pseudo:
        _add_p(doc, title, bold=True, size=11.5, space_before=4, space_after=1)
        _add_code_block(doc, body)

    # CHAPTER 5
    doc.add_page_break()
    _add_p(doc, "CHAPTER 5", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4)
    _add_p(doc, "RESULTS", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)

    figs = [
        ("5.1 ChainGuard Dashboard", DOCS_DIR / "screen_dashboard.png", "Fig 5.1 ChainGuard Dashboard displaying system health score, connected databases, and recent monitoring activity."),
        ("5.2 Consistency Monitor", DOCS_DIR / "screen_consistency.png", "Fig 5.2 Consistency Monitor detecting missing, extra, duplicate, and value-mismatched accounts between Primary and Replica."),
        ("5.3 Data Quality Checker", DOCS_DIR / "screen_quality.png", "Fig 5.3 Data Quality Checker identifying NULLs, duplicate keys, invalid emails, negative amounts, and broken references."),
        ("5.4 Query Performance Monitor", DOCS_DIR / "screen_performance.png", "Fig 5.4 Query Performance Monitor showing latency charts, slow-query threshold, and SQLite storage metrics."),
        ("5.5 Database Dependency Mapper", DOCS_DIR / "screen_dependency_mapper.png", "Fig 5.5 Database Dependency Mapper visualizing PKs, FKs, standalone tables, and 1:N relationships."),
    ]
    for sec_title, fpath, cap in figs:
        _add_p(doc, sec_title, bold=True, size=12, space_before=6, space_after=4)
        _add_figure(doc, fpath, cap, width_in=6.1)

    _add_p(doc, "5.6 Application Workflow and Database Operations", bold=True, size=12, space_before=6, space_after=4)
    _add_styled_table(doc, ["Step", "Actor", "Action", "Database Operation"], TABLE_5_1_WORKFLOW, col_widths=[0.45, 0.9, 2.2, 2.85], caption="Table 5.1 Application Workflow and Database Operations")

    _add_p(doc, "5.7 Testing and Test Cases", bold=True, size=12, space_before=6, space_after=4)
    _add_styled_table(doc, ["Test ID", "Test Scenario", "Input", "Expected Output", "Status"], TABLE_5_2_TESTS, col_widths=[0.6, 1.4, 1.7, 2.1, 0.6], caption="Table 5.2 Test Cases (All 40 automated pytest tests passed)")

    # CHAPTER 6
    doc.add_page_break()
    _add_p(doc, "CHAPTER 6", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4)
    _add_p(doc, "CONCLUSION", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    _add_p(
        doc,
        "ChainGuard – Database Consistency and Integrity Monitoring System has been successfully designed and "
        "implemented to automate database integrity verification, data quality auditing, schema evolution tracking, "
        "verified backup and restoration, operational alerting, query latency monitoring, and visual relationship mapping. "
        "Its relational schema was designed via E-R modelling, mapped into normalized tables up to BCNF, and protected "
        "with primary keys, foreign keys, UNIQUE, NOT NULL, and CHECK constraints. All 40 automated unit and integration "
        "tests pass successfully, confirming both functional correctness and data-safety guarantees.",
    )
    _add_p(
        doc,
        "Future enhancements: Scheduled background cron audits, full DDL schema tracking for remote MySQL and "
        "PostgreSQL clusters, webhook/email notifications for critical alerts, role-based multi-user authentication, "
        "and encrypted cloud backup archival can be integrated to further scale the platform.",
    )

    # CHAPTER 7
    doc.add_page_break()
    _add_p(doc, "CHAPTER 7", bold=True, size=13, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=4)
    _add_p(doc, "REFERENCES", bold=True, size=15, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)
    refs = [
        "[1] R. Elmasri and S. B. Navathe, Fundamentals of Database Systems, 7th ed. Pearson Education, 2016.",
        "[2] R. Ramakrishnan and J. Gehrke, Database Management Systems, 3rd ed. McGraw-Hill, 2003.",
        "[3] A. Silberschatz, H. F. Korth, and S. Sudarshan, Database System Concepts, 6th ed. McGraw-Hill, 2011.",
        "[4] C. Coronel and S. Morris, Database Systems: Design, Implementation, and Management. Cengage Learning, 2015.",
        "[5] SQLite Consortium, “SQLite Documentation & PRAGMA Statements.” [Online]. Available: https://www.sqlite.org/docs.html",
        "[6] Pallets Projects, “Flask Web Framework Documentation.” [Online]. Available: https://flask.palletsprojects.com/",
        "[7] ReportLab Ltd., “ReportLab PDF Library User Guide.” [Online]. Available: https://docs.reportlab.com/",
        "[8] PyMySQL Contributors, “PyMySQL Documentation.” [Online]. Available: https://pymysql.readthedocs.io/",
    ]
    for r in refs:
        _add_p(doc, r, size=11.5, align=WD_ALIGN_PARAGRAPH.LEFT, space_after=6)

    out_docx = DOCS_DIR / "ChainGuard_DBMS_Mini_Project_Report.docx"
    doc.save(str(out_docx))
    print("Generated DOCX:", out_docx)


# =====================================================================
# MATCHING ACADEMIC PDF GENERATION (REPORTLAB)
# =====================================================================

class NumberedCanvasDoc(BaseDocTemplate):
    pass


def _make_pdf_image(img_path: Path, max_w: float, max_h: float):
    with PILImage.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    return RLImage(str(img_path), width=iw * ratio, height=ih * ratio)


def build_pdf():
    out_pdf = DOCS_DIR / "ChainGuard_DBMS_Mini_Project_Report.pdf"
    page_w, page_h = A4

    # Track page ranges for footer styles
    def draw_cover_footer(canvas, doc):
        pass

    def draw_roman_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Times-Roman", 9.5)
        canvas.setStrokeColor(colors.HexColor("#334155"))
        canvas.line(0.85 * inch, 0.65 * inch, page_w - 0.85 * inch, 0.65 * inch)
        canvas.drawString(0.85 * inch, 0.48 * inch, "Department of Computer Science and Engineering, Mangaluru")
        roman_map = {1: "i", 2: "ii", 3: "iii", 4: "iv"}
        # Page offset handled via doc._roman_start
        idx = doc.page - getattr(doc, "_roman_start", 3) + 1
        lbl = roman_map.get(idx, str(idx))
        canvas.drawRightString(page_w - 0.85 * inch, 0.48 * inch, lbl)
        canvas.restoreState()

    def draw_body_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Times-Roman", 9.5)
        canvas.setStrokeColor(colors.HexColor("#334155"))
        canvas.line(0.85 * inch, 0.65 * inch, page_w - 0.85 * inch, 0.65 * inch)
        canvas.drawString(0.85 * inch, 0.48 * inch, "Department of Computer Science and Engineering, Mangaluru")
        num = doc.page - getattr(doc, "_body_start", 6) + 1
        canvas.drawRightString(page_w - 0.85 * inch, 0.48 * inch, str(num))
        canvas.restoreState()

    class ReportDoc(BaseDocTemplate):
        def handle_nextPageTemplate(self, pt):
            super().handle_nextPageTemplate(pt)
        def afterFlowable(self, flowable):
            if getattr(flowable, "_mark_roman", False) and not hasattr(self, "_roman_start"):
                self._roman_start = self.page
            if getattr(flowable, "_mark_body", False) and not hasattr(self, "_body_start"):
                self._body_start = self.page

    doc = ReportDoc(
        str(out_pdf),
        pagesize=A4,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.85 * inch,
    )
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="normal")
    doc.addPageTemplates([
        PageTemplate(id="cover", frames=[frame], onPage=draw_cover_footer),
        PageTemplate(id="roman", frames=[frame], onPage=draw_roman_footer),
        PageTemplate(id="body", frames=[frame], onPage=draw_body_footer),
    ])

    styles = getSampleStyleSheet()
    st_center_b = lambda sz, sp=4: ParagraphStyle(f"cb_{sz}_{sp}", fontName="Times-Bold", fontSize=sz, leading=sz + 4, alignment=TA_CENTER, spaceAfter=sp)
    st_center = lambda sz, sp=4: ParagraphStyle(f"c_{sz}_{sp}", fontName="Times-Roman", fontSize=sz, leading=sz + 4, alignment=TA_CENTER, spaceAfter=sp)
    st_body = ParagraphStyle("body_j", fontName="Times-Roman", fontSize=11, leading=15, alignment=TA_JUSTIFY, spaceAfter=6)
    st_h1 = ParagraphStyle("ch_h1", fontName="Times-Bold", fontSize=14, leading=18, alignment=TA_CENTER, spaceAfter=10)
    st_ch = ParagraphStyle("ch_lbl", fontName="Times-Bold", fontSize=12, leading=15, alignment=TA_LEFT, spaceAfter=2)
    st_h2 = ParagraphStyle("ch_h2", fontName="Times-Bold", fontSize=11.5, leading=15, alignment=TA_LEFT, spaceBefore=8, spaceAfter=4)
    st_cell = ParagraphStyle("tbl_c", fontName="Times-Roman", fontSize=8.5, leading=11, alignment=TA_LEFT)
    st_cell_b = ParagraphStyle("tbl_cb", fontName="Times-Bold", fontSize=9, leading=11, alignment=TA_LEFT)
    st_code = ParagraphStyle("code_blk", fontName="Courier", fontSize=8, leading=10.5, backColor=colors.HexColor("#F8FAFC"), leftIndent=12, rightIndent=8, spaceBefore=4, spaceAfter=6)

    def mk_table(headers, rows, widths):
        def esc_xml(v):
            return str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        data = [[Paragraph(esc_xml(h), st_cell_b) for h in headers]] + [[Paragraph(esc_xml(c), st_cell) for c in r] for r in rows]
        t = Table(data, colWidths=[w * inch for w in widths], repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#64748B")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 4.5),
        ]))
        return t

    story = []
    # Cover
    story.append(Spacer(1, 0.5 * inch))
    story.append(Paragraph(COLLEGE_NAME, st_center_b(16, 2)))
    story.append(Paragraph(COLLEGE_FULL, st_center_b(15, 2)))
    story.append(Paragraph(COLLEGE_SUB, st_center_b(11, 2)))
    story.append(Paragraph(COLLEGE_ADDR, st_center_b(11, 16)))
    story.append(Paragraph(DEPT_NAME, st_center_b(12, 34)))
    story.append(Paragraph("A PROJECT REPORT", st_center_b(14, 4)))
    story.append(Paragraph("ON", st_center_b(12, 6)))
    story.append(Paragraph(PROJECT_TITLE, st_center_b(17, 14)))
    story.append(Paragraph("BY", st_center_b(11, 8)))
    story.append(Paragraph(f"<b>{STUDENT_1_NAME} &nbsp;&nbsp;&nbsp;&nbsp; {STUDENT_1_USN}</b><br/><b>{STUDENT_2_NAME} &nbsp;&nbsp;&nbsp;&nbsp; {STUDENT_2_USN}</b>", st_center(12, 24)))
    story.append(Paragraph("Under the guidance of", st_center(11, 2)))
    story.append(Paragraph(GUIDE_NAME, st_center_b(12, 2)))
    story.append(Paragraph("Assistant Professor,<br/>Dept. of CSE", st_center(11, 48)))
    story.append(Paragraph("In the partial fulfillment of the requirement for V Sem. B. E. (CSE)", st_center(11, 10)))
    story.append(Paragraph(COURSE_NAME, st_center_b(13, 0)))

    # Certificate
    story.append(PageBreak())
    story.append(Paragraph(COLLEGE_NAME, st_center_b(15, 2)))
    story.append(Paragraph(COLLEGE_FULL, st_center_b(14, 2)))
    story.append(Paragraph("An Autonomous Institution", st_center_b(10.5, 2)))
    story.append(Paragraph(COLLEGE_ADDR, st_center_b(10.5, 6)))
    story.append(Paragraph(DEPT_NAME, st_center_b(11, 22)))
    story.append(Paragraph("<i>CERTIFICATE</i>", st_center_b(15, 18)))
    story.append(Paragraph(
        f"This is to certify that the project entitled <b>“{PROJECT_TITLE.upper()}”</b> is submitted in partial "
        f"fulfillment for the requirement of V sem. B. E. (Computer Science &amp; Engineering), “{COURSE_NAME}” "
        f"during the year 2026–27 is a result of bonafide work carried out by",
        st_body,
    ))
    story.append(Spacer(1, 16))
    story.append(Paragraph(f"{STUDENT_1_NAME} &nbsp;&nbsp;&nbsp;&nbsp; {STUDENT_1_USN}<br/>{STUDENT_2_NAME} &nbsp;&nbsp;&nbsp;&nbsp; {STUDENT_2_USN}", st_center(12, 56)))
    sig = Table([
        [
            Paragraph(f"……………………………<br/><b>{GUIDE_NAME}</b><br/>Asst. Prof. Dept. of CS&amp;E<br/>SCEM, Mangaluru", st_cell),
            Paragraph(f"……………………………<br/><b>{HOD_NAME}</b><br/>HOD, Dept. of CS&amp;E<br/>SCEM, Mangaluru", ParagraphStyle("r", parent=st_cell, alignment=TA_RIGHT)),
        ]
    ], colWidths=[3.2 * inch, 3.2 * inch])
    story.append(sig)
    story.append(Spacer(1, 30))
    story.append(Paragraph("<b>Signature of the Examiners</b><br/>1. …………………………<br/>2. …………………………", st_body))

    # Roman pages
    story.append(NextPageTemplate("roman"))
    story.append(PageBreak())
    ab = Paragraph("ABSTRACT", st_h1)
    ab._mark_roman = True
    story.append(ab)
    story.append(Paragraph(ABSTRACT_TEXT, st_body))

    story.append(PageBreak())
    story.append(Paragraph("ACKNOWLEDGEMENT", st_h1))
    for p in ACK_PARAS:
        story.append(Paragraph(p, st_body))
    story.append(Spacer(1, 18))
    story.append(Table([
        [
            Paragraph(f"<b>{STUDENT_1_NAME}<br/>{STUDENT_1_USN}<br/>V Sem, B.E., CSE<br/>SCEM, Mangaluru</b>", st_cell),
            Paragraph(f"<b>{STUDENT_2_NAME}<br/>{STUDENT_2_USN}<br/>V Sem, B.E., CSE<br/>SCEM, Mangaluru</b>", ParagraphStyle("ra", parent=st_cell, alignment=TA_RIGHT)),
        ]
    ], colWidths=[3.2 * inch, 3.2 * inch]))

    story.append(PageBreak())
    story.append(Paragraph("PAGE INDEX", st_h1))
    story.append(mk_table(["Chapter No.", "Topic", "Page No."], [
        ("1.", "Introduction", "1"), ("2.", "Design", "2"), ("2.1.", "E-R diagram", "2"),
        ("2.2.", "Relational schema (ER to relational schema)", "4"), ("2.3.", "Schema diagram", "6"),
        ("3.", "Normalization", "8"), ("4.", "Implementation", "9"), ("5.", "Results", "10"),
        ("6.", "Conclusion", "14"), ("7.", "References", "14"),
    ], [1.1, 4.2, 1.1]))

    # Body pages
    story.append(NextPageTemplate("body"))
    story.append(PageBreak())
    ch1 = Paragraph("CHAPTER 1", st_ch)
    ch1._mark_body = True
    story.append(ch1)
    story.append(Paragraph("INTRODUCTION", st_h1))
    story.append(Paragraph("1.1 INTRODUCTION TO DATABASE MANAGEMENT SYSTEM", st_h2))
    story.append(Paragraph("A Database Management System (DBMS) stores, organizes, and retrieves structured data consistently while enforcing key and referential constraints. ChainGuard leverages relational DBMS tables to persist connection profiles, consistency audits, granular discrepancies, alerts, schema evolution snapshots, verified backups, and query latency telemetry.", st_body))
    story.append(Paragraph("1.2 SQLITE 3 AND MYSQL (Database)", st_h2))
    story.append(Paragraph("SQLite 3 provides ACID storage and metadata PRAGMA commands (table_info, foreign_key_list, index_list, integrity_check) plus the SQLite Online Backup API. ChainGuard stores metadata in chainguard.db and monitors bank_primary.db, bank_replica.db, bank_transactions.db, and optional MySQL 8.x servers via PyMySQL.", st_body))
    story.append(Paragraph("1.3 PYTHON AND FLASK (Backend Technology)", st_h2))
    story.append(Paragraph("Python 3 and Flask power the REST APIs, modular reconciliation engines (reconciliation/), governance services (services/), and ReportLab binary PDF reporting.", st_body))
    story.append(Paragraph("1.4 HTML5, CSS3 AND JAVASCRIPT (Frontend Technology)", st_h2))
    story.append(Paragraph("The Single-Page Application dashboard renders interactive KPI cards, discrepancy resolution modals, side-by-side schema diffs, SVG latency charts, and an interactive zoomable Dependency Mapper.", st_body))
    story.append(Paragraph("1.5 SYSTEM REQUIREMENTS", st_h2))
    story.append(mk_table(["Component", "Specification"], [("Processor", "Intel Core i3/i5 or equivalent"), ("RAM", "8 GB"), ("Hard Disk", "256 GB SSD / 1 TB"), ("Database", "SQLite 3 / MySQL 8.x"), ("Stack", "Python 3.10+, Flask, ReportLab, HTML5/CSS3/JS")], [2.0, 4.4]))
    story.append(Spacer(1, 6))
    story.append(Paragraph("Table 1.1 &amp; 1.2 Hardware and Software Specifications", st_center_b(9.5, 8)))
    story.append(Paragraph("1.6 PROJECT OVERVIEW", st_h2))
    story.append(Paragraph("ChainGuard solves silent replication drift, unvalidated ingestion errors, undocumented schema edits, and unsafe manual fixes through automated reconciliation, read-only introspection, confirmation-guarded backups, smart alerting, and visual dependency mapping.", st_body))

    # Chapter 2
    story.append(PageBreak())
    story.append(Paragraph("CHAPTER 2", st_ch))
    story.append(Paragraph("DESIGN", st_h1))
    story.append(Paragraph("2.1 E-R DIAGRAM", st_h2))
    story.append(Paragraph("Figures 2.1.1 and 2.1.2 depict the Chen E-R models of the ChainGuard platform metadata database and monitored banking/e-commerce domains. Table 2.1 and Table 2.2 list all entities, attributes, and relationship cardinalities.", st_body))
    if (DOCS_DIR / "ChainGuard_ER_Diagram.png").exists():
        story.append(_make_pdf_image(DOCS_DIR / "ChainGuard_ER_Diagram.png", 6.4 * inch, 4.1 * inch))
        story.append(Paragraph("Figure 2.1.1 E-R Diagram of ChainGuard System Platform", st_center_b(9.5, 8)))
    if (DOCS_DIR / "ChainGuard_ER_Diagram_Domain.png").exists():
        story.append(_make_pdf_image(DOCS_DIR / "ChainGuard_ER_Diagram_Domain.png", 6.4 * inch, 3.8 * inch))
        story.append(Paragraph("Figure 2.1.2 E-R Diagram of Monitored Banking &amp; E-Commerce Databases", st_center_b(9.5, 8)))

    story.append(mk_table(["Entity", "Attributes"], TABLE_2_1_ENTITIES, [2.1, 4.3]))
    story.append(Paragraph("Table 2.1 Entities and Attributes", st_center_b(9.5, 8)))
    story.append(mk_table(["No.", "Relationship", "Entities", "Cardinality", "Implemented By"], TABLE_2_2_RELS, [0.4, 0.95, 2.0, 0.85, 2.2]))
    story.append(Paragraph("Table 2.2 Relationships of ChainGuard", st_center_b(9.5, 8)))

    story.append(Paragraph("2.2 RELATIONAL SCHEMA", st_h2))
    story.append(Paragraph("Regular entities map to relations with underlined primary keys and italicized foreign keys. Binary 1:N relationships place the parent PK as an FK on the child table, while 1:1 relationships enforce UNIQUE on the FK column. Referential actions are shown in Table 2.3.", st_body))
    story.append(mk_table(["Child Table Column", "Parent Table Column", "ON DELETE", "Effect"], TABLE_2_3_FKS, [1.8, 1.6, 0.9, 2.1]))
    story.append(Paragraph("Table 2.3 Foreign Keys and Referential Integrity", st_center_b(9.5, 8)))

    story.append(PageBreak())
    story.append(Paragraph("2.3 SCHEMA DIAGRAM", st_h2))
    if (DOCS_DIR / "ChainGuard_Schema_Diagram_Part1.png").exists():
        story.append(_make_pdf_image(DOCS_DIR / "ChainGuard_Schema_Diagram_Part1.png", 6.5 * inch, 5.4 * inch))
        story.append(Paragraph("Figure 2.3.1 Schema Diagram of ChainGuard System Platform (Part 1 of 2)", st_center_b(9.5, 8)))
    if (DOCS_DIR / "ChainGuard_Schema_Diagram_Part2.png").exists():
        story.append(_make_pdf_image(DOCS_DIR / "ChainGuard_Schema_Diagram_Part2.png", 6.5 * inch, 5.2 * inch))
        story.append(Paragraph("Figure 2.3.2 Schema Diagram of Monitored Banking &amp; E-Commerce Databases (Part 2 of 2)", st_center_b(9.5, 8)))

    # Chapter 3
    story.append(PageBreak())
    story.append(Paragraph("CHAPTER 3", st_ch))
    story.append(Paragraph("NORMALIZATION", st_h1))
    story.append(Paragraph("All ChainGuard system and monitored domain relations were evaluated against 1NF, 2NF, 3NF, and BCNF. Every relation uses atomic columns (with immutable JSON payload snapshots stored intentionally for audit/schema archival) and eliminates transitive dependencies.", st_body))
    story.append(mk_table(["Relation", "1NF", "2NF", "3NF", "BCNF", "Remarks"], TABLE_3_2_NORM, [2.1, 0.5, 0.5, 0.5, 0.5, 2.3]))
    story.append(Paragraph("Table 3.2 Normalization Status of All Relations", st_center_b(9.5, 8)))

    # Chapter 4
    story.append(PageBreak())
    story.append(Paragraph("CHAPTER 4", st_ch))
    story.append(Paragraph("IMPLEMENTATION", st_h1))
    story.append(Paragraph("4.1 TABLE CREATION &amp; 4.2 FUNCTIONALITY", st_h2))
    story.append(Preformatted(
        "CREATE TABLE IF NOT EXISTS schema_snapshots (\n"
        "    id INTEGER PRIMARY KEY, connection_id INTEGER NOT NULL,\n"
        "    database_name VARCHAR(150) NOT NULL, schema_json TEXT NOT NULL,\n"
        "    table_count INTEGER NOT NULL DEFAULT 0, schema_hash VARCHAR(64) NOT NULL,\n"
        "    created_at VARCHAR(50) NOT NULL,\n"
        "    FOREIGN KEY (connection_id) REFERENCES system_connections(id) ON DELETE CASCADE\n"
        ");",
        st_code,
    ))
    story.append(mk_table(["Module", "REST Endpoints", "Function"], TABLE_4_2_APIS, [1.4, 2.5, 2.5]))
    story.append(Paragraph("Table 4.2 ChainGuard REST API Endpoints", st_center_b(9.5, 8)))

    # Chapter 5
    story.append(PageBreak())
    story.append(Paragraph("CHAPTER 5", st_ch))
    story.append(Paragraph("RESULTS", st_h1))
    for title, fname, cap in [
        ("5.1 Dashboard", "screen_dashboard.png", "Fig 5.1 ChainGuard Dashboard"),
        ("5.2 Consistency Monitor", "screen_consistency.png", "Fig 5.2 Consistency Monitor Results"),
        ("5.3 Data Quality Checker", "screen_quality.png", "Fig 5.3 Data Quality Checker Findings"),
        ("5.4 Query Performance Monitor", "screen_performance.png", "Fig 5.4 Query Performance Telemetry"),
        ("5.5 Database Dependency Mapper", "screen_dependency_mapper.png", "Fig 5.5 Interactive Visual ER Dependency Mapper"),
    ]:
        p = DOCS_DIR / fname
        if p.exists():
            story.append(Paragraph(title, st_h2))
            story.append(_make_pdf_image(p, 6.2 * inch, 3.6 * inch))
            story.append(Paragraph(cap, st_center_b(9.5, 8)))

    story.append(mk_table(["Step", "Actor", "Action", "Database Operation"], TABLE_5_1_WORKFLOW, [0.45, 0.9, 2.2, 2.85]))
    story.append(Paragraph("Table 5.1 Application Workflow and Database Operations", st_center_b(9.5, 8)))
    story.append(mk_table(["Test ID", "Test Scenario", "Input", "Expected Output", "Status"], TABLE_5_2_TESTS, [0.6, 1.4, 1.7, 2.1, 0.6]))
    story.append(Paragraph("Table 5.2 Test Cases", st_center_b(9.5, 8)))

    # Chapter 6 & 7
    story.append(PageBreak())
    story.append(Paragraph("CHAPTER 6", st_ch))
    story.append(Paragraph("CONCLUSION", st_h1))
    story.append(Paragraph("ChainGuard delivers automated primary–replica consistency monitoring, data quality inspection, schema evolution tracking, verified SQLite backup/restore, smart operational alerting, query latency telemetry, and visual dependency mapping backed by a normalized relational schema. All 40 automated tests pass.", st_body))
    story.append(Spacer(1, 14))
    story.append(Paragraph("CHAPTER 7", st_ch))
    story.append(Paragraph("REFERENCES", st_h1))
    for r in [
        "[1] R. Elmasri and S. B. Navathe, Fundamentals of Database Systems, 7th ed. Pearson, 2016.",
        "[2] R. Ramakrishnan and J. Gehrke, Database Management Systems, 3rd ed. McGraw-Hill, 2003.",
        "[3] A. Silberschatz, H. F. Korth, and S. Sudarshan, Database System Concepts, 6th ed. McGraw-Hill, 2011.",
        "[4] SQLite Documentation: https://www.sqlite.org/docs.html",
        "[5] Flask Documentation: https://flask.palletsprojects.com/",
        "[6] ReportLab Documentation: https://docs.reportlab.com/",
    ]:
        story.append(Paragraph(r, st_body))

    doc.build(story)
    print("Generated PDF:", out_pdf)


if __name__ == "__main__":
    build_docx()
    build_pdf()
