# ChainGuard — Database Consistency & Integrity Monitoring System

ChainGuard is an enterprise-grade database monitoring platform designed to connect heterogeneous databases, monitor consistency across primary-replica nodes, detect data quality defects, and guide developers through rule-based Smart Issue Resolution.

Built with **Python Flask**, **SQLite (with MySQL driver support)**, and a modern SaaS interface.

---

## 🌟 The 5 Core Application Sections

The system features 5 clean navigation modules designed for clarity and operational efficiency:

1. **Dashboard (`view-dashboard`)**:
   - High-level KPI cards: Overall Integrity Score (%), Connected Databases count, Total Audits Run, Detected Discrepancies, Data Quality Issues.
   - Recent Monitoring Activity stream displaying audit IDs, timestamps, targets, records analyzed, and health status.
   - Collapsible Demo Tools utility.

2. **Database Connections (`view-connections`)**:
   - Manage and reuse database connections (SQLite and MySQL).
   - Pre-loaded with three realistic banking database profiles.
   - Live latency measurement & connection test tool.
   - Interactive database catalog: introspect tables, row counts, columns, data types, and primary keys.

3. **Consistency Monitor (`view-consistency`)**:
   - Compare any user-selected Source Database against any Target Database on chosen tables.
   - Automatically detects:
     1. **Missing records** in target (present in source, dropped in replica)
     2. **Extra records** in target (phantom rogue records)
     3. **Column value mismatches** (e.g. balance differences, status drift)
     4. **Duplicate records** (primary key collisions)
     5. **Record count differences**
   - Detailed Comparison Table with side-by-side values and one-click "Explain & Review Fix" integration.

4. **Data Quality Checker (`view-quality`)**:
   - Audits individual database tables for:
     1. **NULL / empty values** in required mandatory columns
     2. **Duplicate primary or business identifiers**
     3. **Invalid email formats** (strict RFC 5322 regex validation)
     4. **Invalid numeric ranges** (e.g. negative balances on deposits)
     5. **Broken or orphaned foreign references**
   - Detailed breakdown with affected column, record ID, violation reason, and rule-based diagnostic remediation.

5. **Audit History & Reports (`view-reports`)**:
   - Complete audit trail of all consistency checks, quality audits, and applied resolutions.
   - **One-click CSV Export** (`/api/reports/export/csv`) streaming clean spreadsheet reports.
   - **Printable / PDF Compliance Report** (`/api/reports/export/printable`) with print styling and instant browser "Save as PDF" capability.

---

## 🏦 Pre-Seeded Banking Sample Databases

The application includes three realistic banking SQLite databases located directly in the project directory:

### 1. `bank_primary.db` (Primary Source of Truth)
- Authoritative transactional core for retail banking:
  - `customers`: 10 verified customer records (`CUST-1001` to `CUST-1010`)
  - `accounts`: 10 accounts (`ACC-2001` to `ACC-2010`) with realistic balances and statuses
  - `employees`: 6 staff records (`EMP-3001` to `EMP-3006`)
  - `transactions`: 15 settled transactions (`TXN-5001` to `TXN-5015`)

### 2. `bank_replica.db` (Replica with Intentional Drift)
- Models replication pipeline delays and Change Data Capture (CDC) anomalies:
  - **Missing Record**: `CUST-1005` & `ACC-2008` (dropped during replication)
  - **Extra / Phantom Record**: `CUST-9999` ("Phantom Rogue Account") & `TXN-8888`
  - **Value Mismatches**: `ACC-2001` balance ($9,500.00 vs Primary $12,500.00); `ACC-2004` status (`ACTIVE` vs Primary `FROZEN`); `CUST-1002` email mismatch
  - **Duplicate Entry**: `ACC-2002` inserted twice in replica table

### 3. `bank_transactions.db` (Third-Party Ingestion & Staging)
- Models ingestion gateways with data quality anomalies:
  - `incoming_transactions`:
    - **NULL mandatory field**: `customer_ref` is NULL on `TXN-IN-9002`
    - **Broken Foreign Reference**: `customer_ref` = `'CUST-8888'` (does not exist in customer master)
    - **Invalid Range**: `amount` = `-450.00` on a DEPOSIT transaction
    - **Invalid Email**: `'johndoe@@invalid..com'` in `sender_email`
    - **Duplicate Record**: `TXN-IN-9003` appears twice
  - `customer_staging`:
    - Missing national ID, invalid email formats, and duplicate applications

---

## ⚡ Quick Start & Launch

### 1. Verify Dependencies
Python 3.10+ is required. Dependencies are pre-configured:
```bash
pip install -r requirements.txt
```

### 2. Launch the Application
Run the Flask server:
```bash
python app.py
```
Output:
```
 * ChainGuard Enterprise Platform running on http://127.0.0.1:5001
```
> **Note on Port**: ChainGuard is configured to run on **port 5001** to preserve port 5000 for other local applications (such as Venocare).

