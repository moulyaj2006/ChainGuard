"""
ChainGuard Live Drift Simulator (For Demonstrations & Viva)
Allows examiners or users to introduce real-time database drift into bank_primary.db
to observe immediate detection during a live consistency check.
"""

import os
import sys
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIMARY_DB_PATH = os.path.join(BASE_DIR, "bank_primary.db")


def simulate_primary_drift():
    """Modifies an account balance and inserts a new un-replicated transaction in bank_primary.db."""
    if not os.path.exists(PRIMARY_DB_PATH):
        print(f"Error: Primary database not found at {PRIMARY_DB_PATH}")
        return False, "Primary database not found"

    conn = sqlite3.connect(PRIMARY_DB_PATH)
    cur = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. Update account balance for ACC-2003
    cur.execute("SELECT balance FROM accounts WHERE account_id = 'ACC-2003'")
    row = cur.fetchone()
    old_balance = row[0] if row else 154000.00
    new_balance = round(old_balance + 25000.00, 2)

    cur.execute("UPDATE accounts SET balance = ?, updated_at = ? WHERE account_id = 'ACC-2003'", (new_balance, now_str))

    # 2. Insert new transaction TXN-LIVE-01
    live_txn_id = f"TXN-LIVE-{int(datetime.now().timestamp()) % 10000}"
    cur.execute("""
    INSERT INTO transactions (txn_id, account_id, amount, txn_type, status, timestamp)
    VALUES (?, 'ACC-2003', 25000.00, 'DEPOSIT', 'SETTLED', ?)
    """, (live_txn_id, now_str))

    conn.commit()
    conn.close()

    msg = f"Simulated drift applied: Account ACC-2003 balance updated from ${old_balance:,.2f} to ${new_balance:,.2f}; new un-replicated transaction '{live_txn_id}' inserted."
    print(msg)
    return True, msg


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--reset":
        from create_sample_databases import main as reset_main
        reset_main()
    else:
        simulate_primary_drift()
