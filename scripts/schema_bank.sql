-- ====================================================================
-- ChainGuard Banking Sample Databases Schema Documentation
-- ====================================================================

-- 1. PRIMARY LEDGER DATABASE (bank_primary.db)
-- Models the authoritative source of truth for the retail banking core.

CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT,
    kyc_status TEXT NOT NULL CHECK(kyc_status IN ('VERIFIED', 'PENDING', 'REJECTED')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    account_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    account_type TEXT NOT NULL CHECK(account_type IN ('CHECKING', 'SAVINGS', 'INVESTMENT')),
    balance REAL NOT NULL,
    currency TEXT DEFAULT 'USD',
    status TEXT DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE', 'FROZEN', 'CLOSED')),
    updated_at TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE IF NOT EXISTS employees (
    employee_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    department TEXT NOT NULL,
    role TEXT NOT NULL,
    email TEXT NOT NULL,
    status TEXT DEFAULT 'ACTIVE'
);

CREATE TABLE IF NOT EXISTS transactions (
    txn_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    amount REAL NOT NULL,
    txn_type TEXT NOT NULL CHECK(txn_type IN ('DEPOSIT', 'WITHDRAWAL', 'TRANSFER')),
    status TEXT NOT NULL CHECK(status IN ('SETTLED', 'PENDING', 'FLAGGED')),
    timestamp TEXT NOT NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id)
);

-- 2. REPLICA LEDGER DATABASE (bank_replica.db)
-- Identical schema to bank_primary.db, but contains real-world data drift:
-- - Missing records (replication lag or dropped CDC stream)
-- - Extra records (rogue phantom entries)
-- - Column value mismatches (un-synced balances or status)
-- - Duplicate entries

-- 3. TRANSACTIONS & INGESTION DATABASE (bank_transactions.db)
-- Models third-party payment gateway ingestion and customer onboarding staging.
-- Used for Data Quality Checks and Cross-DB Referential Integrity.

CREATE TABLE IF NOT EXISTS incoming_transactions (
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

CREATE TABLE IF NOT EXISTS customer_staging (
    staging_id TEXT PRIMARY KEY,
    full_name TEXT,
    email TEXT,
    phone TEXT,
    national_id TEXT,
    kyc_status TEXT,
    submitted_at TEXT
);
