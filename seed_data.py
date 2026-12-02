"""
Seed Data Generator for ChainGuard
Populates:
1. Mode 1: Primary Ledger and Replica Ledger with deliberate anomalies.
2. Mode 2: Cross-Database E-Commerce Scenario with referential, financial,
   state workflow, inventory, and duplicate transaction anomalies.
"""

from typing import List, Dict, Any
from database import Database


# ===================================================================
# MODE 1: PRIMARY & REPLICA LEDGER DATA
# ===================================================================

PRIMARY_DATA: List[Dict[str, Any]] = [
    # 1-6: Exact Consistent Matches
    {
        "txn_id": "TXN-1001",
        "account_id": "ACC-9011",
        "customer_name": "Alice Johnson",
        "amount": 1500.00,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 09:15:00"
    },
    {
        "txn_id": "TXN-1002",
        "account_id": "ACC-8422",
        "customer_name": "Robert Smith",
        "amount": 240.50,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 09:30:12"
    },
    {
        "txn_id": "TXN-1003",
        "account_id": "ACC-7153",
        "customer_name": "Priya Sharma",
        "amount": 8900.00,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 10:02:44"
    },
    {
        "txn_id": "TXN-1004",
        "account_id": "ACC-6604",
        "customer_name": "David Miller",
        "amount": 75.25,
        "currency": "USD",
        "status": "PENDING",
        "created_at": "2026-11-20 10:14:18"
    },
    {
        "txn_id": "TXN-1005",
        "account_id": "ACC-5515",
        "customer_name": "Sophia Zhang",
        "amount": 3200.00,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 11:05:01"
    },
    {
        "txn_id": "TXN-1006",
        "account_id": "ACC-4416",
        "customer_name": "Marcus Vance",
        "amount": 610.75,
        "currency": "USD",
        "status": "FAILED",
        "created_at": "2026-11-20 11:22:30"
    },
    # 7-10: Value Mismatches between Primary and Replica
    {
        "txn_id": "TXN-1007",
        "account_id": "ACC-3317",
        "customer_name": "Lucas Moreau",
        "amount": 1250.00,     # Replica has 950.00
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 12:10:00"
    },
    {
        "txn_id": "TXN-1008",
        "account_id": "ACC-2218",
        "customer_name": "Amara Diallo",
        "amount": 430.00,
        "currency": "USD",
        "status": "COMPLETED",  # Replica has PENDING
        "created_at": "2026-11-20 13:00:15"
    },
    {
        "txn_id": "TXN-1009",
        "account_id": "ACC-1119",
        "customer_name": "Carlos Gomez",
        "amount": 4300.50,
        "currency": "USD",
        "status": "REFUNDED",   # Replica has FAILED
        "created_at": "2026-11-20 13:45:20"
    },
    {
        "txn_id": "TXN-1010",
        "account_id": "ACC-9920",
        "customer_name": "Elena Rostova", # Replica has typo 'Elena Rostov'
        "amount": 810.00,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 14:15:40"
    },
    # 11-12: Missing in Replica
    {
        "txn_id": "TXN-1011",
        "account_id": "ACC-8821",
        "customer_name": "Liam O'Connor",
        "amount": 550.00,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 14:50:11"
    },
    {
        "txn_id": "TXN-1012",
        "account_id": "ACC-7722",
        "customer_name": "Chloe Dubois",
        "amount": 1820.00,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 15:10:00"
    }
]

