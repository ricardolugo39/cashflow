import streamlit as st
from db.database import init_db, get_connection
import pandas as pd
from datetime import date
from services.import_novo import import_novo_csv
from services.import_amex import import_amex_csv
from services.forecast import get_cashflow_forecast, get_current_cash_balance
from services.expense_rules import seed_default_rules, apply_expense_rules

st.set_page_config(page_title="Cashflow Dashboard", layout="wide")

init_db()

#seed_default_rules()

st.title("Cashflow Dashboard")

tabs = st.tabs([
    "Dashboard",
    "Import Novo",
    "Import Amex",
    "Novo Balance",
    "Amazon Payouts",
    "Loan Payments",
    "Obligations",
    "Transactions",
    "Expense Rules",
    "Expense Control"
])

with tabs[0]:
    st.subheader("Dashboard")

    conn = get_connection()

    balance = pd.read_sql(
        "SELECT * FROM balance_settings WHERE id = 1",
        conn
    )

    pending_amazon = pd.read_sql(
        "SELECT * FROM amazon_payouts WHERE status = 'Pending' ORDER BY expected_date",
        conn
    )

    loan_payments = pd.read_sql(
        "SELECT * FROM loan_payments ORDER BY payment_date DESC",
        conn
    )

    novo_summary = pd.read_sql("""
        SELECT
            COUNT(*) AS total_transactions,
            COALESCE(SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END), 0) AS total_inflows,
            COALESCE(SUM(CASE WHEN amount < 0 THEN amount ELSE 0 END), 0) AS total_outflows,
            COALESCE(SUM(amount), 0) AS net_cashflow
        FROM bank_transactions
    """, conn)

    conn.close()

    current_cash = get_current_cash_balance()
    pending_amazon_total = pending_amazon["amount"].sum() if not pending_amazon.empty else 0
    latest_loan_balance = loan_payments.iloc[0]["remaining_balance"] if not loan_payments.empty else 0
    total_transactions = int(novo_summary.iloc[0]["total_transactions"])
    total_inflows = novo_summary.iloc[0]["total_inflows"]
    total_outflows = novo_summary.iloc[0]["total_outflows"]
    net_cashflow = novo_summary.iloc[0]["net_cashflow"]

    col1, col2, col3 = st.columns(3)

    col1.metric("Current Novo Cash", f"${current_cash:,.2f}")
    col2.metric("Pending Amazon Payouts", f"${pending_amazon_total:,.2f}")
    col3.metric("Latest Loan Balance", f"${latest_loan_balance:,.2f}")

    st.divider()
    st.subheader("30-Day Cashflow Forecast")

    forecast = get_cashflow_forecast(days=30)

    st.dataframe(forecast, width="stretch")

    st.divider()
    st.subheader("Novo Transaction Summary")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Transactions Imported", f"{total_transactions:,}")
    col2.metric("Total Inflows", f"${total_inflows:,.2f}")
    col3.metric("Total Outflows", f"${total_outflows:,.2f}")
    col4.metric("Net Cashflow", f"${net_cashflow:,.2f}")

    st.divider()
    st.subheader("Pending Amazon Payouts")
    st.dataframe(pending_amazon, use_container_width=True)

with tabs[1]:

    st.subheader("Import Novo CSV")

    uploaded_file = st.file_uploader(
        "Upload Novo CSV",
        type=["csv"]
    )

    if uploaded_file is not None:

        if st.button("Import Novo Transactions"):

            results = import_novo_csv(uploaded_file)

            st.success(
                f"""
                Import completed.

                Inserted: {results['inserted']}
                Skipped duplicates: {results['skipped']}
                """
            )

with tabs[2]:

    st.subheader("Import Amex CSV")

    uploaded_file = st.file_uploader(
        "Upload Amex CSV",
        type=["csv"]
    )

    if uploaded_file is not None:

        if st.button("Import Amex Transactions"):

            results = import_amex_csv(uploaded_file)

            st.success(
                f"""
                Import completed.

                Inserted: {results['inserted']}
                Skipped duplicates: {results['skipped']}
                """
            )

