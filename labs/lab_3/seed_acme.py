"""
seed_acme.py — creates acme.db, the Acme Customer Care sample database used by every lab.
Run:  python seed_acme.py            (safe to re-run: it only seeds an empty database)
      python seed_acme.py --reset    (delete and re-create)

The labs treat this SQLite file as a stand-in for Acme's order-management system on Oracle Database.
"Today" in the scenario is 2026-12-14 (see TODAY in acme_tools.py), so dates and windows are repeatable.
"""
import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).resolve().parent / "acme.db"
if "--reset" in sys.argv and DB.exists():
    DB.unlink()

CUSTOMERS = [  # id, name, email, tier, country, joined
    ("CUS-1001", "Priya Sharma",   "priya.sharma@example.com",   "gold",     "IN", "2021-03-14"),
    ("CUS-1002", "Daniel Okafor",  "daniel.okafor@example.com",  "standard", "GB", "2023-07-02"),
    ("CUS-1003", "Mei Chen",       "mei.chen@example.com",       "standard", "SG", "2024-01-20"),
    ("CUS-1004", "Lucas Martin",   "lucas.martin@example.com",   "platinum", "FR", "2019-11-05"),
    ("CUS-1005", "Aisha Rahman",   "aisha.rahman@example.com",   "standard", "AE", "2025-05-30"),
    ("CUS-1006", "Tom Becker",     "tom.becker@example.com",     "gold",     "DE", "2022-09-12"),
]
PRODUCTS = [  # sku, name, category, price
    ("SKU-HP200", "Aurora ANC Headphones",        "electronics", 249.00),
    ("SKU-LT900", "Nimbus 14 Laptop",             "electronics", 1499.00),
    ("SKU-CM150", "Barista One Coffee Machine",   "kitchen",     189.00),
    ("SKU-DK300", "Lift Pro Standing Desk",       "furniture",   639.00),
    ("SKU-KB050", "Clicky Mechanical Keyboard",   "electronics",  89.00),
    ("SKU-BT020", "Trail Water Bottle",           "outdoor",      24.00),
    ("SKU-CH400", "Ergo Mesh Office Chair",       "furniture",   329.00),
    ("SKU-WT120", "Pulse Smartwatch",             "electronics", 279.00),
]
ORDERS = [  # order_id, customer_id, status, ordered_on, promised_date, delivered_on, total, tracking_number, ship_address
    ("AC-1040", "CUS-1001", "delivered",  "2026-10-02", "2026-10-09", "2026-10-08", 89.00,   "SW100200301", "Bengaluru, IN"),
    ("AC-1041", "CUS-1004", "delivered",  "2026-11-20", "2026-11-27", "2026-11-26", 968.00,  "SW100200302", "Lyon, FR"),
    ("AC-1042", "CUS-1001", "shipped",    "2026-11-28", "2026-12-05", None,         249.00,  "SW100200303", "Bengaluru, IN"),
    ("AC-1043", "CUS-1002", "delivered",  "2026-11-25", "2026-12-02", "2026-12-01", 1499.00, "SW100200304", "Leeds, GB"),
    ("AC-1044", "CUS-1003", "delivered",  "2026-12-01", "2026-12-08", "2026-12-07", 189.00,  "SW100200305", "Singapore, SG"),
    ("AC-1045", "CUS-1005", "processing", "2026-12-12", "2026-12-19", None,         279.00,  None,          "Dubai, AE"),
    ("AC-1046", "CUS-1006", "delivered",  "2026-09-18", "2026-09-25", "2026-09-24", 639.00,  "SW100200306", "Munich, DE"),
    ("AC-1047", "CUS-1006", "shipped",    "2026-11-20", "2026-11-27", None,         329.00,  "SW100200307", "Munich, DE"),
    ("AC-1048", "CUS-1003", "cancelled",  "2026-11-10", "2026-11-17", None,         24.00,   None,          "Singapore, SG"),
    ("AC-1049", "CUS-1002", "shipped",    "2026-12-09", "2026-12-16", None,         89.00,   "SW100200308", "Leeds, GB"),
]
ORDER_ITEMS = [  # order_id, sku, qty, unit_price
    ("AC-1040", "SKU-KB050", 1, 89.00), ("AC-1041", "SKU-CH400", 1, 329.00), ("AC-1041", "SKU-DK300", 1, 639.00),
    ("AC-1042", "SKU-HP200", 1, 249.00), ("AC-1043", "SKU-LT900", 1, 1499.00), ("AC-1044", "SKU-CM150", 1, 189.00),
    ("AC-1045", "SKU-WT120", 1, 279.00), ("AC-1046", "SKU-DK300", 1, 639.00), ("AC-1047", "SKU-CH400", 1, 329.00),
    ("AC-1048", "SKU-BT020", 1, 24.00), ("AC-1049", "SKU-KB050", 1, 89.00),
]
REFUNDS = [  # refund_id, order_id, amount, reason, status, approved_by, idempotency_key, created_at
    ("RF-5001", "AC-1040", 15.00, "Goodwill: late delivery credit", "issued", "agent", "seed-1", "2026-10-12T10:00:00"),
]
TICKETS = [  # ticket_id, customer_id, order_id, category, priority, status, subject, created_at
    ("TK-7001", "CUS-1006", "AC-1046", "warranty", "normal", "open", "Desk motor makes a grinding noise", "2026-12-10T09:30:00"),
    ("TK-7002", "CUS-1001", "AC-1042", "delivery", "high", "open", "Headphones not arrived yet", "2026-12-11T18:05:00"),
]


def _seed():
    con = sqlite3.connect(DB)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS customers (customer_id TEXT PRIMARY KEY, name TEXT, email TEXT UNIQUE, tier TEXT,
        country TEXT, joined_on TEXT);
    CREATE TABLE IF NOT EXISTS products (sku TEXT PRIMARY KEY, name TEXT, category TEXT, price REAL);
    CREATE TABLE IF NOT EXISTS orders (order_id TEXT PRIMARY KEY, customer_id TEXT, status TEXT, ordered_on TEXT,
        promised_date TEXT, delivered_on TEXT, total REAL, tracking_number TEXT, ship_address TEXT);
    CREATE TABLE IF NOT EXISTS order_items (order_id TEXT, sku TEXT, qty INTEGER, unit_price REAL);
    CREATE TABLE IF NOT EXISTS refunds (refund_id TEXT PRIMARY KEY, order_id TEXT, amount REAL, reason TEXT,
        status TEXT, approved_by TEXT, idempotency_key TEXT UNIQUE, created_at TEXT);
    CREATE TABLE IF NOT EXISTS tickets (ticket_id TEXT PRIMARY KEY, customer_id TEXT, order_id TEXT, category TEXT,
        priority TEXT, status TEXT, subject TEXT, created_at TEXT);
    """)
    if con.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
        con.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?)", CUSTOMERS)
        con.executemany("INSERT INTO products VALUES (?,?,?,?)", PRODUCTS)
        con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?)", ORDERS)
        con.executemany("INSERT INTO order_items VALUES (?,?,?,?)", ORDER_ITEMS)
        con.executemany("INSERT INTO refunds VALUES (?,?,?,?,?,?,?,?)", REFUNDS)
        con.executemany("INSERT INTO tickets VALUES (?,?,?,?,?,?,?,?)", TICKETS)
    con.commit()
    con.close()


_seed()
if __name__ == "__main__":
    con = sqlite3.connect(DB)
    counts = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("customers", "products", "orders", "order_items", "refunds", "tickets")}
    print(f"acme.db ready: {counts}")
