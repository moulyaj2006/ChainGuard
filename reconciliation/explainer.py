"""
ChainGuard Smart Anomaly Explainer Engine
=========================================
Rule-based expert diagnostic engine that analyzes database discrepancies
and generates actionable, human-readable explanations with read-only investigation queries.

Provides for every anomaly:
1. What happened?
2. Why might it have happened?
3. Which records are affected?
4. What is the possible impact?
5. Recommended investigation steps.
6. Suggested SQL investigation query (Strictly READ-ONLY SELECT).
"""

from typing import Dict, Any, List


class AnomalyExplainer:
    """Rule-based Diagnostic Engine for Database Consistency Discrepancies."""

    @classmethod
    def explain(cls, discrepancy: Dict[str, Any], context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Analyzes a discrepancy item and returns a structured diagnostic report.
        """
        context = context or {}
        disc_type = (
            discrepancy.get("discrepancy_type") or
            discrepancy.get("category") or
            discrepancy.get("type") or
            ""
        ).upper()

        rule_code = discrepancy.get("rule_code") or ""
        table_name = discrepancy.get("table_name") or discrepancy.get("table") or "target_table"
        record_id = str(discrepancy.get("record_id") or discrepancy.get("key") or "N/A")
        details = discrepancy.get("details") or discrepancy

        # Route to specialized explainer handler
        if "MISSING" in disc_type:
            return cls._explain_missing(table_name, record_id, details, context)
        elif "EXTRA" in disc_type:
            return cls._explain_extra(table_name, record_id, details, context)
        elif "VALUE_MISMATCH" in disc_type or "MISMATCH" in disc_type:
            return cls._explain_value_mismatch(table_name, record_id, details, context)
        elif "REFERENTIAL" in disc_type or "FOREIGN_KEY" in disc_type or "FK" in rule_code:
            return cls._explain_referential(table_name, record_id, details, rule_code, context)
        elif "FINANCIAL" in disc_type or "RULE_FIN" in rule_code:
            return cls._explain_financial(table_name, record_id, details, context)
        elif "WORKFLOW" in disc_type or "RULE_STATE" in rule_code:
            return cls._explain_workflow(table_name, record_id, details, context)
        elif "INVENTORY" in disc_type or "RULE_INV" in rule_code:
            return cls._explain_inventory(table_name, record_id, details, context)
        elif "DUPLICATE" in disc_type or "RULE_DUP" in rule_code:
            return cls._explain_duplicate(table_name, record_id, details, context)
        elif "SCHEMA" in disc_type:
            return cls._explain_schema(table_name, record_id, details, context)
        else:
            return cls._explain_generic(disc_type, table_name, record_id, details)

    # -----------------------------------------------------------------
    # 1. MISSING RECORDS IN REPLICA
    # -----------------------------------------------------------------
    @classmethod
    def _explain_missing(cls, table: str, rec_id: str, details: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        src_table = ctx.get("source_table", "primary_source")
        pk_col = ctx.get("primary_key", "id")

        return {
            "anomaly_type": "MISSING_RECORD",
            "title": f"Record {rec_id} Missing in Replica (`{table}`)",
            "severity": "CRITICAL",
            "what_happened": (
                f"Record '{rec_id}' exists in the primary source table '{src_table}', "
                f"but is completely absent from the replica target table '{table}'."
            ),
            "why_it_happened": (
                "This typically occurs due to replication pipeline delays, network timeouts "
                "during Change Data Capture (CDC) streaming, dropped binlog events, or an uncommitted "
                "transaction on the replica instance."
            ),
            "records_affected": f"Record Key: {rec_id} in `{src_table}` (Missing in `{table}`).",
            "possible_impact": (
                "Downstream analytics queries, read-replica consumers, or user dashboard views reading "
                "from this replica will fail to locate this transaction or present incomplete information."
            ),
            "investigation_steps": [
                f"Verify the current replication lag and replica status on `{table}` node.",
                f"Check primary transaction logs to confirm when record '{rec_id}' was committed.",
                f"Inspect replication error logs for skipped events or constraint conflicts.",
                "Review network latency between primary and replica clusters."
            ],
            "suggested_sql": (
                f"-- 1. Inspect source record\n"
                f"SELECT * FROM `{src_table}` WHERE `{pk_col}` = '{rec_id}';\n\n"
                f"-- 2. Confirm absence in replica\n"
                f"SELECT * FROM `{table}` WHERE `{pk_col}` = '{rec_id}';"
            )
        }

    # -----------------------------------------------------------------
    # 2. EXTRA RECORDS IN REPLICA
    # -----------------------------------------------------------------
    @classmethod
    def _explain_extra(cls, table: str, rec_id: str, details: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        src_table = ctx.get("source_table", "primary_source")
        pk_col = ctx.get("primary_key", "id")

        return {
            "anomaly_type": "EXTRA_RECORD",
            "title": f"Phantom Record {rec_id} Found in Replica (`{table}`)",
            "severity": "WARNING",
            "what_happened": (
                f"Record '{rec_id}' was detected in the replica target table '{table}', "
                f"but has no corresponding originating record in the primary table '{src_table}'."
            ),
            "why_it_happened": (
                "Likely caused by direct (out-of-band) writes executed erroneously against the read-replica, "
                "an improper database failover where stale writes lingered, or a DELETE operation on the primary "
                "that failed to propagate downstream."
            ),
            "records_affected": f"Phantom Record Key: {rec_id} in replica table `{table}`.",
            "possible_impact": (
                "Reports derived from this replica will overestimate counts and metrics. Any subsequent primary writes "
                "reusing this key may trigger duplicate key collision errors."
            ),
            "investigation_steps": [
                f"Check database write permission audits to verify if read-only flags are enforced on `{table}`.",
                f"Search primary change logs or soft-delete tables to check if record '{rec_id}' was recently deleted.",
                "Verify whether any migration or testing scripts were executed directly against the replica."
            ],
            "suggested_sql": (
                f"-- 1. Inspect phantom record in replica\n"
                f"SELECT * FROM `{table}` WHERE `{pk_col}` = '{rec_id}';\n\n"
                f"-- 2. Verify absence in primary source\n"
                f"SELECT * FROM `{src_table}` WHERE `{pk_col}` = '{rec_id}';"
            )
        }

    # -----------------------------------------------------------------
    # 3. COLUMN-LEVEL VALUE MISMATCHES
    # -----------------------------------------------------------------
    @classmethod
    def _explain_value_mismatch(cls, table: str, rec_id: str, details: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        src_table = ctx.get("source_table", "primary_source")
        pk_col = ctx.get("primary_key", "id")

        diffs = details.get("differences", [])
        diff_summary = []
        for d in diffs:
            col = d.get("column", "unknown")
            s_val = d.get("source_value")
            t_val = d.get("target_value")
            diff_summary.append(f"Column '{col}' (Primary: '{s_val}' vs Replica: '{t_val}')")
        diff_text = "; ".join(diff_summary) if diff_summary else "Field values differ between instances."

        return {
            "anomaly_type": "VALUE_MISMATCH",
            "title": f"Value Divergence on Record {rec_id} (`{table}`)",
            "severity": "CRITICAL",
            "what_happened": (
                f"Record '{rec_id}' exists in both databases, but cell values have drifted. Specific divergences: {diff_text}"
            ),
            "why_it_happened": (
                "Common causes include in-flight UPDATE statements that have not fully mirrored, "
                "character encoding/collation transformations, differing precision rounding on floating numbers, "
                "or partial column synchronization in replication filters."
            ),
            "records_affected": f"Record '{rec_id}' in `{src_table}` and `{table}`.",
            "possible_impact": (
                "Users may observe inconsistent business states depending on which database server handles their request. "
                "Financial balances, order states, or customer profile edits may appear outdated."
            ),
            "investigation_steps": [
                f"Compare timestamps (`updated_at`, `created_at`) on both nodes to determine which row was modified most recently.",
                "Verify column collation and precision definitions across both database engines.",
                "Inspect whether triggers or stored procedures are modifying target values independently."
            ],
            "suggested_sql": (
                f"-- Compare side-by-side values across both tables\n"
                f"SELECT '{src_table}' AS db_node, * FROM `{src_table}` WHERE `{pk_col}` = '{rec_id}'\n"
                f"UNION ALL\n"
                f"SELECT '{table}' AS db_node, * FROM `{table}` WHERE `{pk_col}` = '{rec_id}';"
            )
        }

    # -----------------------------------------------------------------
    # 4. CROSS-DATABASE REFERENTIAL INTEGRITY VIOLATION
    # -----------------------------------------------------------------
    @classmethod
    def _explain_referential(cls, table: str, rec_id: str, details: Dict[str, Any], rule_code: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
        det = details.get("details") or details
        unmapped_id = (
            det.get("referenced_id") or
            det.get("referenced_customer_id") or
            det.get("referenced_product_id") or
            det.get("customer_id") or
            det.get("product_id") or
            "UNKNOWN"
        )
        target_entity = (
            "Customer Database (`ec_customers`)" if ("customer" in rule_code.lower() or "customer" in str(det).lower()) else
            "Product Catalog Database (`ec_products`)" if ("product" in rule_code.lower() or "product" in str(det).lower()) else
            (det.get("target_entity") or "parent database")
        )

        parent_table = "ec_customers" if "customer" in target_entity.lower() else "ec_products" if "product" in target_entity.lower() else "parent_table"
        parent_pk = "customer_id" if "customer" in target_entity.lower() else "product_id" if "product" in target_entity.lower() else "id"

        return {
            "anomaly_type": "REFERENTIAL_INTEGRITY_VIOLATION",
            "title": f"Broken Cross-DB Reference on {rec_id} → {unmapped_id}",
            "severity": "CRITICAL",
            "what_happened": (
                f"Entity '{rec_id}' in `{table}` references key '{unmapped_id}', "
                f"but this referenced key does not exist in the {target_entity}."
            ),
            "why_it_happened": (
                "In decoupled microservice architectures, physical foreign keys cannot span independent database instances. "
                "This violation happens when an asynchronous event bus (Kafka/RabbitMQ) drops a creation event, "
                "when a race condition executes child writes before parent creation, or when a parent was hard-deleted without cascade validation."
            ),
            "records_affected": f"Child record '{rec_id}' in `{table}` referencing nonexistent `{unmapped_id}`.",
            "possible_impact": (
                "System crashes during order fulfillment, customer lookup failure in administrative tools, "
                "and orphaned transaction records unable to be settled or audited."
            ),
            "investigation_steps": [
                f"Search the {target_entity} audit logs for account or entity creation requests for '{unmapped_id}'.",
                "Inspect message broker Dead-Letter Queues (DLQ) for failed synchronization events.",
                "Verify whether the referenced entity was soft-deleted or archived in historical tables."
            ],
            "suggested_sql": (
                f"-- 1. Inspect orphan child record\n"
                f"SELECT * FROM `{table}` WHERE rowid = 1 OR `order_id` = '{rec_id}';\n\n"
                f"-- 2. Confirm non-existence in target parent table\n"
                f"SELECT * FROM `{parent_table}` WHERE `{parent_pk}` = '{unmapped_id}';"
            )
        }

    # -----------------------------------------------------------------
    # 5. FINANCIAL AMOUNT MISMATCH
    # -----------------------------------------------------------------
    @classmethod
    def _explain_financial(cls, table: str, rec_id: str, details: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        det = details.get("details") or details
        exp = det.get("expected_order_amount", "N/A")
        actual = det.get("actual_paid_amount", "N/A")
        delta = det.get("delta", det.get("discrepancy", "N/A"))

        return {
            "anomaly_type": "FINANCIAL_AMOUNT_MISMATCH",
            "title": f"Payment Discrepancy on Order {rec_id} (Delta: ${delta})",
            "severity": "CRITICAL",
            "what_happened": (
                f"The order total amount (${exp}) does not equal the settled payment amount (${actual}) "
                f"recorded in the payments database. Unbalanced delta: ${delta}."
            ),
            "why_it_happened": (
                "Potential causes include partial gateway capture, post-order coupon or discount application "
                "that failed to synchronize with ledger, currency conversion differences, or multiple partial "
                "payment attempts where one transaction failed."
            ),
            "records_affected": f"Order `{rec_id}` and associated payments in `ec_payments`.",
            "possible_impact": (
                "Severe revenue leakage or over-collection, customer billing disputes, and accounting "
                "reconciliation failures during financial audit compliance."
            ),
            "investigation_steps": [
                f"Inspect payment gateway transaction receipt for order '{rec_id}'.",
                f"Verify whether multiple payments (e.g. gift card + credit card) were submitted for this order.",
                "Review discounts, taxes, or shipping surcharges applied after the initial authorization."
            ],
            "suggested_sql": (
                f"-- Compare order amount vs all recorded payments\n"
                f"SELECT o.order_id, o.total_amount, p.payment_id, p.payment_amount, p.payment_status, p.payment_method\n"
                f"FROM ec_orders o\n"
                f"LEFT JOIN ec_payments p ON o.order_id = p.order_id\n"
                f"WHERE o.order_id = '{rec_id}';"
            )
        }

    # -----------------------------------------------------------------
    # 6. WORKFLOW STATE INCONSISTENCY
    # -----------------------------------------------------------------
    @classmethod
    def _explain_workflow(cls, table: str, rec_id: str, details: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        det = details.get("details") or details
        status = det.get("order_status", "COMPLETED")

        return {
            "anomaly_type": "WORKFLOW_STATE_VIOLATION",
            "title": f"Order {rec_id} Marked {status} Without Settled Payment",
            "severity": "CRITICAL",
            "what_happened": (
                f"Order '{rec_id}' has advanced to workflow status '{status}', but its corresponding payment "
                "transaction has either FAILED or is absent from the payment ledger."
            ),
            "why_it_happened": (
                "The order management state machine advanced the order status prematurely without verifying "
                "webhook confirmation from the payment gateway, or a customer dispute / chargeback occurred "
                "after the order was marked complete."
            ),
            "records_affected": f"Order `{rec_id}` in `ec_orders`.",
            "possible_impact": (
                "Unauthorized fulfillment — merchandise or digital goods dispatched to customer without "
                "receipt of funds."
            ),
            "investigation_steps": [
                f"Check webhook delivery logs from the payment provider for order '{rec_id}'.",
                "Verify why fulfillment dispatch proceeded despite failed payment state.",
                "Hold any pending shipment dispatches associated with this order ID."
            ],
            "suggested_sql": (
                f"-- Verify order state and payment records\n"
                f"SELECT o.order_id, o.order_status, p.payment_id, p.payment_status, p.payment_amount\n"
                f"FROM ec_orders o\n"
                f"LEFT JOIN ec_payments p ON o.order_id = p.order_id\n"
                f"WHERE o.order_id = '{rec_id}';"
            )
        }

    # -----------------------------------------------------------------
    # 7. INVENTORY STOCK BALANCING
    # -----------------------------------------------------------------
    @classmethod
    def _explain_inventory(cls, table: str, rec_id: str, details: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        det = details.get("details") or details
        cat_stock = det.get("catalog_stock_quantity", "N/A")
        avail = det.get("inventory_available", "N/A")
        res = det.get("inventory_reserved", "N/A")
        deficit = det.get("deficit", det.get("discrepancy", "N/A"))

        return {
            "anomaly_type": "INVENTORY_LEDGER_DEFICIT",
            "title": f"Inventory Stock Mismatch for Product {rec_id}",
            "severity": "WARNING",
            "what_happened": (
                f"Catalog stock ({cat_stock}) does not balance with warehouse ledger "
                f"available ({avail}) + reserved ({res}). Discrepancy deficit: {deficit} unit(s)."
            ),
            "why_it_happened": (
                "Concurrent order checkouts reserving inventory without database row locking, "
                "manual stock adjustments during physical warehouse cycle counts that bypassed the inventory ledger, "
                "or canceled orders that failed to release their reserved stock."
            ),
            "records_affected": f"Product `{rec_id}` in `ec_products` and `ec_inventory`.",
            "possible_impact": (
                "Overselling (stockout during checkout), backorder delays, or inaccurate inventory valuation "
                "on company financial balance sheets."
            ),
            "investigation_steps": [
                f"Compute the sum of active unfulfilled line items for product '{rec_id}'.",
                f"Inspect manual stock adjustment logs for product '{rec_id}'.",
                "Trigger an automated inventory ledger re-balance reconciliation."
            ],
            "suggested_sql": (
                f"-- Reconcile catalog stock against warehouse ledger\n"
                f"SELECT p.product_id, p.name, p.stock_quantity AS catalog_stock,\n"
                f"       i.quantity_available, i.quantity_reserved,\n"
                f"       (p.stock_quantity - (i.quantity_available + i.quantity_reserved)) AS ledger_variance\n"
                f"FROM ec_products p\n"
                f"JOIN ec_inventory i ON p.product_id = i.product_id\n"
                f"WHERE p.product_id = '{rec_id}';"
            )
        }

    # -----------------------------------------------------------------
    # 8. DUPLICATE TRANSACTION OR TRACKING
    # -----------------------------------------------------------------
    @classmethod
    def _explain_duplicate(cls, table: str, rec_id: str, details: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        det = details.get("details") or details
        tracking = det.get("tracking_number") or rec_id

        return {
            "anomaly_type": "DUPLICATE_KEY_VIOLATION",
            "title": f"Duplicate Identifier Detected: '{tracking}' (`{table}`)",
            "severity": "WARNING",
            "what_happened": (
                f"Tracking number or transaction key '{tracking}' was assigned to multiple independent records "
                f"in table `{table}`."
            ),
            "why_it_happened": (
                "A shipping carrier API retry loop lacking idempotency keys, a duplicate webhook delivery, "
                "or manual copy-paste error during fulfillment batch processing."
            ),
            "records_affected": f"Multiple records in `{table}` sharing key '{tracking}'.",
            "possible_impact": (
                "Courier tracking notifications dispatched to wrong customer, package misdirection, "
                "and inability to legally prove delivery for disputes."
            ),
            "investigation_steps": [
                f"Identify all records in `{table}` containing key '{tracking}'.",
                "Contact logistics partner to determine which parcel the tracking number belongs to.",
                "Re-generate a unique shipment tracking number for the duplicate parcel."
            ],
            "suggested_sql": (
                f"-- Find all conflicting shipments sharing tracking number\n"
                f"SELECT * FROM `{table}` WHERE tracking_number = '{tracking}';"
            )
        }

    # -----------------------------------------------------------------
    # 9. SCHEMA DRIFT
    # -----------------------------------------------------------------
    @classmethod
    def _explain_schema(cls, table: str, rec_id: str, details: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "anomaly_type": "SCHEMA_DRIFT",
            "title": f"Schema Structure Inconsistency on `{table}`",
            "severity": "WARNING",
            "what_happened": f"Differences in columns, data types, or primary keys were detected between nodes for table `{table}`.",
            "why_it_happened": "A database migration (DDL) was applied to the primary instance but has not yet been rolled out to the replica.",
            "records_affected": f"Table schema structure `{table}`.",
            "possible_impact": "Replication failure (replication thread broken), failed downstream queries, or silent column truncation.",
            "investigation_steps": [
                f"Run schema inspection on both primary and replica for table `{table}`.",
                "Review pending Liquibase/Flyway/Alembic migration scripts."
            ],
            "suggested_sql": f"PRAGMA table_info(`{table}`); -- SQLite\n-- or DESCRIBE `{table}`; -- MySQL"
        }

    # -----------------------------------------------------------------
    # 10. GENERIC FALLBACK
    # -----------------------------------------------------------------
    @classmethod
    def _explain_generic(cls, disc_type: str, table: str, rec_id: str, details: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "anomaly_type": disc_type or "CONSISTENCY_DISCREPANCY",
            "title": f"Discrepancy on `{table}` (Record {rec_id})",
            "severity": "WARNING",
            "what_happened": f"A consistency violation of type '{disc_type}' was recorded on table `{table}` for key '{rec_id}'.",
            "why_it_happened": "Unsynchronized distributed database transactions or mismatched business validation rules.",
            "records_affected": f"Record '{rec_id}' in table `{table}`.",
            "possible_impact": "Inconsistent data states between services or audit report discrepancies.",
            "investigation_steps": [
                f"Inspect the record details in table `{table}`.",
                "Verify whether related microservices committed their transactions successfully."
            ],
            "suggested_sql": f"SELECT * FROM `{table}` WHERE rowid = 1 LIMIT 5;"
        }