REPLICA_DATA: List[Dict[str, Any]] = [
    # 1-6: Exact Matches
    PRIMARY_DATA[0],
    PRIMARY_DATA[1],
    PRIMARY_DATA[2],
    PRIMARY_DATA[3],
    PRIMARY_DATA[4],
    PRIMARY_DATA[5],
    # 7: Amount Mismatch (950.00 vs 1250.00)
    {
        "txn_id": "TXN-1007",
        "account_id": "ACC-3317",
        "customer_name": "Lucas Moreau",
        "amount": 950.00,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 12:10:00"
    },
    # 8: Status Mismatch (PENDING vs COMPLETED)
    {
        "txn_id": "TXN-1008",
        "account_id": "ACC-2218",
        "customer_name": "Amara Diallo",
        "amount": 430.00,
        "currency": "USD",
        "status": "PENDING",
        "created_at": "2026-11-20 13:00:15"
    },
    # 9: Status Mismatch (FAILED vs REFUNDED)
    {
        "txn_id": "TXN-1009",
        "account_id": "ACC-1119",
        "customer_name": "Carlos Gomez",
        "amount": 4300.50,
        "currency": "USD",
        "status": "FAILED",
        "created_at": "2026-11-20 13:45:20"
    },
    # 10: Name Mismatch ('Elena Rostov' vs 'Elena Rostova')
    {
        "txn_id": "TXN-1010",
        "account_id": "ACC-9920",
        "customer_name": "Elena Rostov",
        "amount": 810.00,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 14:15:40"
    },
    # 11 & 12 are missing in replica
    # 13 & 14: Extra records in Replica
    {
        "txn_id": "TXN-1013",
        "account_id": "ACC-6623",
        "customer_name": "Phantom User X",
        "amount": 9999.00,
        "currency": "USD",
        "status": "SETTLED",
        "created_at": "2026-11-20 16:00:00"
    },
    {
        "txn_id": "TXN-1014",
        "account_id": "ACC-5524",
        "customer_name": "Unverified Ghost",
        "amount": 12.00,
        "currency": "USD",
        "status": "COMPLETED",
        "created_at": "2026-11-20 16:30:00"
    }
]


# ===================================================================
# MODE 2: E-COMMERCE CROSS-DATABASE SCENARIO DATA
# ===================================================================

CUSTOMERS_DATA = [
    {"customer_id": "CUST-101", "name": "Alice Johnson", "email": "alice@example.com", "tier": "GOLD", "status": "ACTIVE", "created_at": "2026-11-01 10:00:00"},
    {"customer_id": "CUST-102", "name": "Bob Miller", "email": "bob@example.com", "tier": "SILVER", "status": "ACTIVE", "created_at": "2026-11-02 11:30:00"},
    {"customer_id": "CUST-103", "name": "Charlie Davis", "email": "charlie@example.com", "tier": "PLATINUM", "status": "ACTIVE", "created_at": "2026-11-03 14:15:00"},
    {"customer_id": "CUST-104", "name": "Diana Prince", "email": "diana@example.com", "tier": "GOLD", "status": "ACTIVE", "created_at": "2026-11-04 09:20:00"}
]

PRODUCTS_DATA = [
    {"product_id": "PROD-01", "sku": "SKU-LAPTOP-X1", "name": "ThinkPro Laptop 16-inch", "unit_price": 1200.00, "stock_quantity": 20, "status": "AVAILABLE", "created_at": "2026-10-01 08:00:00"},
    {"product_id": "PROD-02", "sku": "SKU-KEYBOARD-M1", "name": "Mechanical Keyboard RGB", "unit_price": 75.00, "stock_quantity": 50, "status": "AVAILABLE", "created_at": "2026-10-05 08:00:00"},
    {"product_id": "PROD-03", "sku": "SKU-MOUSE-G1", "name": "Ergonomic Wireless Mouse", "unit_price": 35.00, "stock_quantity": 80, "status": "AVAILABLE", "created_at": "2026-10-10 08:00:00"},
    {"product_id": "PROD-04", "sku": "SKU-MONITOR-4K", "name": "UltraSharp 4K Monitor 27-inch", "unit_price": 300.00, "stock_quantity": 15, "status": "AVAILABLE", "created_at": "2026-10-15 08:00:00"}
]

