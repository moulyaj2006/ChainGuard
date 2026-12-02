-- ===================================================================
-- ChainGuard Enterprise Database Platform Schema
-- Compatible with both MySQL 8.x and SQLite 3.x
-- ===================================================================

-- 1. Primary Source Ledger Table (Preserved for Mode 1 & Existing Tests)
CREATE TABLE IF NOT EXISTS primary_ledger (
    txn_id VARCHAR(50) PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL,
    customer_name VARCHAR(100) NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    currency VARCHAR(10) DEFAULT 'USD',
    status VARCHAR(30) NOT NULL,
    created_at VARCHAR(50) NOT NULL
);

-- 2. Replica Ledger Table (Preserved for Mode 1 & Existing Tests)
CREATE TABLE IF NOT EXISTS replica_ledger (
    txn_id VARCHAR(50) PRIMARY KEY,
    account_id VARCHAR(50) NOT NULL,
    customer_name VARCHAR(100) NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    currency VARCHAR(10) DEFAULT 'USD',
    status VARCHAR(30) NOT NULL,
    created_at VARCHAR(50) NOT NULL
);

-- 3. Legacy Audit History Table (Preserved for backwards compatibility)
CREATE TABLE IF NOT EXISTS audit_history (
    id INTEGER PRIMARY KEY,
    audit_timestamp VARCHAR(50) NOT NULL,
    source_table VARCHAR(100) NOT NULL,
    target_table VARCHAR(100) NOT NULL,
    total_source INTEGER NOT NULL,
    total_target INTEGER NOT NULL,
    missing_count INTEGER NOT NULL,
    extra_count INTEGER NOT NULL,
    mismatch_count INTEGER NOT NULL,
    match_count INTEGER NOT NULL,
    consistency_score DECIMAL(5, 2) NOT NULL
);

-- ===================================================================
-- PLATFORM ENTERPRISE ENTITIES
-- ===================================================================

-- 4. Managed Database Connections
CREATE TABLE IF NOT EXISTS system_connections (
    id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    db_type VARCHAR(30) NOT NULL, -- 'sqlite', 'mysql', 'postgresql'
    host VARCHAR(100) DEFAULT 'localhost',
    port INTEGER DEFAULT 3306,
    username VARCHAR(100) DEFAULT 'root',
    password_enc VARCHAR(255) DEFAULT '',
    database_name VARCHAR(100) NOT NULL,
    file_path VARCHAR(255) DEFAULT '',
    status VARCHAR(30) DEFAULT 'untested', -- 'connected', 'failed', 'untested'
    last_tested VARCHAR(50),
    error_message TEXT,
    created_at VARCHAR(50) NOT NULL
);

-- 5. Cross-Database & Table Relationships
CREATE TABLE IF NOT EXISTS system_relationships (
    id INTEGER PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    source_conn_id INTEGER,
    source_table VARCHAR(100) NOT NULL,
    source_column VARCHAR(100) NOT NULL,
    target_conn_id INTEGER,
    target_table VARCHAR(100) NOT NULL,
    target_column VARCHAR(100) NOT NULL,
    relationship_type VARCHAR(50) DEFAULT 'foreign_key', -- 'foreign_key', 'amount_equality', 'status_dependency', 'quantity_match'
    description TEXT,
    is_active INTEGER DEFAULT 1,
    created_at VARCHAR(50) NOT NULL
);

-- 6. Configurable Business Validation Rules
CREATE TABLE IF NOT EXISTS system_validation_rules (
    id INTEGER PRIMARY KEY,
    rule_code VARCHAR(100) UNIQUE NOT NULL,
    name VARCHAR(150) NOT NULL,
    description TEXT,
    rule_type VARCHAR(50) NOT NULL, -- 'referential', 'financial', 'workflow', 'inventory', 'duplicates'
    parameters_json TEXT,
    severity VARCHAR(20) DEFAULT 'CRITICAL', -- 'CRITICAL', 'WARNING', 'INFO'
    is_enabled INTEGER DEFAULT 1,
    created_at VARCHAR(50) NOT NULL
);

-- 7. Audit Execution Runs (Mode 1 & Mode 2)
CREATE TABLE IF NOT EXISTS system_audits (
    id INTEGER PRIMARY KEY,
    audit_type VARCHAR(50) NOT NULL, -- 'primary_replica', 'cross_database'
    name VARCHAR(150) NOT NULL,
    status VARCHAR(30) NOT NULL, -- 'RUNNING', 'COMPLETED', 'FAILED'
    start_time VARCHAR(50) NOT NULL,
    end_time VARCHAR(50),
    duration_ms INTEGER DEFAULT 0,
    source_info TEXT,
    target_info TEXT,
    total_records INTEGER DEFAULT 0,
    matching_count INTEGER DEFAULT 0,
    missing_count INTEGER DEFAULT 0,
    extra_count INTEGER DEFAULT 0,
    duplicate_count INTEGER DEFAULT 0,
    mismatch_count INTEGER DEFAULT 0,
    integrity_violation_count INTEGER DEFAULT 0,
    consistency_score DECIMAL(5, 2) DEFAULT 0.0,
    summary_json TEXT,
    created_at VARCHAR(50) NOT NULL
);

