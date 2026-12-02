"""
Mode 2: Cross-Database Integrity Monitoring Engine
Validates referential integrity, financial consistency, state dependencies,
inventory ledger parity, and configurable business rules across interconnected databases.
"""

import time
from datetime import datetime
from typing import List, Dict, Any, Optional
from database import Database, ConnectionManager
from models import ValidationRuleModel, AuditModel, DiscrepancyModel, AlertModel
from reconciliation.base import normalize_value, values_are_equal


class CrossDatabaseEngine:
    """Enterprise Cross-Database Integrity & Business Rules Validator."""

    @classmethod
    def run_audit(
        cls,
        scope_tables: Optional[List[str]] = None,
        custom_rules: Optional[Dict[str, bool]] = None
    ) -> Dict[str, Any]:
        """
        Executes multi-database integrity validation across e-commerce entities:
        customers, products, orders, items, payments, inventory, and shipments.
        """
        start_time = time.perf_counter()
        timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Fetch active validation rules
        rules_db = ValidationRuleModel.list_all()
        active_rules = {}
        for r in rules_db:
            code = r["rule_code"]
            # Allow runtime override if specified
            if custom_rules and code in custom_rules:
                active_rules[code] = custom_rules[code]
            else:
                active_rules[code] = bool(r.get("is_enabled", 1))

        # Query all relevant entities from the active database
        conn_config = {"db_type": Database.get_active_engine()}

        customers = ConnectionManager.execute_query(conn_config, "SELECT * FROM ec_customers;")
        products = ConnectionManager.execute_query(conn_config, "SELECT * FROM ec_products;")
        orders = ConnectionManager.execute_query(conn_config, "SELECT * FROM ec_orders;")
        order_items = ConnectionManager.execute_query(conn_config, "SELECT * FROM ec_order_items;")
        payments = ConnectionManager.execute_query(conn_config, "SELECT * FROM ec_payments;")
        inventory = ConnectionManager.execute_query(conn_config, "SELECT * FROM ec_inventory;")
        shipments = ConnectionManager.execute_query(conn_config, "SELECT * FROM ec_shipments;")

        # Build index maps for fast cross-referencing
        customer_map = {c["customer_id"]: c for c in customers}
        product_map = {p["product_id"]: p for p in products}
        order_map = {o["order_id"]: o for o in orders}
        payments_by_order = {}
        for p in payments:
            oid = p["order_id"]
            if oid not in payments_by_order:
                payments_by_order[oid] = []
            payments_by_order[oid].append(p)

        inventory_by_product = {i["product_id"]: i for i in inventory}

        violations: List[Dict[str, Any]] = []
        rule_breakdowns = {
            "referential": [],
            "financial": [],
            "workflow": [],
            "inventory": [],
            "duplicates": []
        }

        # -------------------------------------------------------------
        # 1. Referential Integrity: Orders -> Customers
        # -------------------------------------------------------------
        if active_rules.get("RULE_FK_ORDERS_CUSTOMER", True):
            for o in orders:
                cid = o.get("customer_id")
                if cid not in customer_map:
                    v = {
                        "rule_code": "RULE_FK_ORDERS_CUSTOMER",
                        "category": "referential",
                        "severity": "CRITICAL",
                        "title": f"Orphan Order: Customer '{cid}' not found",
                        "table_name": "ec_orders",
                        "record_id": o.get("order_id"),
                        "details": {
                            "order_id": o.get("order_id"),
                            "referenced_customer_id": cid,
                            "order_date": o.get("order_date"),
                            "total_amount": o.get("total_amount"),
                            "error": f"Order references customer_id '{cid}' which does not exist in customer database."
                        }
                    }
                    violations.append(v)
                    rule_breakdowns["referential"].append(v)

        # -------------------------------------------------------------
        # 2. Referential Integrity: Order Items -> Products
        # -------------------------------------------------------------
        if active_rules.get("RULE_FK_ITEMS_PRODUCT", True):
            for item in order_items:
                pid = item.get("product_id")
                if pid not in product_map:
                    v = {
                        "rule_code": "RULE_FK_ITEMS_PRODUCT",
                        "category": "referential",
                        "severity": "CRITICAL",
                        "title": f"Unmapped Item: Product '{pid}' not found",
                        "table_name": "ec_order_items",
                        "record_id": item.get("item_id"),
                        "details": {
                            "item_id": item.get("item_id"),
                            "order_id": item.get("order_id"),
                            "referenced_product_id": pid,
                            "error": f"Order line item references product_id '{pid}' which is absent in catalog database."
                        }
                    }
                    violations.append(v)
                    rule_breakdowns["referential"].append(v)

        # -------------------------------------------------------------
        # 3. Financial Consistency: Order Total vs Payment Amount
        # -------------------------------------------------------------
        if active_rules.get("RULE_FIN_ORDER_PAYMENT_MATCH", True):
            for o in orders:
                oid = o.get("order_id")
                order_amt = float(o.get("total_amount") or 0.0)
                order_pmts = payments_by_order.get(oid, [])

                if order_pmts:
                    total_paid = sum(float(p.get("payment_amount") or 0.0) for p in order_pmts if p.get("payment_status") != "FAILED")
                    if abs(order_amt - total_paid) > 0.01:
                        v = {
                            "rule_code": "RULE_FIN_ORDER_PAYMENT_MATCH",
                            "category": "financial",
                            "severity": "CRITICAL",
                            "title": f"Payment Discrepancy on {oid}",
                            "table_name": "ec_payments",
                            "record_id": oid,
                            "details": {
                                "order_id": oid,
                                "expected_order_amount": round(order_amt, 2),
                                "actual_paid_amount": round(total_paid, 2),
                                "delta": round(order_amt - total_paid, 2),
                                "discrepancy": round(order_amt - total_paid, 2),
                                "error": f"Order total ${order_amt:.2f} differs from settled payments ${total_paid:.2f}."
                            }
                        }
                        violations.append(v)
                        rule_breakdowns["financial"].append(v)

        # -------------------------------------------------------------
        # 4. Workflow / State Consistency: Completed Orders without Settled Payment
        # -------------------------------------------------------------
        if active_rules.get("RULE_STATE_COMPLETED_PAID", True):
            for o in orders:
                oid = o.get("order_id")
                status = (o.get("order_status") or "").upper()

                # Business Rule: PENDING orders are legitimate, DO NOT flag!
                if status == "PENDING":
                    continue

                if status == "COMPLETED":
                    order_pmts = payments_by_order.get(oid, [])
                    settled_pmts = [p for p in order_pmts if p.get("payment_status") == "SETTLED"]
                    if not settled_pmts:
                        v = {
                            "rule_code": "RULE_STATE_COMPLETED_PAID",
                            "category": "workflow",
                            "severity": "CRITICAL",
                            "title": f"Completed Order {oid} has no settled payment",
                            "table_name": "ec_orders",
                            "record_id": oid,
                            "details": {
                                "order_id": oid,
                                "order_status": status,
                                "payment_records_found": len(order_pmts),
                                "payment_statuses": [p.get("payment_status") for p in order_pmts],
                                "error": f"Order marked as '{status}' but has no settled payment record in payments database."
                            }
                        }
                        violations.append(v)
                        rule_breakdowns["workflow"].append(v)

        # -------------------------------------------------------------
        # 5. Inventory Stock Balancing
        # -------------------------------------------------------------
        if active_rules.get("RULE_INV_STOCK_RESERVED", True):
            for p in products:
                pid = p.get("product_id")
                inv = inventory_by_product.get(pid)
                if inv:
                    stock_qty = int(p.get("stock_quantity") or 0)
                    avail = int(inv.get("quantity_available") or 0)
                    reserved = int(inv.get("quantity_reserved") or 0)
                    if stock_qty != (avail + reserved):
                        v = {
                            "rule_code": "RULE_INV_STOCK_RESERVED",
                            "category": "inventory",
                            "severity": "WARNING",
                            "title": f"Inventory Mismatch for {pid} ({p.get('name')})",
                            "table_name": "ec_inventory",
                            "record_id": pid,
                            "details": {
                                "product_id": pid,
                                "catalog_stock_quantity": stock_qty,
                                "inventory_available": avail,
                                "inventory_reserved": reserved,
                                "discrepancy": stock_qty - (avail + reserved),
                                "deficit": stock_qty - (avail + reserved),
                                "error": f"Product catalog quantity ({stock_qty}) != available ({avail}) + reserved ({reserved})."
                            }
                        }
                        violations.append(v)
                        rule_breakdowns["inventory"].append(v)

        # -------------------------------------------------------------
        # 6. Duplicate Transaction Detection
        # -------------------------------------------------------------
        if active_rules.get("RULE_DUP_TXN_DETECTION", True):
            seen_tracking = {}
            for s in shipments:
                t = s.get("tracking_number")
                if t:
                    if t in seen_tracking:
                        v = {
                            "rule_code": "RULE_DUP_TXN_DETECTION",
                            "category": "duplicates",
                            "severity": "WARNING",
                            "title": f"Duplicate Tracking Number '{t}'",
                            "table_name": "ec_shipments",
                            "record_id": s.get("shipment_id"),
                            "details": {
                                "tracking_number": t,
                                "conflicting_shipments": [seen_tracking[t], s.get("shipment_id")],
                                "error": f"Tracking number '{t}' assigned to multiple independent shipments."
                            }
                        }
                        violations.append(v)
                        rule_breakdowns["duplicates"].append(v)
                    else:
                        seen_tracking[t] = s.get("shipment_id")

        # -------------------------------------------------------------
        # Scoring & Summary
        # -------------------------------------------------------------
        total_checks = len(orders) + len(order_items) + len(payments) + len(products) + len(shipments)
        violation_count = len(violations)
        healthy_checks = max(total_checks - violation_count, 0)

        if total_checks > 0:
            consistency_score = round((healthy_checks / total_checks) * 100.0, 2)
        else:
            consistency_score = 100.0

        duration_ms = int((time.perf_counter() - start_time) * 1000)

        report = {
            "timestamp": timestamp_str,
            "engine": Database.get_active_engine(),
            "audit_type": "cross_database",
            "duration_ms": duration_ms,
            "summary": {
                "total_entities_checked": total_checks,
                "valid_records_count": healthy_checks,
                "integrity_violations_count": violation_count,
                "consistency_score": consistency_score,
                "categories": {
                    "referential_violations": len(rule_breakdowns["referential"]),
                    "financial_violations": len(rule_breakdowns["financial"]),
                    "workflow_violations": len(rule_breakdowns["workflow"]),
                    "inventory_violations": len(rule_breakdowns["inventory"]),
                    "duplicate_violations": len(rule_breakdowns["duplicates"])
                }
            },
            "violations": violations,
            "active_rules": active_rules
        }

        # Save to persistent audit tables
        try:
            audit_id = AuditModel.create({
                "audit_type": "cross_database",
                "name": "E-Commerce Cross-Database Integrity Scan",
                "status": "COMPLETED",
                "start_time": timestamp_str,
                "end_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "duration_ms": duration_ms,
                "source_info": {"entities": ["ec_orders", "ec_order_items", "ec_inventory"]},
                "target_info": {"entities": ["ec_customers", "ec_products", "ec_payments"]},
                "total_records": total_checks,
                "matching_count": healthy_checks,
                "missing_count": len(rule_breakdowns["referential"]),
                "extra_count": 0,
                "duplicate_count": len(rule_breakdowns["duplicates"]),
                "mismatch_count": len(rule_breakdowns["financial"]),
                "integrity_violation_count": violation_count,
                "consistency_score": consistency_score,
                "summary_json": report["summary"]
            })
            report["audit_id"] = audit_id

            # Save granular discrepancies
            disc_items = []
            for v in violations:
                disc_items.append({
                    "discrepancy_type": v.get("category", "INTEGRITY_VIOLATION").upper(),
                    "severity": v.get("severity", "CRITICAL"),
                    "table_name": v.get("table_name", "cross_db"),
                    "record_id": v.get("record_id", "N/A"),
                    "details": v
                })
            DiscrepancyModel.record_many(audit_id, disc_items)

            # Generate alerts for critical violations
            if violation_count > 0:
                AlertModel.create({
                    "audit_id": audit_id,
                    "alert_type": "CROSS_DATABASE_VIOLATION",
                    "severity": "CRITICAL" if len(rule_breakdowns["financial"]) + len(rule_breakdowns["referential"]) > 0 else "WARNING",
                    "title": f"Cross-Database Inconsistency Detected ({violation_count} issues)",
                    "message": f"Found {len(rule_breakdowns['referential'])} broken FK references and {len(rule_breakdowns['financial'])} financial discrepancies.",
                    "source_entity": "Cross-DB Hub"
                })
        except Exception as e:
            print(f"Warning: Cross-DB audit persistence note: {e}")

        return report
