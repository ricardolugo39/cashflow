import sqlite3
from pathlib import Path


DB_PATH = Path("data/cashflow.db")


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS bank_transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transaction_date TEXT NOT NULL,
        description TEXT NOT NULL,
        amount REAL NOT NULL,
        account TEXT NOT NULL DEFAULT 'Novo',
        category TEXT,
        transaction_type TEXT,
        source TEXT NOT NULL DEFAULT 'novo',
        transaction_hash TEXT UNIQUE NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS card_transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        transaction_date TEXT NOT NULL,
        description TEXT NOT NULL,
        amount REAL NOT NULL,
        account TEXT NOT NULL DEFAULT 'Amex',
        category TEXT,
        transaction_type TEXT,
        source TEXT NOT NULL DEFAULT 'amex',
        transaction_hash TEXT UNIQUE NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS amazon_payouts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        expected_date TEXT NOT NULL,
        amount REAL NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending',
        notes TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS loan_payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        payment_date TEXT NOT NULL,
        total_payment REAL NOT NULL,
        principal REAL NOT NULL,
        interest REAL NOT NULL,
        remaining_balance REAL,
        notes TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS balance_settings (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        current_novo_balance REAL NOT NULL,
        balance_date TEXT NOT NULL,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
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

    try:
        cur.execute("""
        ALTER TABLE card_transactions
        ADD COLUMN vendor_name TEXT
        """)
    except sqlite3.OperationalError:
        pass

    try:
        cur.execute("""
        ALTER TABLE card_transactions
        ADD COLUMN is_recurring TEXT DEFAULT 'No'
        """)
    except sqlite3.OperationalError:
        pass

    cur.execute("""
    CREATE TABLE IF NOT EXISTS upcoming_obligations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        due_date TEXT NOT NULL,
        description TEXT NOT NULL,
        amount REAL NOT NULL,
        category TEXT NOT NULL,
        obligation_type TEXT NOT NULL DEFAULT 'dynamic',
        status TEXT NOT NULL DEFAULT 'Pending',
        recurring TEXT NOT NULL DEFAULT 'No',
        notes TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    try:
        cur.execute("""
        ALTER TABLE upcoming_obligations
        ADD COLUMN payment_account TEXT DEFAULT 'Novo'
        """)
    except sqlite3.OperationalError:
        pass

    conn.commit()
    conn.close()