with tabs[3]:
    st.subheader("Set Current Novo Balance")

    with st.form("balance_form"):
        current_balance = st.number_input("Current Novo Balance", min_value=0.0, step=100.0)
        balance_date = st.date_input("Balance Date", value=date.today())
        submitted = st.form_submit_button("Save Balance")

        if submitted:
            conn = get_connection()
            cur = conn.cursor()

            cur.execute("""
            INSERT INTO balance_settings (id, current_novo_balance, balance_date)
            VALUES (1, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                current_novo_balance = excluded.current_novo_balance,
                balance_date = excluded.balance_date,
                updated_at = CURRENT_TIMESTAMP
            """, (current_balance, str(balance_date)))

            conn.commit()
            conn.close()

            st.success("Novo balance saved.")

with tabs[4]:
    st.subheader("Amazon Expected Payouts")

    with st.form("amazon_payout_form"):
        expected_date = st.date_input("Expected Payment Date", value=date.today())
        amount = st.number_input("Amount", step=100.0)
        notes = st.text_input("Notes")
        submitted = st.form_submit_button("Add Amazon Payout")

        if submitted:
            conn = get_connection()
            cur = conn.cursor()

            cur.execute("""
            INSERT INTO amazon_payouts (expected_date, amount, notes)
            VALUES (?, ?, ?)
            """, (str(expected_date), amount, notes))

            conn.commit()
            conn.close()

            st.success("Amazon payout added.")

    conn = get_connection()
    payouts = pd.read_sql("""
        SELECT *
        FROM amazon_payouts
        ORDER BY expected_date ASC
    """, conn)
    conn.close()

    st.divider()
    st.subheader("Existing Amazon Payouts")
    st.dataframe(payouts, width="stretch")

    if not payouts.empty:
        payout_ids = payouts["id"].tolist()

        selected_id = st.selectbox(
            "Select payout to edit",
            payout_ids
        )

        selected_row = payouts[payouts["id"] == selected_id].iloc[0]

        with st.form("edit_amazon_payout_form"):
            new_expected_date = st.date_input(
                "Edit Expected Date",
                value=pd.to_datetime(selected_row["expected_date"]).date()
            )

            new_amount = st.number_input(
                "Edit Amount",
                value=float(selected_row["amount"]),
                step=100.0
            )

            new_status = st.selectbox(
                "Status",
                ["Pending", "Received", "Cancelled"],
                index=["Pending", "Received", "Cancelled"].index(selected_row["status"])
            )

            new_notes = st.text_input(
                "Edit Notes",
                value="" if pd.isna(selected_row["notes"]) else selected_row["notes"]
            )

            col1, col2 = st.columns(2)

            update_clicked = col1.form_submit_button("Update Payout")
            delete_clicked = col2.form_submit_button("Delete Payout")

            if update_clicked:
                conn = get_connection()
                cur = conn.cursor()

                cur.execute("""
                UPDATE amazon_payouts
                SET expected_date = ?,
                    amount = ?,
                    status = ?,
                    notes = ?
                WHERE id = ?
                """, (
                    str(new_expected_date),
                    new_amount,
                    new_status,
                    new_notes,
                    selected_id
                ))

                conn.commit()
                conn.close()

                st.success("Amazon payout updated.")
                st.rerun()

            if delete_clicked:
                conn = get_connection()
                cur = conn.cursor()

                cur.execute("""
                DELETE FROM amazon_payouts
                WHERE id = ?
                """, (selected_id,))

                conn.commit()
                conn.close()

                st.success("Amazon payout deleted.")
                st.rerun()