Access the application in your browser:
**`http://127.0.0.1:5001`**

---

## 🚀 Step-by-Step Platform Feature Walkthrough

Follow this demonstration workflow to evaluate the core platform capabilities:

### Step 1: Dashboard Overview
1. Open `http://127.0.0.1:5001`.
2. Point out the top header: Port 5001 active, 3 connected databases.
3. Explain the KPI cards: System Health Score, connected nodes, and recent audit activity.

### Step 2: Database Connections & Schema Introspection
1. Click **Database Connections** in the sidebar.
2. Show the pre-registered nodes:
   - *Bank Primary Core*
   - *Bank Replica Core*
   - *Bank Transactions & Staging Node*
3. Click **Inspect Tables** on *Bank Primary Core*.
4. Show the tables (`accounts`, `customers`, `employees`, `transactions`) and click **View Schema & Keys** to show columns and primary key detection.

### Step 3: Run Consistency Monitoring (Primary vs Replica)
1. Click **Consistency Monitor** in the sidebar.
2. Source Database: Select `Bank Primary Core`.
3. Target Database: Select `Bank Replica Core`.
4. Table to Compare: Select `accounts`.
5. Click **Run Consistency Check**.
6. Show the examiners the detected anomalies:
   - Missing record `ACC-2008` in replica.
   - Balance mismatch on `ACC-2001` ($12,500.00 in Primary vs $9,500.00 in Replica).
   - Status mismatch on `ACC-2004` (`FROZEN` vs `ACTIVE`).
   - Duplicate identifier `ACC-2002` in replica.
7. Click **Explain & Review Fix** on `ACC-2001`:
   - Show the rule-based explanation: What happened, why it happened, and the suggested compensatory SQL:
     `UPDATE accounts SET balance = 12500.0 WHERE account_id = 'ACC-2001';`
   - Click **Apply Resolution**. The system applies the query to the replica and logs the fix to the audit history.

### Step 4: Live Data Drift Demonstration
1. While on the Consistency Monitor screen, click **Simulate Live Drift** in the sidebar footer (or run `python scripts/simulate_drift.py`).
2. The system introduces real-time balance drift and a new un-replicated transaction into `bank_primary.db`.
3. Click **Run Consistency Check** again.
4. Watch the newly introduced drift on `ACC-2003` appear immediately in the discrepancies table!

### Step 5: Data Quality Checker
1. Click **Data Quality Checker** in the sidebar.
2. Target Database: Select `Bank Transactions & Staging Node`.
3. Table to Inspect: Select `incoming_transactions`.
4. Click **Audit Quality**.
5. Show the 5 detected data quality flaws:
   - NULL mandatory `customer_ref`
   - Invalid email format (`johndoe@@invalid..com`)
   - Negative deposit amount (`-450.00`)
   - Duplicate primary key (`TXN-IN-9003`)
   - Broken foreign customer reference (`CUST-8888`)

### Step 6: Reports & Export
1. Click **Audit History & Reports** in the sidebar.
2. Review the full audit trail containing consistency audits, quality checks, and resolution logs.
3. Click **Download Latest CSV** to demonstrate real file download.
4. Click **Print / Save as PDF** to open the print-ready executive compliance report.

---

## 🧪 Automated Testing

Run the full automated test suite (32 tests covering APIs, reconciliation engines, quality checkers, and resolution persistence):
```bash
python -m pytest -v
```
All 32 tests will pass:
```
============================= 32 passed in 4.71s ==============================
```

---

## 📁 Project Structure

```
├── app.py                             # Flask server & REST APIs (Port 5001)
├── config.py                          # Environment and port configuration
├── database.py                        # Multi-database ConnectionManager & introspection
├── models.py                          # Data models (Audits, Discrepancies, Connections, Alerts)
├── reconciliation/                    # Core Engine Package
│   ├── base.py                        # Floating-point tolerance & value normalization
│   ├── explainer.py                   # Rule-based Smart Anomaly Explainer
│   ├── multi_db_monitor.py            # Multi-database consistency engine & resolution applier
│   ├── primary_replica.py             # Primary-replica diffing engine
│   └── quality_checker.py             # Data quality audit engine (NULLs, regex, ranges)
├── scripts/
│   ├── create_sample_databases.py     # Seeds bank_primary.db, bank_replica.db, bank_transactions.db
│   ├── simulate_drift.py              # Live drift simulation utility
│   └── schema_bank.sql                # Complete SQL schema documentation
├── static/
│   ├── css/style.css                  # Professional SaaS theme & print styles
│   └── js/dashboard.js                # Single Page Application controller
├── templates/
│   └── index.html                     # Clean 5-module UI with modals
└── tests/
    ├── test_api.py                    # Core API route tests
    ├── test_chain_guard_v3.py         # Multi-DB consistency, quality & verification tests
    ├── test_platform_v2.py            # Scenarios 1-12 validation tests
    └── test_reconciliation.py         # Reconciliation diffing tests
```
