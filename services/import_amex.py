import pandas as pd
import hashlib
from db.database import get_connection


def generate_hash(row):
    fingerprint = (
        str(row["transaction_date"])
        + "_"
        + str(row["description"]).strip().lower()
        + "_"
        + str(row["amount"])
        + "_amex"
    )
    return hashlib.md5(fingerprint.encode()).hexdigest()


def clean_amount(value):
    value = str(value).replace("$", "").replace(",", "").strip()
    return float(value)


def import_amex_csv(uploaded_file):
    df = pd.read_csv(uploaded_file)

    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

    df = df.rename(columns={
        "date": "transaction_date",
        "description": "description",
        "amount": "amount"
    })

    df["amount"] = df["amount"].apply(clean_amount)

    df["transaction_date"] = pd.to_datetime(
        df["transaction_date"],
        errors="coerce"
    ).dt.date

    df = df.dropna(subset=["transaction_date", "description", "amount"])

    df["transaction_hash"] = df.apply(generate_hash, axis=1)

    df["account"] = "Amex"
    df["source"] = "amex"
    df["category"] = None
    df["transaction_type"] = None

    conn = get_connection()
    cur = conn.cursor()

    inserted = 0
    skipped = 0

    for _, row in df.iterrows():
        try:
            cur.execute("""
                INSERT OR IGNORE INTO card_transactions (
                    transaction_date,
                    description,
                    amount,
                    account,
                    category,
                    transaction_type,
                    source,
                    transaction_hash
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                str(row["transaction_date"]),
                row["description"],
                float(row["amount"]),
                row["account"],
                row["category"],
                row["transaction_type"],
                row["source"],
                row["transaction_hash"]
            ))

            if cur.rowcount == 1:
                inserted += 1
            else:
                skipped += 1

        except Exception:
            skipped += 1

    conn.commit()
    conn.close()

    return {
        "inserted": inserted,
        "skipped": skipped
    }