with tabs[5]:
    st.subheader("Loan Payments")

    with st.form("loan_form"):
        payment_date = st.date_input("Payment Date", value=date.today())
        total_payment = st.number_input("Total Payment", step=50.0)
        principal = st.number_input("Principal", step=50.0)
        interest = st.number_input("Interest", step=10.0)
        remaining_balance = st.number_input("Remaining Balance", step=100.0)
        notes = st.text_input("Notes")
        submitted = st.form_submit_button("Add Loan Payment")

        if submitted:
            conn = get_connection()
            cur = conn.cursor()

            cur.execute("""
            INSERT INTO loan_payments (
                payment_date,
                total_payment,
                principal,
                interest,
                remaining_balance,
                notes
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """, (
                str(payment_date),
                total_payment,
                principal,
                interest,
                remaining_balance,
                notes
            ))

            conn.commit()
            conn.close()

            st.success("Loan payment added.")

    conn = get_connection()
    loans = pd.read_sql("SELECT * FROM loan_payments ORDER BY payment_date DESC", conn)
    conn.close()

    st.dataframe(loans, use_container_width=True)

with tabs[6]:
    st.subheader("Upcoming Obligations")

    payment_account_options = ["Novo", "Amex", "Other"]

    with st.form("obligation_form"):
        due_date = st.date_input("Due Date", value=date.today())
        description = st.text_input("Description")
        amount = st.number_input("Amount", step=50.0)
        category = st.selectbox(
            "Category",
            [
                "Credit Card",
                "Loan",
                "Software",
                "Insurance",
                "Tax Software",
                "Inventory",
                "Other"
            ]
        )
        obligation_type = st.selectbox(
            "Obligation Type",
            ["dynamic", "fixed"]
        )
        recurring = st.selectbox(
            "Recurring",
            ["No", "Yes"]
        )
        payment_account = st.selectbox(
            "Payment Account",
            payment_account_options
        )
        notes = st.text_input("Notes")

        submitted = st.form_submit_button("Add Obligation")

        if submitted:
            conn = get_connection()
            cur = conn.cursor()

            cur.execute("""
            INSERT INTO upcoming_obligations (
                due_date,
                description,
                amount,
                category,
                obligation_type,
                status,
                recurring,
                notes,
                payment_account
            )
            VALUES (?, ?, ?, ?, ?, 'Pending', ?, ?, ?)
            """, (
                str(due_date),
                description,
                amount,
                category,
                obligation_type,
                recurring,
                notes,
                payment_account
            ))

            conn.commit()
            conn.close()

            st.success("Obligation added.")
            st.rerun()

    conn = get_connection()
    obligations = pd.read_sql("""
        SELECT *
        FROM upcoming_obligations
        ORDER BY due_date ASC
    """, conn)
    conn.close()

    st.divider()
    st.subheader("Existing Obligations")
    st.dataframe(obligations, width="stretch")

    if not obligations.empty:
        selected_id = st.selectbox(
            "Select obligation to edit",
            obligations["id"].tolist()
        )

        selected_row = obligations[obligations["id"] == selected_id].iloc[0]

        category_options = [
            "Credit Card",
            "Loan",
            "Software",
            "Insurance",
            "Tax Software",
            "Inventory",
            "Other"
        ]

        status_options = ["Pending", "Paid", "Cancelled"]
        type_options = ["dynamic", "fixed"]
        recurring_options = ["No", "Yes"]

        current_payment_account = (
            selected_row["payment_account"]
            if "payment_account" in selected_row.index and pd.notna(selected_row["payment_account"])
            else "Novo"
        )

        with st.form("edit_obligation_form"):
            edit_due_date = st.date_input(
                "Edit Due Date",
                value=pd.to_datetime(selected_row["due_date"]).date()
            )

            edit_description = st.text_input(
                "Edit Description",
                value=selected_row["description"]
            )

            edit_amount = st.number_input(
                "Edit Amount",
                value=float(selected_row["amount"]),
                step=50.0
            )

            edit_category = st.selectbox(
                "Edit Category",
                category_options,
                index=category_options.index(selected_row["category"])
                if selected_row["category"] in category_options else 0
            )

            edit_obligation_type = st.selectbox(
                "Edit Obligation Type",
                type_options,
                index=type_options.index(selected_row["obligation_type"])
                if selected_row["obligation_type"] in type_options else 0
            )

            edit_status = st.selectbox(
                "Edit Status",
                status_options,
                index=status_options.index(selected_row["status"])
                if selected_row["status"] in status_options else 0
            )

            edit_recurring = st.selectbox(
                "Edit Recurring",
                recurring_options,
                index=recurring_options.index(selected_row["recurring"])
                if selected_row["recurring"] in recurring_options else 0
            )

            edit_payment_account = st.selectbox(
                "Edit Payment Account",
                payment_account_options,
                index=payment_account_options.index(current_payment_account)
                if current_payment_account in payment_account_options else 0
            )

            edit_notes = st.text_input(
                "Edit Notes",
                value="" if pd.isna(selected_row["notes"]) else selected_row["notes"]
            )

            col1, col2 = st.columns(2)

            update_clicked = col1.form_submit_button("Update Obligation")
            delete_clicked = col2.form_submit_button("Delete Obligation")

            if update_clicked:
                conn = get_connection()
                cur = conn.cursor()

                cur.execute("""
                UPDATE upcoming_obligations
                SET due_date = ?,
                    description = ?,
                    amount = ?,
                    category = ?,
                    obligation_type = ?,
                    status = ?,
                    recurring = ?,
                    payment_account = ?,
                    notes = ?
                WHERE id = ?
                """, (
                    str(edit_due_date),
                    edit_description,
                    edit_amount,
                    edit_category,
                    edit_obligation_type,
                    edit_status,
                    edit_recurring,
                    edit_payment_account,
                    edit_notes,
                    selected_id
                ))

                conn.commit()
                conn.close()

                st.success("Obligation updated.")
                st.rerun()

            if delete_clicked:
                conn = get_connection()
                cur = conn.cursor()

                cur.execute("""
                DELETE FROM upcoming_obligations
                WHERE id = ?
                """, (selected_id,))

                conn.commit()
                conn.close()

                st.success("Obligation deleted.")
                st.rerun()

