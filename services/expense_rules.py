import pandas as pd
from db.database import get_connection


DEFAULT_RULES = [
    ("HELIUM10", "Helium10", "Marketing Software", "Yes"),
    ("GENIUSLINK", "Geniuslink", "Marketing", "Yes"),
    ("QUICKBOOKS", "QuickBooks", "Accounting", "Yes"),
    ("SHOPIFY", "Shopify", "Ecommerce Platform", "Yes"),
    ("MICROSOFT", "Microsoft", "Cloud Storage", "Yes"),
    ("VEEQO", "Veeqo", "Shipping Software", "Yes"),
    ("USPS", "USPS", "Shipping", "No"),
    ("META", "Meta Ads", "Advertising", "No"),
]


def ensure_expense_rules_schema():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS expense_rules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        keyword TEXT NOT NULL,
        vendor_name TEXT NOT NULL,
        category TEXT NOT NULL,
        is_recurring TEXT NOT NULL DEFAULT 'No',
        active TEXT NOT NULL DEFAULT 'Yes',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()


def seed_default_rules():
    ensure_expense_rules_schema()

    conn = get_connection()
    cur = conn.cursor()

    for keyword, vendor_name, category, is_recurring in DEFAULT_RULES:
        cur.execute("""
            INSERT INTO expense_rules (
                keyword,
                vendor_name,
                category,
                is_recurring
            )
            SELECT ?, ?, ?, ?
            WHERE NOT EXISTS (
                SELECT 1 FROM expense_rules WHERE keyword = ?
            )
        """, (
            keyword,
            vendor_name,
            category,
            is_recurring,
            keyword
        ))

    conn.commit()
    conn.close()


def apply_expense_rules():
    conn = get_connection()

    rules = pd.read_sql("""
        SELECT *
        FROM expense_rules
        WHERE active = 'Yes'
        ORDER BY id ASC
    """, conn)

    transactions = pd.read_sql("""
        SELECT id, description
        FROM card_transactions
    """, conn)

    cur = conn.cursor()

    updated = 0

    for _, tx in transactions.iterrows():
        description = str(tx["description"]).upper()

        for _, rule in rules.iterrows():
            keyword = str(rule["keyword"]).upper()

            if keyword in description:
                cur.execute("""
                    UPDATE card_transactions
                    SET vendor_name = ?,
                        category = ?,
                        is_recurring = ?
                    WHERE id = ?
                """, (
                    rule["vendor_name"],
                    rule["category"],
                    rule["is_recurring"],
                    int(tx["id"])
                ))

                updated += 1
                break

    conn.commit()
    conn.close()

    return updated