-- 8. Discrepancy Records (Persistent granular findings)
CREATE TABLE IF NOT EXISTS system_discrepancies (
    id INTEGER PRIMARY KEY,
    audit_id INTEGER NOT NULL,
    discrepancy_type VARCHAR(50) NOT NULL, -- 'MISSING', 'EXTRA', 'DUPLICATE', 'VALUE_MISMATCH', 'SCHEMA_MISMATCH', 'BROKEN_REFERENCE', 'AMOUNT_MISMATCH', 'STATE_VIOLATION'
    severity VARCHAR(20) DEFAULT 'CRITICAL', -- 'CRITICAL', 'WARNING', 'INFO'
    table_name VARCHAR(100) NOT NULL,
    record_id VARCHAR(100) NOT NULL,
    details_json TEXT NOT NULL,
    status VARCHAR(30) DEFAULT 'OPEN', -- 'OPEN', 'REVIEWED', 'RESOLVED'
    resolution_note TEXT,
    created_at VARCHAR(50) NOT NULL
);

-- 9. System Alerts
CREATE TABLE IF NOT EXISTS system_alerts (
    id INTEGER PRIMARY KEY,
    audit_id INTEGER,
    alert_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20) NOT NULL, -- 'CRITICAL', 'WARNING', 'INFO'
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    source_entity VARCHAR(100),
    status VARCHAR(30) DEFAULT 'UNRESOLVED', -- 'UNRESOLVED', 'REVIEWED', 'RESOLVED'
    created_at VARCHAR(50) NOT NULL
);

-- 10. System Application Settings
CREATE TABLE IF NOT EXISTS system_settings (
    setting_key VARCHAR(100) PRIMARY KEY,
    setting_value TEXT NOT NULL,
    description TEXT,
    updated_at VARCHAR(50) NOT NULL
);

-- ===================================================================
-- E-COMMERCE CROSS-DATABASE TESTBED SCENARIO (MODE 2)
-- ===================================================================

-- 11. Customers Database Entity
CREATE TABLE IF NOT EXISTS ec_customers (
    customer_id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL,
    tier VARCHAR(30) DEFAULT 'STANDARD',
    status VARCHAR(30) DEFAULT 'ACTIVE',
    created_at VARCHAR(50) NOT NULL
);

-- 12. Products & Catalog Entity
CREATE TABLE IF NOT EXISTS ec_products (
    product_id VARCHAR(50) PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    name VARCHAR(150) NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    status VARCHAR(30) DEFAULT 'AVAILABLE',
    created_at VARCHAR(50) NOT NULL
);

-- 13. Orders Entity
CREATE TABLE IF NOT EXISTS ec_orders (
    order_id VARCHAR(50) PRIMARY KEY,
    customer_id VARCHAR(50) NOT NULL,
    order_date VARCHAR(50) NOT NULL,
    total_amount DECIMAL(10, 2) NOT NULL,
    order_status VARCHAR(30) NOT NULL, -- 'PENDING', 'PROCESSING', 'COMPLETED', 'CANCELLED'
    created_at VARCHAR(50) NOT NULL
);

-- 14. Order Items Entity
CREATE TABLE IF NOT EXISTS ec_order_items (
    item_id VARCHAR(50) PRIMARY KEY,
    order_id VARCHAR(50) NOT NULL,
    product_id VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    item_total DECIMAL(10, 2) NOT NULL
);

-- 15. Payments Entity
CREATE TABLE IF NOT EXISTS ec_payments (
    payment_id VARCHAR(50) PRIMARY KEY,
    order_id VARCHAR(50) NOT NULL,
    payment_amount DECIMAL(10, 2) NOT NULL,
    payment_status VARCHAR(30) NOT NULL, -- 'PENDING', 'SETTLED', 'FAILED', 'REFUNDED'
    payment_method VARCHAR(50) DEFAULT 'CREDIT_CARD',
    payment_date VARCHAR(50) NOT NULL
);

-- 16. Inventory Ledger Entity
CREATE TABLE IF NOT EXISTS ec_inventory (
    inventory_id VARCHAR(50) PRIMARY KEY,
    product_id VARCHAR(50) NOT NULL,
    quantity_available INTEGER NOT NULL,
    quantity_reserved INTEGER NOT NULL,
    last_updated VARCHAR(50) NOT NULL
);