with tabs[7]:
    st.subheader("Transactions")

    conn = get_connection()
    cur = conn.cursor()

    # Ensure Amex enrichment columns exist
    try:
        cur.execute("ALTER TABLE card_transactions ADD COLUMN vendor_name TEXT")
    except:
        pass

    try:
        cur.execute("ALTER TABLE card_transactions ADD COLUMN is_recurring TEXT DEFAULT 'No'")
    except:
        pass

    conn.commit()

    bank_tx = pd.read_sql("""
        SELECT
            id,
            transaction_date,
            description,
            amount,
            category,
            source
        FROM bank_transactions
        ORDER BY transaction_date DESC, id DESC
    """, conn)

    card_tx = pd.read_sql("""
        SELECT
            id,
            transaction_date,
            description,
            vendor_name,
            category,
            is_recurring,
            amount,
            source
        FROM card_transactions
        ORDER BY transaction_date DESC, id DESC
    """, conn)

    conn.close()

    st.subheader("Novo Transactions")
    st.write(f"{len(bank_tx)} records")
    st.dataframe(bank_tx, width="stretch")

    st.divider()
    st.subheader("Delete Novo Transaction")

    if not bank_tx.empty:

        selected_novo_id = st.selectbox(
            "Select transaction ID",
            bank_tx["id"].tolist()
        )

        selected_tx = bank_tx[
            bank_tx["id"] == selected_novo_id
        ].iloc[0]

        st.write(
            f"{selected_tx['transaction_date']} | "
            f"{selected_tx['description']} | "
            f"${selected_tx['amount']:,.2f}"
        )

        if st.button("Delete Selected Novo Transaction"):

            conn = get_connection()
            cur = conn.cursor()

            cur.execute("""
                DELETE FROM bank_transactions
                WHERE id = ?
            """, (int(selected_novo_id),))

            conn.commit()
            conn.close()

            st.success("Transaction deleted.")
            st.rerun()

    st.divider()

    st.subheader("Amex Transactions")
    st.write(f"{len(card_tx)} records")
    st.dataframe(card_tx, width="stretch")


