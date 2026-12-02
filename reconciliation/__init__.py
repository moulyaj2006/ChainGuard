"""
ChainGuard Reconciliation Engine Package
Exposes Mode 1 (Primary-Replica), Mode 2 (Cross-Database), Data Quality Engine,
Multi-Database Monitor, and Smart Explainer.
"""

from reconciliation.base import normalize_value, values_are_equal
from reconciliation.primary_replica import PrimaryReplicaEngine
from reconciliation.cross_database import CrossDatabaseEngine
from reconciliation.explainer import AnomalyExplainer
from reconciliation.quality_checker import DataQualityEngine
from reconciliation.multi_db_monitor import MultiDatabaseMonitor

# Backwards compatibility alias
class ReconciliationEngine:
    @classmethod
    def run_audit(cls, *args, **kwargs):
        return PrimaryReplicaEngine.run_audit(*args, **kwargs)

__all__ = [
    "ReconciliationEngine",
    "PrimaryReplicaEngine",
    "CrossDatabaseEngine",
    "DataQualityEngine",
    "MultiDatabaseMonitor",
    "AnomalyExplainer",
    "normalize_value",
    "values_are_equal"
]
