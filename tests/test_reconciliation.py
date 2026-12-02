"""
Unit Tests for ChainGuard Reconciliation Engine
Verifies missing records, extra records, value mismatches, score calculation,
and resolution SQL generation.
"""

import pytest
from database import Database
from seed_data import seed_database
from reconciliation import ReconciliationEngine, normalize_value


@pytest.fixture(autouse=True)
def setup_test_db():
    """Initializes and seeds the database before each test."""
    seed_database()


def test_normalize_value():
    """Tests normalization of various numeric and string formats."""
    assert normalize_value(10.5000) == 10.5
    assert normalize_value("10.50") == 10.5
    assert normalize_value("  hello ") == "hello"
    assert normalize_value(None) is None


def test_reconciliation_deliberate_anomalies():
    """Verifies that the engine detects the exact known anomalies in seed data."""
    report = ReconciliationEngine.run_audit(
        source_table="primary_ledger",
        target_table="replica_ledger",
        primary_key="txn_id"
    )

    summary = report["summary"]
    discrepancies = report["discrepancies"]

    # 1. Total counts
    assert summary["total_source_records"] == 12
    assert summary["total_target_records"] == 12
    assert summary["total_unique_records"] == 14

    # 2. Exact matches
    assert summary["matching_count"] == 6

    # 3. Missing in Replica (TXN-1011, TXN-1012)
    missing_ids = [r["txn_id"] for r in discrepancies["missing"]]
    assert summary["missing_count"] == 2
    assert "TXN-1011" in missing_ids
    assert "TXN-1012" in missing_ids

    # 4. Extra in Replica (TXN-1013, TXN-1014)
    extra_ids = [r["txn_id"] for r in discrepancies["extra"]]
    assert summary["extra_count"] == 2
    assert "TXN-1013" in extra_ids
    assert "TXN-1014" in extra_ids

    # 5. Value Mismatches (TXN-1007, TXN-1008, TXN-1009, TXN-1010)
    mismatches = {m["key"]: m["differences"] for m in discrepancies["mismatched"]}
    assert summary["mismatch_count"] == 4
    assert "TXN-1007" in mismatches  # Amount mismatch (1250 vs 950)
    assert "TXN-1008" in mismatches  # Status mismatch (COMPLETED vs PENDING)
    assert "TXN-1009" in mismatches  # Status mismatch (REFUNDED vs FAILED)
    assert "TXN-1010" in mismatches  # Name mismatch

    # 6. Consistency Score
    # 6 matches out of 14 unique records = (6/14)*100 = 42.86%
    assert summary["consistency_score"] == 42.86


def test_resolution_sql_generation():
    """Verifies that remediation statements are generated for all discrepancies."""
    report = ReconciliationEngine.run_audit()
    sql_stmts = report["resolution_sql"]

    assert len(sql_stmts) == 8  # 2 INSERTs + 2 DELETEs + 4 UPDATEs

    # Verify statement types
    inserts = [s for s in sql_stmts if s.startswith("INSERT INTO `replica_ledger`")]
    deletes = [s for s in sql_stmts if s.startswith("DELETE FROM `replica_ledger`")]
    updates = [s for s in sql_stmts if s.startswith("UPDATE `replica_ledger`")]

    assert len(inserts) == 2
    assert len(deletes) == 2
    assert len(updates) == 4


def test_perfect_consistency_after_sync():
    """Verifies 100% consistency when target table matches source table exactly."""
    # Copy all primary_ledger records to replica_ledger
    Database.execute_non_query("DELETE FROM replica_ledger;")
    Database.execute_non_query("INSERT INTO replica_ledger SELECT * FROM primary_ledger;")

    report = ReconciliationEngine.run_audit()
    summary = report["summary"]

    assert summary["missing_count"] == 0
    assert summary["extra_count"] == 0
    assert summary["mismatch_count"] == 0
    assert summary["consistency_score"] == 100.0
    assert len(report["resolution_sql"]) == 0
