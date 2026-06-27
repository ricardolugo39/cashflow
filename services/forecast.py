import pandas as pd
from datetime import date, timedelta
from db.database import get_connection


def get_cashflow_forecast(days=30):
    conn = get_connection()

    balance = pd.read_sql(
        "SELECT * FROM balance_settings WHERE id = 1",
        conn
    )

    amazon = pd.read_sql("""
        SELECT
            expected_date AS event_date,
            'Amazon Payout' AS event_type,
            'Amazon Expected Payment' AS description,
            amount AS amount
        FROM amazon_payouts
        WHERE status = 'Pending'
    """, conn)

    obligations = pd.read_sql("""
        SELECT
            due_date AS event_date,
            'Obligation' AS event_type,
            description,
            -amount AS amount
        FROM upcoming_obligations
        WHERE status = 'Pending'
          AND payment_account = 'Novo'
    """, conn)

    loans = pd.read_sql("""
        SELECT
            payment_date AS event_date,
            'Loan Payment' AS event_type,
            'Loan Payment' AS description,
            -total_payment AS amount
        FROM loan_payments
    """, conn)

    conn.close()

    current_cash = get_current_cash_balance()

    today = date.today()
    end_date = today + timedelta(days=days)

    events = pd.concat([amazon, obligations, loans], ignore_index=True)

    if events.empty:
        return pd.DataFrame([{
            "event_date": today,
            "event_type": "Starting Cash",
            "description": "Current Novo Balance",
            "amount": current_cash,
            "running_balance": current_cash
        }])

    events["event_date"] = pd.to_datetime(events["event_date"]).dt.date

    events = events[
        (events["event_date"] >= today) &
        (events["event_date"] <= end_date)
    ].copy()

    events = events.sort_values("event_date")

    starting_row = pd.DataFrame([{
        "event_date": today,
        "event_type": "Starting Cash",
        "description": "Calculated Novo Balance",
        "amount": current_cash
    }])

    forecast = pd.concat([starting_row, events], ignore_index=True)

    forecast["running_balance"] = forecast["amount"].cumsum()

    return forecast

def get_current_cash_balance():
    conn = get_connection()

    balance = pd.read_sql("""
        SELECT *
        FROM balance_settings
        WHERE id = 1
    """, conn)

    if balance.empty:
        conn.close()
        return 0

    anchor_balance = balance.iloc[0]["current_novo_balance"]
    anchor_date = balance.iloc[0]["balance_date"]

    tx = pd.read_sql("""
        SELECT COALESCE(SUM(amount), 0) AS tx_sum
        FROM bank_transactions
        WHERE transaction_date > ?
    """, conn, params=[anchor_date])

    conn.close()

    tx_sum = tx.iloc[0]["tx_sum"]

    return anchor_balance + tx_sum