-- 17. Shipments Entity
CREATE TABLE IF NOT EXISTS ec_shipments (
    shipment_id VARCHAR(50) PRIMARY KEY,
    order_id VARCHAR(50) NOT NULL,
    tracking_number VARCHAR(100) NOT NULL,
    shipment_status VARCHAR(30) NOT NULL, -- 'PENDING', 'DISPATCHED', 'DELIVERED', 'RETURNED'
    shipped_date VARCHAR(50)
);

-- ===================================================================
-- EXTENDED MONITORING MODULES (v4.0)
-- ===================================================================

-- 18. Schema Evolution Snapshots
CREATE TABLE IF NOT EXISTS schema_snapshots (
    id INTEGER PRIMARY KEY,
    connection_id INTEGER NOT NULL,
    database_name VARCHAR(150) NOT NULL,
    snapshot_label VARCHAR(150),
    schema_json TEXT NOT NULL,
    table_count INTEGER NOT NULL DEFAULT 0,
    schema_hash VARCHAR(64) NOT NULL,
    created_at VARCHAR(50) NOT NULL,
    FOREIGN KEY (connection_id) REFERENCES system_connections(id) ON DELETE CASCADE
);

-- 19. Schema Evolution Change History
CREATE TABLE IF NOT EXISTS schema_changes (
    id INTEGER PRIMARY KEY,
    connection_id INTEGER NOT NULL,
    previous_snapshot_id INTEGER,
    current_snapshot_id INTEGER NOT NULL,
    change_type VARCHAR(50) NOT NULL, -- 'TABLE_ADDED', 'TABLE_REMOVED', 'COLUMN_ADDED', 'COLUMN_REMOVED', 'COLUMN_TYPE_CHANGED', 'COLUMN_CONSTRAINT_CHANGED'
    table_name VARCHAR(150) NOT NULL,
    column_name VARCHAR(150),
    old_value TEXT,
    new_value TEXT,
    severity VARCHAR(20) NOT NULL DEFAULT 'WARNING', -- 'CRITICAL', 'WARNING', 'INFO'
    details_json TEXT,
    detected_at VARCHAR(50) NOT NULL,
    FOREIGN KEY (connection_id) REFERENCES system_connections(id) ON DELETE CASCADE,
    FOREIGN KEY (previous_snapshot_id) REFERENCES schema_snapshots(id) ON DELETE SET NULL,
    FOREIGN KEY (current_snapshot_id) REFERENCES schema_snapshots(id) ON DELETE CASCADE
);

-- 20. Database Backup & Restore History
CREATE TABLE IF NOT EXISTS database_backups (
    id INTEGER PRIMARY KEY,
    connection_id INTEGER,
    database_name VARCHAR(150) NOT NULL,
    source_file_path VARCHAR(500) NOT NULL,
    backup_filename VARCHAR(255) NOT NULL UNIQUE,
    backup_file_path VARCHAR(500) NOT NULL,
    file_size_bytes INTEGER NOT NULL DEFAULT 0,
    checksum_sha256 VARCHAR(64) NOT NULL,
    backup_type VARCHAR(30) NOT NULL DEFAULT 'MANUAL', -- 'MANUAL', 'PRE_RESTORE'
    status VARCHAR(30) NOT NULL DEFAULT 'COMPLETED', -- 'COMPLETED', 'FAILED', 'RESTORED'
    notes TEXT,
    created_at VARCHAR(50) NOT NULL,
    FOREIGN KEY (connection_id) REFERENCES system_connections(id) ON DELETE SET NULL
);

-- 21. Query Performance Monitor Logs
CREATE TABLE IF NOT EXISTS query_performance_logs (
    id INTEGER PRIMARY KEY,
    connection_id INTEGER,
    database_name VARCHAR(150) NOT NULL,
    operation_name VARCHAR(150) NOT NULL,
    query_type VARCHAR(50) NOT NULL, -- 'SELECT', 'PRAGMA', 'RECONCILIATION', 'QUALITY_CHECK', 'SCHEMA_INSPECT', 'DEPENDENCY_SCAN', 'BACKUP', 'SAFE_QUERY'
    query_preview TEXT NOT NULL,
    execution_time_ms REAL NOT NULL,
    rows_returned INTEGER NOT NULL DEFAULT 0,
    is_slow INTEGER NOT NULL DEFAULT 0,
    threshold_ms REAL NOT NULL DEFAULT 50.0,
    status VARCHAR(20) NOT NULL DEFAULT 'SUCCESS', -- 'SUCCESS', 'ERROR'
    error_message TEXT,
    executed_at VARCHAR(50) NOT NULL,
    FOREIGN KEY (connection_id) REFERENCES system_connections(id) ON DELETE SET NULL
);
