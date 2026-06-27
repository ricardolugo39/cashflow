import pandas as pd
import hashlib
from db.database import get_connection


def generate_hash(row):
    fingerprint = (
        str(row["transaction_date"])
        + str(row["description"])
        + str(row["amount"])
    )

    return hashlib.md5(fingerprint.encode()).hexdigest()


def clean_amount(value):
    value = str(value)

    value = value.replace("$", "")
    value = value.replace(",", "")

    return float(value)


def import_novo_csv(uploaded_file):

    df = pd.read_csv(uploaded_file)

    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

    df = df.rename(columns={
        "date": "transaction_date",
        "description": "description",
        "amount": "amount",
        "category": "category"
    })

    df["amount"] = df["amount"].apply(clean_amount)

    df["transaction_date"] = pd.to_datetime(
        df["transaction_date"],
        format="%m-%d-%Y"
    ).dt.date

    df["transaction_hash"] = df.apply(generate_hash, axis=1)

    df["account"] = "Novo"
    df["source"] = "novo"

    conn = get_connection()

    existing = pd.read_sql(
        "SELECT transaction_hash FROM bank_transactions",
        conn
    )

    existing_hashes = set(existing["transaction_hash"])

    new_df = df[
        ~df["transaction_hash"].isin(existing_hashes)
    ].copy()

    if new_df.empty:
        conn.close()

        return {
            "inserted": 0,
            "skipped": len(df)
        }

    insert_df = new_df[[
        "transaction_date",
        "description",
        "amount",
        "account",
        "category",
        "source",
        "transaction_hash"
    ]]

    insert_df.to_sql(
        "bank_transactions",
        conn,
        if_exists="append",
        index=False
    )

    conn.close()

    return {
        "inserted": len(insert_df),
        "skipped": len(df) - len(insert_df)
    }