ORDERS_DATA = [
    # ORD-201: Consistent across all databases
    {"order_id": "ORD-201", "customer_id": "CUST-101", "order_date": "2026-11-20 09:00:00", "total_amount": 1275.00, "order_status": "COMPLETED", "created_at": "2026-11-20 09:00:00"},
    # ORD-202: Legitimate PENDING order with PENDING payment (Allowed by Business Rule!)
    {"order_id": "ORD-202", "customer_id": "CUST-102", "order_date": "2026-11-20 10:15:00", "total_amount": 75.00, "order_status": "PENDING", "created_at": "2026-11-20 10:15:00"},
    # ORD-203: Broken Foreign Key! References NONEXISTENT customer CUST-999
    {"order_id": "ORD-203", "customer_id": "CUST-999", "order_date": "2026-11-20 11:30:00", "total_amount": 300.00, "order_status": "COMPLETED", "created_at": "2026-11-20 11:30:00"},
    # ORD-204: Amount Mismatch! Total is $350.00, but payment recorded is $300.00
    {"order_id": "ORD-204", "customer_id": "CUST-103", "order_date": "2026-11-20 12:45:00", "total_amount": 350.00, "order_status": "COMPLETED", "created_at": "2026-11-20 12:45:00"},
    # ORD-205: State Violation! Order marked COMPLETED, but payment failed
    {"order_id": "ORD-205", "customer_id": "CUST-104", "order_date": "2026-11-20 14:00:00", "total_amount": 1200.00, "order_status": "COMPLETED", "created_at": "2026-11-20 14:00:00"},
    # ORD-206: Unmapped line item referencing nonexistent product PROD-999
    {"order_id": "ORD-206", "customer_id": "CUST-101", "order_date": "2026-11-20 15:20:00", "total_amount": 500.00, "order_status": "PROCESSING", "created_at": "2026-11-20 15:20:00"}
]

ORDER_ITEMS_DATA = [
    {"item_id": "ITM-301", "order_id": "ORD-201", "product_id": "PROD-01", "quantity": 1, "unit_price": 1200.00, "item_total": 1200.00},
    {"item_id": "ITM-302", "order_id": "ORD-201", "product_id": "PROD-02", "quantity": 1, "unit_price": 75.00, "item_total": 75.00},
    {"item_id": "ITM-303", "order_id": "ORD-202", "product_id": "PROD-02", "quantity": 1, "unit_price": 75.00, "item_total": 75.00},
    {"item_id": "ITM-304", "order_id": "ORD-203", "product_id": "PROD-04", "quantity": 1, "unit_price": 300.00, "item_total": 300.00},
    {"item_id": "ITM-305", "order_id": "ORD-204", "product_id": "PROD-04", "quantity": 1, "unit_price": 300.00, "item_total": 300.00},
    {"item_id": "ITM-306", "order_id": "ORD-204", "product_id": "PROD-03", "quantity": 1, "unit_price": 35.00, "item_total": 35.00},
    # ITM-307: Broken Product Foreign Key! References PROD-999
    {"item_id": "ITM-307", "order_id": "ORD-206", "product_id": "PROD-999", "quantity": 2, "unit_price": 250.00, "item_total": 500.00}
]

PAYMENTS_DATA = [
    # ORD-201 Payment (Settled, exact match)
    {"payment_id": "PAY-501", "order_id": "ORD-201", "payment_amount": 1275.00, "payment_status": "SETTLED", "payment_method": "CREDIT_CARD", "payment_date": "2026-11-20 09:05:00"},
    # ORD-202 Payment (Pending, legitimate match)
    {"payment_id": "PAY-502", "order_id": "ORD-202", "payment_amount": 75.00, "payment_status": "PENDING", "payment_method": "BANK_TRANSFER", "payment_date": "2026-11-20 10:20:00"},
    # ORD-203 Payment (Settled)
    {"payment_id": "PAY-503", "order_id": "ORD-203", "payment_amount": 300.00, "payment_status": "SETTLED", "payment_method": "CREDIT_CARD", "payment_date": "2026-11-20 11:35:00"},
    # ORD-204 Payment (Amount Mismatch! Only $300 recorded vs $350 order total)
    {"payment_id": "PAY-504", "order_id": "ORD-204", "payment_amount": 300.00, "payment_status": "SETTLED", "payment_method": "CREDIT_CARD", "payment_date": "2026-11-20 12:50:00"},
    # ORD-205 Payment (Payment FAILED for a COMPLETED order!)
    {"payment_id": "PAY-505", "order_id": "ORD-205", "payment_amount": 1200.00, "payment_status": "FAILED", "payment_method": "CREDIT_CARD", "payment_date": "2026-11-20 14:05:00"}
]