with tabs[8]:

    seed_default_rules()

    st.subheader("Expense Rules")

    if st.button("Apply Rules to Amex Transactions"):
        updated = apply_expense_rules()
        st.success(f"Updated {updated} transactions.")
        st.rerun()

    with st.form("expense_rule_form"):

        keyword = st.text_input("Keyword")
        vendor_name = st.text_input("Vendor Name")

        category = st.selectbox(
            "Category",
            [
                "Advertising",
                "Marketing",
                "Marketing Software",
                "Ecommerce Platform",
                "Shipping",
                "Shipping Software",
                "Accounting",
                "Cloud Storage",
                "AI Software",
                "Inventory",
                "Office Expense",
                "Interest Expense",
                "Fees",
                "Uncategorized"
            ]
        )

        is_recurring = st.selectbox(
            "Recurring",
            ["No", "Yes"]
        )

        submitted = st.form_submit_button("Add Rule")

        if submitted:
            conn = get_connection()
            cur = conn.cursor()

            cur.execute("""
            INSERT INTO expense_rules (
                keyword,
                vendor_name,
                category,
                is_recurring
            )
            VALUES (?, ?, ?, ?)
            """, (
                keyword.upper().strip(),
                vendor_name.strip(),
                category,
                is_recurring
            ))

            conn.commit()
            conn.close()

            st.success("Rule added.")
            st.rerun()

    conn = get_connection()

    rules = pd.read_sql("""
        SELECT *
        FROM expense_rules
        ORDER BY id ASC
    """, conn)

    conn.close()

    st.divider()
    st.subheader("Existing Rules")
    st.dataframe(rules, width="stretch")


with tabs[9]:

    st.subheader("Expense Control")

    conn = get_connection()

    card_tx = pd.read_sql("""
        SELECT
            id,
            transaction_date,
            description,
            amount,
            COALESCE(category, 'Uncategorized') AS category,
            COALESCE(vendor_name, 'Uncategorized') AS vendor_name,
            COALESCE(is_recurring, 'No') AS is_recurring
        FROM card_transactions
    """, conn)

    conn.close()

    if card_tx.empty:

        st.info("No Amex transactions imported yet.")

    else:

        card_tx["transaction_date"] = pd.to_datetime(
            card_tx["transaction_date"]
        )

        expenses = card_tx[
            ~card_tx["description"].str.upper().str.contains(
                "AUTOPAY PAYMENT",
                na=False
            )
        ].copy()

        total_spend = expenses["amount"].sum()

        recurring = expenses[
            expenses["is_recurring"] == "Yes"
        ]

        uncategorized = expenses[
            expenses["category"] == "Uncategorized"
        ]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Amex Spend",
            f"${total_spend:,.2f}"
        )

        col2.metric(
            "Recurring Spend",
            f"${recurring['amount'].sum():,.2f}"
        )

        col3.metric(
            "Uncategorized Transactions",
            f"{len(uncategorized):,}"
        )

        st.divider()
        st.subheader("Spend by Category")

        spend_by_category = (
            expenses
            .groupby("category")["amount"]
            .sum()
            .reset_index()
            .sort_values("amount", ascending=False)
        )

        st.dataframe(
            spend_by_category,
            width="stretch"
        )

        st.divider()
        st.subheader("Recurring Expenses")

        recurring_summary = (
            recurring
            .groupby(
                ["vendor_name", "category"]
            )["amount"]
            .sum()
            .reset_index()
            .sort_values("amount", ascending=False)
        )

        st.dataframe(
            recurring_summary,
            width="stretch"
        )

        st.divider()
        st.subheader("Top Vendors")

        vendor_summary = (
            expenses
            .groupby("vendor_name")["amount"]
            .sum()
            .reset_index()
            .sort_values("amount", ascending=False)
        )

        st.dataframe(
            vendor_summary,
            width="stretch"
        )

        st.divider()
        st.subheader("Uncategorized Transactions")

        st.dataframe(
            uncategorized[
                [
                    "transaction_date",
                    "description",
                    "amount"
                ]
            ].sort_values(
                "transaction_date",
                ascending=False
            ),
            width="stretch"
        )