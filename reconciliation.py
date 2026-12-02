"""
Reconciliation Engine for ChainGuard
Provides backwards-compatible interface delegating to the modular
PrimaryReplicaEngine in reconciliation.primary_replica and DataQualityEngine.
"""

from typing import List, Dict, Any, Optional
from reconciliation.base import normalize_value, values_are_equal
from reconciliation.primary_replica import PrimaryReplicaEngine
from reconciliation.cross_database import CrossDatabaseEngine
from reconciliation.explainer import AnomalyExplainer
from reconciliation.quality_checker import DataQualityEngine


class ReconciliationEngine:
    """Core reconciliation and database consistency monitoring engine."""

    @classmethod
    def run_audit(
        cls,
        source_table: str = "primary_ledger",
        target_table: str = "replica_ledger",
        primary_key: str = "txn_id",
        compare_columns: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Executes a full consistency audit between source_table and target_table.
        Delegates to the enterprise PrimaryReplicaEngine.
        """
        return PrimaryReplicaEngine.run_audit(
            source_table=source_table,
            target_table=target_table,
            primary_key=primary_key,
            compare_columns=compare_columns
        )