INVENTORY_DATA = [
    # PROD-01: Balanced (15 avail + 5 reserved = 20 total)
    {"inventory_id": "INV-701", "product_id": "PROD-01", "quantity_available": 15, "quantity_reserved": 5, "last_updated": "2026-11-20 10:00:00"},
    # PROD-02: Discrepancy! Catalog stock = 50, but avail (30) + reserved (10) = 40 (Deficit of 10)
    {"inventory_id": "INV-702", "product_id": "PROD-02", "quantity_available": 30, "quantity_reserved": 10, "last_updated": "2026-11-20 10:00:00"},
    # PROD-03: Balanced (70 avail + 10 reserved = 80 total)
    {"inventory_id": "INV-703", "product_id": "PROD-03", "quantity_available": 70, "quantity_reserved": 10, "last_updated": "2026-11-20 10:00:00"},
    # PROD-04: Balanced (12 avail + 3 reserved = 15 total)
    {"inventory_id": "INV-704", "product_id": "PROD-04", "quantity_available": 12, "quantity_reserved": 3, "last_updated": "2026-11-20 10:00:00"}
]

SHIPMENTS_DATA = [
    {"shipment_id": "SHP-801", "order_id": "ORD-201", "tracking_number": "TRK-998811", "shipment_status": "DELIVERED", "shipped_date": "2026-11-20 10:00:00"},
    # SHP-802: Duplicate Tracking Number! Uses TRK-998811 as well
    {"shipment_id": "SHP-802", "order_id": "ORD-204", "tracking_number": "TRK-998811", "shipment_status": "DISPATCHED", "shipped_date": "2026-11-20 14:30:00"}
]


