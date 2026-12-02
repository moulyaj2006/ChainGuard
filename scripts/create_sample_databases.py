"""
ChainGuard Sample Database Generator & Seeder
Generates three realistic banking databases:
1. bank_primary.db (Primary Source of Truth)
2. bank_replica.db (Replica with intentional replication drift & data anomalies)
3. bank_transactions.db (Transactional ingestion & staging with intentional data quality issues)

Also registers these databases in chainguard.db under system_connections.
"""

import os
import sys
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIMARY_DB_PATH = os.path.join(BASE_DIR, "bank_primary.db")
REPLICA_DB_PATH = os.path.join(BASE_DIR, "bank_replica.db")
TRANSACTIONS_DB_PATH = os.path.join(BASE_DIR, "bank_transactions.db")
SYSTEM_DB_PATH = os.path.join(BASE_DIR, "chainguard.db")


def create_bank_primary(path):
    if os.path.exists(path):
        os.remove(path)
    
    conn = sqlite3.connect(path)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE customers (
        customer_id TEXT PRIMARY KEY,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT,
        kyc_status TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE accounts (
        account_id TEXT PRIMARY KEY,
        customer_id TEXT NOT NULL,
        account_type TEXT NOT NULL,
        balance REAL NOT NULL,
        currency TEXT DEFAULT 'USD',
        status TEXT DEFAULT 'ACTIVE',
        updated_at TEXT NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    );
    """)

    cur.execute("""
    CREATE TABLE employees (
        employee_id TEXT PRIMARY KEY,
        full_name TEXT NOT NULL,
        department TEXT NOT NULL,
        role TEXT NOT NULL,
        email TEXT NOT NULL,
        status TEXT DEFAULT 'ACTIVE'
    );
    """)

    cur.execute("""
    CREATE TABLE transactions (
        txn_id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL,
        amount REAL NOT NULL,
        txn_type TEXT NOT NULL,
        status TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        FOREIGN KEY (account_id) REFERENCES accounts(account_id)
    );
    """)

    # Seed Customers
    customers_data = [
        ("CUST-1001", "Alexander Wright", "alex.wright@apexbank.com", "+1-555-0101", "VERIFIED", "2026-01-15 08:30:00"),
        ("CUST-1002", "Sophia Chen", "sophia.chen@apexbank.com", "+1-555-0102", "VERIFIED", "2026-01-16 09:15:00"),
        ("CUST-1003", "Marcus Vance", "marcus.v@apexbank.com", "+1-555-0103", "VERIFIED", "2026-01-18 11:20:00"),
        ("CUST-1004", "Elena Rostova", "elena.r@apexbank.com", "+1-555-0104", "PENDING", "2026-02-01 14:00:00"),
        ("CUST-1005", "David Kim", "david.kim@apexbank.com", "+1-555-0105", "VERIFIED", "2026-02-03 16:45:00"),
        ("CUST-1006", "Rachel Green", "rachel.g@apexbank.com", "+1-555-0106", "VERIFIED", "2026-02-10 10:10:00"),
        ("CUST-1007", "Tariq Mansour", "tariq.m@apexbank.com", "+1-555-0107", "VERIFIED", "2026-02-12 13:25:00"),
        ("CUST-1008", "Isabella Santos", "isabella.s@apexbank.com", "+1-555-0108", "VERIFIED", "2026-02-14 15:50:00"),
        ("CUST-1009", "Nathaniel Drake", "nathan.d@apexbank.com", "+1-555-0109", "PENDING", "2026-02-20 09:05:00"),
        ("CUST-1010", "Amina Al-Sayed", "amina.as@apexbank.com", "+1-555-0110", "VERIFIED", "2026-02-25 12:40:00")
    ]
    cur.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)", customers_data)

    # Seed Accounts
    accounts_data = [
        ("ACC-2001", "CUST-1001", "CHECKING", 12500.00, "USD", "ACTIVE", "2026-03-01 10:00:00"),
        ("ACC-2002", "CUST-1002", "SAVINGS", 48250.75, "USD", "ACTIVE", "2026-03-01 10:05:00"),
        ("ACC-2003", "CUST-1003", "INVESTMENT", 154000.00, "USD", "ACTIVE", "2026-03-01 10:10:00"),
        ("ACC-2004", "CUST-1004", "CHECKING", 3200.50, "USD", "FROZEN", "2026-03-01 10:15:00"),
        ("ACC-2005", "CUST-1005", "SAVINGS", 8940.20, "USD", "ACTIVE", "2026-03-01 10:20:00"),
        ("ACC-2006", "CUST-1006", "CHECKING", 6700.00, "USD", "ACTIVE", "2026-03-01 10:25:00"),
        ("ACC-2007", "CUST-1007", "SAVINGS", 23150.00, "USD", "ACTIVE", "2026-03-01 10:30:00"),
        ("ACC-2008", "CUST-1008", "CHECKING", 1500.00, "USD", "ACTIVE", "2026-03-01 10:35:00"),
        ("ACC-2009", "CUST-1009", "INVESTMENT", 75000.00, "USD", "ACTIVE", "2026-03-01 10:40:00"),
        ("ACC-2010", "CUST-1010", "CHECKING", 11200.00, "USD", "ACTIVE", "2026-03-01 10:45:00")
    ]
    cur.executemany("INSERT INTO accounts VALUES (?, ?, ?, ?, ?, ?, ?)", accounts_data)

    # Seed Employees
    employees_data = [
        ("EMP-3001", "Sarah Connor", "Retail Banking", "Branch Manager", "sarah.c@apexbank.com", "ACTIVE"),
        ("EMP-3002", "James Wilson", "Fraud & Risk", "Chief Risk Officer", "james.w@apexbank.com", "ACTIVE"),
        ("EMP-3003", "Maya Lin", "Treasury", "Treasury Analyst", "maya.l@apexbank.com", "ACTIVE"),
        ("EMP-3004", "Lucas Miller", "Fraud & Risk", "Senior Risk Analyst", "lucas.m@apexbank.com", "ACTIVE"),
        ("EMP-3005", "Chloe Bennett", "Retail Banking", "Senior Loan Officer", "chloe.b@apexbank.com", "ACTIVE"),
        ("EMP-3006", "Gabriel Rossi", "IT & Security", "Database Administrator", "gabriel.r@apexbank.com", "ACTIVE")
    ]
    cur.executemany("INSERT INTO employees VALUES (?, ?, ?, ?, ?, ?)", employees_data)

    # Seed Transactions
    transactions_data = [
        ("TXN-5001", "ACC-2001", 1500.00, "DEPOSIT", "SETTLED", "2026-03-01 11:00:00"),
        ("TXN-5002", "ACC-2002", 200.00, "WITHDRAWAL", "SETTLED", "2026-03-01 11:15:00"),
        ("TXN-5003", "ACC-2003", 5000.00, "TRANSFER", "SETTLED", "2026-03-01 11:30:00"),
        ("TXN-5004", "ACC-2001", 350.25, "WITHDRAWAL", "SETTLED", "2026-03-01 12:00:00"),
        ("TXN-5005", "ACC-2004", 1000.00, "DEPOSIT", "FLAGGED", "2026-03-01 12:20:00"),
        ("TXN-5006", "ACC-2005", 450.00, "DEPOSIT", "SETTLED", "2026-03-01 12:45:00"),
        ("TXN-5007", "ACC-2006", 1200.00, "TRANSFER", "SETTLED", "2026-03-01 13:10:00"),
        ("TXN-5008", "ACC-2007", 750.00, "WITHDRAWAL", "SETTLED", "2026-03-01 13:35:00"),
        ("TXN-5009", "ACC-2008", 300.00, "DEPOSIT", "SETTLED", "2026-03-01 14:00:00"),
        ("TXN-5010", "ACC-2009", 10000.00, "DEPOSIT", "SETTLED", "2026-03-01 14:20:00"),
        ("TXN-5011", "ACC-2010", 600.00, "WITHDRAWAL", "SETTLED", "2026-03-01 14:50:00"),
        ("TXN-5012", "ACC-2002", 150.00, "WITHDRAWAL", "SETTLED", "2026-03-01 15:15:00"),
        ("TXN-5013", "ACC-2003", 2500.00, "DEPOSIT", "SETTLED", "2026-03-01 15:30:00"),
        ("TXN-5014", "ACC-2006", 80.00, "WITHDRAWAL", "SETTLED", "2026-03-01 15:45:00"),
        ("TXN-5015", "ACC-2007", 3200.00, "TRANSFER", "SETTLED", "2026-03-01 16:00:00")
    ]
    cur.executemany("INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?)", transactions_data)

    conn.commit()
    conn.close()
    print(f"Created primary database: {path}")


def create_bank_replica(path, primary_path):
    if os.path.exists(path):
        os.remove(path)
    
    conn = sqlite3.connect(path)
    cur = conn.cursor()

    # Create tables without strict constraints on accounts to allow duplicate demonstration
    cur.execute("""
    CREATE TABLE customers (
        customer_id TEXT PRIMARY KEY,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT,
        kyc_status TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE accounts (
        account_id TEXT,
        customer_id TEXT NOT NULL,
        account_type TEXT NOT NULL,
        balance REAL NOT NULL,
        currency TEXT DEFAULT 'USD',
        status TEXT DEFAULT 'ACTIVE',
        updated_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE employees (
        employee_id TEXT PRIMARY KEY,
        full_name TEXT NOT NULL,
        department TEXT NOT NULL,
        role TEXT NOT NULL,
        email TEXT NOT NULL,
        status TEXT DEFAULT 'ACTIVE'
    );
    """)

    cur.execute("""
    CREATE TABLE transactions (
        txn_id TEXT PRIMARY KEY,
        account_id TEXT NOT NULL,
        amount REAL NOT NULL,
        txn_type TEXT NOT NULL,
        status TEXT NOT NULL,
        timestamp TEXT NOT NULL
    );
    """)

    # Copy data from primary with intentional discrepancies
    src = sqlite3.connect(primary_path)
    src.row_factory = sqlite3.Row
    s_cur = src.cursor()

    # 1. Customers:
    # - CUST-1005 is omitted (MISSING in replica)
    # - CUST-1002 email is different (VALUE MISMATCH: 'sophia.chen@oldmail.org')
    # - CUST-9999 added (EXTRA / PHANTOM in replica)
    for row in s_cur.execute("SELECT * FROM customers").fetchall():
        cid = row["customer_id"]
        if cid == "CUST-1005":
            continue # Missing in replica
        email = "sophia.chen@oldmail.org" if cid == "CUST-1002" else row["email"]
        cur.execute("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)", 
                    (cid, row["full_name"], email, row["phone"], row["kyc_status"], row["created_at"]))
    
    # Extra record in replica
    cur.execute("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)",
                ("CUST-9999", "Phantom Rogue Account", "phantom@darknet.org", "+1-555-9999", "PENDING", "2026-03-01 00:00:00"))

    # 2. Accounts:
    # - ACC-2001 balance is 9500.00 instead of 12500.00 (VALUE MISMATCH)
    # - ACC-2004 status is 'ACTIVE' instead of 'FROZEN' (VALUE MISMATCH)
    # - ACC-2008 is omitted (MISSING in replica)
    # - ACC-2002 is inserted twice (DUPLICATE in replica)
    for row in s_cur.execute("SELECT * FROM accounts").fetchall():
        aid = row["account_id"]
        if aid == "ACC-2008":
            continue # Missing in replica
        balance = 9500.00 if aid == "ACC-2001" else row["balance"]
        status = "ACTIVE" if aid == "ACC-2004" else row["status"]
        cur.execute("INSERT INTO accounts VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (aid, row["customer_id"], row["account_type"], balance, row["currency"], status, row["updated_at"]))
        if aid == "ACC-2002":
            # Duplicate entry!
            cur.execute("INSERT INTO accounts VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (aid, row["customer_id"], row["account_type"], balance, row["currency"], status, row["updated_at"]))

    # 3. Employees:
    # - EMP-3004 role is 'Risk Analyst' (VALUE MISMATCH, primary is 'Senior Risk Analyst')
    for row in s_cur.execute("SELECT * FROM employees").fetchall():
        eid = row["employee_id"]
        role = "Risk Analyst" if eid == "EMP-3004" else row["role"]
        cur.execute("INSERT INTO employees VALUES (?, ?, ?, ?, ?, ?)",
                    (eid, row["full_name"], row["department"], role, row["email"], row["status"]))

    # 4. Transactions:
    # - TXN-5012 is omitted (MISSING in replica)
    # - TXN-8888 is inserted (EXTRA in replica)
    for row in s_cur.execute("SELECT * FROM transactions").fetchall():
        tid = row["txn_id"]
        if tid == "TXN-5012":
            continue # Missing in replica
        cur.execute("INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?)",
                    (tid, row["account_id"], row["amount"], row["txn_type"], row["status"], row["timestamp"]))
    
    cur.execute("INSERT INTO transactions VALUES (?, ?, ?, ?, ?, ?)",
                ("TXN-8888", "ACC-2001", 999.99, "DEPOSIT", "SETTLED", "2026-03-01 17:00:00"))

    src.close()
    conn.commit()
    conn.close()
    print(f"Created replica database with intentional discrepancies: {path}")


def create_bank_transactions(path):
    if os.path.exists(path):
        os.remove(path)
    
    conn = sqlite3.connect(path)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE incoming_transactions (
        txn_ref TEXT,
        account_ref TEXT,
        customer_ref TEXT,
        amount REAL,
        currency TEXT,
        txn_channel TEXT,
        sender_email TEXT,
        status TEXT,
        received_at TEXT
    );
    """)

    cur.execute("""
    CREATE TABLE customer_staging (
        staging_id TEXT PRIMARY KEY,
        full_name TEXT,
        email TEXT,
        phone TEXT,
        national_id TEXT,
        kyc_status TEXT,
        submitted_at TEXT
    );
    """)

    # Seed Incoming Transactions with intentional data quality issues:
    # 1. TXN-IN-9001: Clean record
    # 2. TXN-IN-9002: NULL customer_ref (Missing mandatory info)
    # 3. TXN-IN-9003: Duplicate transaction entry (Repeated row)
    # 4. TXN-IN-9004: Broken customer reference ('CUST-8888' does not exist in primary)
    # 5. TXN-IN-9005: Negative deposit amount (-450.00) (Invalid range / data anomaly)
    # 6. TXN-IN-9006: NULL amount
    # 7. TXN-IN-9007: Malformed email ('johndoe@@invalid..com')
    # 8. TXN-IN-9008: Clean record
    txns = [
        ("TXN-IN-9001", "ACC-2001", "CUST-1001", 350.00, "USD", "MOBILE_APP", "alex.wright@apexbank.com", "SETTLED", "2026-03-02 08:15:00"),
        ("TXN-IN-9002", "ACC-2002", None, 120.00, "USD", "WEB_PORTAL", "sophia.chen@apexbank.com", "PENDING", "2026-03-02 08:30:00"),
        ("TXN-IN-9003", "ACC-2003", "CUST-1003", 500.00, "USD", "ATM", "marcus.v@apexbank.com", "SETTLED", "2026-03-02 08:45:00"),
        ("TXN-IN-9003", "ACC-2003", "CUST-1003", 500.00, "USD", "ATM", "marcus.v@apexbank.com", "SETTLED", "2026-03-02 08:45:00"), # Duplicate!
        ("TXN-IN-9004", "ACC-2004", "CUST-8888", 950.00, "USD", "WIRE_TRANSFER", "external@partner.org", "FLAGGED", "2026-03-02 09:00:00"),
        ("TXN-IN-9005", "ACC-2005", "CUST-1005", -450.00, "USD", "MERCHANT", "david.kim@apexbank.com", "ERROR", "2026-03-02 09:15:00"),
        ("TXN-IN-9006", "ACC-2006", "CUST-1006", None, "USD", "MOBILE_APP", "rachel.g@apexbank.com", "PENDING", "2026-03-02 09:30:00"),
        ("TXN-IN-9007", "ACC-2007", "CUST-1007", 75.00, "USD", "POS", "johndoe@@invalid..com", "SETTLED", "2026-03-02 09:45:00"),
        ("TXN-IN-9008", "ACC-2008", "CUST-1008", 210.00, "USD", "WEB_PORTAL", "isabella.s@apexbank.com", "SETTLED", "2026-03-02 10:00:00")
    ]
    cur.executemany("INSERT INTO incoming_transactions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", txns)

    # Seed Customer Staging with intentional quality issues:
    # - STG-101: Clean
    # - STG-102: Invalid email format ('marcus.a.invalid-email')
    # - STG-103: NULL email and NULL phone
    # - STG-104 & STG-105: Duplicate email ('duplicate.applicant@apexbank.com')
    # - STG-106: Missing national_id (NULL)
    staging = [
        ("STG-101", "Jonathan Pierce", "jonathan.p@apexbank.com", "+1-555-0201", "NAT-882190", "VERIFIED", "2026-03-02 10:15:00"),
        ("STG-102", "Marcus Alvarez", "marcus.a.invalid-email", "+1-555-0202", "NAT-882191", "PENDING", "2026-03-02 10:30:00"),
        ("STG-103", "Fatima Zahra", None, None, "NAT-882192", "PENDING", "2026-03-02 10:45:00"),
        ("STG-104", "Lucas Bennett", "duplicate.applicant@apexbank.com", "+1-555-0204", "NAT-882193", "VERIFIED", "2026-03-02 11:00:00"),
        ("STG-105", "Leon Bennett", "duplicate.applicant@apexbank.com", "+1-555-0205", "NAT-882194", "PENDING", "2026-03-02 11:15:00"),
        ("STG-106", "Clara Oswald", "clara.o@apexbank.com", "+1-555-0206", None, "PENDING", "2026-03-02 11:30:00")
    ]
    cur.executemany("INSERT INTO customer_staging VALUES (?, ?, ?, ?, ?, ?, ?)", staging)

    conn.commit()
    conn.close()
    print(f"Created transactions & staging database: {path}")


def register_connections_in_chainguard():
    """Ensures the 3 bank databases are registered in system_connections inside chainguard.db."""
    conn = sqlite3.connect(SYSTEM_DB_PATH)
    cur = conn.cursor()

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Clear outdated local profiles or update them
    cur.execute("DELETE FROM system_connections WHERE file_path LIKE '%bank_%.db';")

    connections = [
        ("Bank Primary Core (Source Node)", "sqlite", "localhost", 3306, "root", "", "bank_primary.db", PRIMARY_DB_PATH, "connected", now, None, now),
        ("Bank Replica Core (Target Node)", "sqlite", "localhost", 3306, "root", "", "bank_replica.db", REPLICA_DB_PATH, "connected", now, None, now),
        ("Bank Transactions & Staging Node", "sqlite", "localhost", 3306, "root", "", "bank_transactions.db", TRANSACTIONS_DB_PATH, "connected", now, None, now)
    ]

    cur.executemany("""
    INSERT INTO system_connections (name, db_type, host, port, username, password_enc, database_name, file_path, status, last_tested, error_message, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, connections)

    conn.commit()
    conn.close()
    print("Registered sample database connections into chainguard.db")


def main():
    print("Generating ChainGuard Banking Sample Databases...")
    create_bank_primary(PRIMARY_DB_PATH)
    create_bank_replica(REPLICA_DB_PATH, PRIMARY_DB_PATH)
    create_bank_transactions(TRANSACTIONS_DB_PATH)
    register_connections_in_chainguard()
    print("All sample databases created and registered successfully!")


if __name__ == "__main__":
    main()