def seed_database() -> Dict[str, Any]:
    """
    Initializes tables and populates both Mode 1 (Ledger) and Mode 2 (E-Commerce) test datasets.
    """
    Database.init_schema()

    # Clear existing tables
    for tbl in [
        "primary_ledger", "replica_ledger",
        "ec_customers", "ec_products", "ec_orders",
        "ec_order_items", "ec_payments", "ec_inventory", "ec_shipments"
    ]:
        Database.execute_non_query(f"DELETE FROM {tbl};")

    # 1. Seed Mode 1: Primary Ledger
    for row in PRIMARY_DATA:
        q = """
            INSERT INTO primary_ledger (txn_id, account_id, customer_name, amount, currency, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """ if Database.get_active_engine() == "sqlite" else """
            INSERT INTO primary_ledger (txn_id, account_id, customer_name, amount, currency, status, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s);
        """
        Database.execute_non_query(q, (row["txn_id"], row["account_id"], row["customer_name"], row["amount"], row["currency"], row["status"], row["created_at"]))

    # 2. Seed Mode 1: Replica Ledger
    for row in REPLICA_DATA:
        q = """
            INSERT INTO replica_ledger (txn_id, account_id, customer_name, amount, currency, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?);
        """ if Database.get_active_engine() == "sqlite" else """
            INSERT INTO replica_ledger (txn_id, account_id, customer_name, amount, currency, status, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s);
        """
        Database.execute_non_query(q, (row["txn_id"], row["account_id"], row["customer_name"], row["amount"], row["currency"], row["status"], row["created_at"]))

    # 3. Seed Mode 2: Customers
    for c in CUSTOMERS_DATA:
        q = "INSERT INTO ec_customers (customer_id, name, email, tier, status, created_at) VALUES (?, ?, ?, ?, ?, ?);" if Database.get_active_engine() == "sqlite" else "INSERT INTO ec_customers (customer_id, name, email, tier, status, created_at) VALUES (%s, %s, %s, %s, %s, %s);"
        Database.execute_non_query(q, (c["customer_id"], c["name"], c["email"], c["tier"], c["status"], c["created_at"]))

    # 4. Seed Mode 2: Products
    for p in PRODUCTS_DATA:
        q = "INSERT INTO ec_products (product_id, sku, name, unit_price, stock_quantity, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?);" if Database.get_active_engine() == "sqlite" else "INSERT INTO ec_products (product_id, sku, name, unit_price, stock_quantity, status, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s);"
        Database.execute_non_query(q, (p["product_id"], p["sku"], p["name"], p["unit_price"], p["stock_quantity"], p["status"], p["created_at"]))

    # 5. Seed Mode 2: Orders
    for o in ORDERS_DATA:
        q = "INSERT INTO ec_orders (order_id, customer_id, order_date, total_amount, order_status, created_at) VALUES (?, ?, ?, ?, ?, ?);" if Database.get_active_engine() == "sqlite" else "INSERT INTO ec_orders (order_id, customer_id, order_date, total_amount, order_status, created_at) VALUES (%s, %s, %s, %s, %s, %s);"
        Database.execute_non_query(q, (o["order_id"], o["customer_id"], o["order_date"], o["total_amount"], o["order_status"], o["created_at"]))

    # 6. Seed Mode 2: Order Items
    for itm in ORDER_ITEMS_DATA:
        q = "INSERT INTO ec_order_items (item_id, order_id, product_id, quantity, unit_price, item_total) VALUES (?, ?, ?, ?, ?, ?);" if Database.get_active_engine() == "sqlite" else "INSERT INTO ec_order_items (item_id, order_id, product_id, quantity, unit_price, item_total) VALUES (%s, %s, %s, %s, %s, %s);"
        Database.execute_non_query(q, (itm["item_id"], itm["order_id"], itm["product_id"], itm["quantity"], itm["unit_price"], itm["item_total"]))

    # 7. Seed Mode 2: Payments
    for pmt in PAYMENTS_DATA:
        q = "INSERT INTO ec_payments (payment_id, order_id, payment_amount, payment_status, payment_method, payment_date) VALUES (?, ?, ?, ?, ?, ?);" if Database.get_active_engine() == "sqlite" else "INSERT INTO ec_payments (payment_id, order_id, payment_amount, payment_status, payment_method, payment_date) VALUES (%s, %s, %s, %s, %s, %s);"
        Database.execute_non_query(q, (pmt["payment_id"], pmt["order_id"], pmt["payment_amount"], pmt["payment_status"], pmt["payment_method"], pmt["payment_date"]))

    # 8. Seed Mode 2: Inventory
    for inv in INVENTORY_DATA:
        q = "INSERT INTO ec_inventory (inventory_id, product_id, quantity_available, quantity_reserved, last_updated) VALUES (?, ?, ?, ?, ?);" if Database.get_active_engine() == "sqlite" else "INSERT INTO ec_inventory (inventory_id, product_id, quantity_available, quantity_reserved, last_updated) VALUES (%s, %s, %s, %s, %s);"
        Database.execute_non_query(q, (inv["inventory_id"], inv["product_id"], inv["quantity_available"], inv["quantity_reserved"], inv["last_updated"]))

    # 9. Seed Mode 2: Shipments
    for shp in SHIPMENTS_DATA:
        q = "INSERT INTO ec_shipments (shipment_id, order_id, tracking_number, shipment_status, shipped_date) VALUES (?, ?, ?, ?, ?);" if Database.get_active_engine() == "sqlite" else "INSERT INTO ec_shipments (shipment_id, order_id, tracking_number, shipment_status, shipped_date) VALUES (%s, %s, %s, %s, %s);"
        Database.execute_non_query(q, (shp["shipment_id"], shp["order_id"], shp["tracking_number"], shp["shipment_status"], shp["shipped_date"]))

    return {
        "status": "success",
        "engine": Database.get_active_engine(),
        "primary_records_seeded": len(PRIMARY_DATA),
        "replica_records_seeded": len(REPLICA_DATA),
        "ecommerce_entities_seeded": {
            "customers": len(CUSTOMERS_DATA),
            "products": len(PRODUCTS_DATA),
            "orders": len(ORDERS_DATA),
            "order_items": len(ORDER_ITEMS_DATA),
            "payments": len(PAYMENTS_DATA),
            "inventory": len(INVENTORY_DATA),
            "shipments": len(SHIPMENTS_DATA)
        },
        "mode_1_anomalies": {
            "exact_matches": 6,
            "missing_in_replica": 2,
            "extra_in_replica": 2,
            "value_mismatches": 4
        },
        "mode_2_anomalies": {
            "broken_customer_foreign_key": 1,
            "broken_product_foreign_key": 1,
            "order_payment_amount_mismatch": 1,
            "completed_order_unpaid": 1,
            "inventory_stock_discrepancy": 1,
            "duplicate_tracking_number": 1
        }
    }


if __name__ == "__main__":
    res = seed_database()
    print("Seed complete:", res)
