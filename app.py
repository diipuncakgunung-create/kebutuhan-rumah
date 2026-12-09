from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

import streamlit as st
from storage import initialize, read, write

st.set_page_config(page_title="Kebutuhan Rumah", page_icon="🏠")


def rupiah(value):
    return "Rp" + f"{value:,}".replace(",", ".")


def subtotal(qty, price):
    return int((Decimal(str(qty)) * price).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def save_check(query, ident, checkbox_key):
    write(query, (int(st.session_state[checkbox_key]), ident))


def bill_fields(name=None, due=None, amount=0):
    names = ["Air", "Listrik", "Internet 1", "Internet 2"]
    if name and name not in names:
        names.append(name)
    selected = st.selectbox("Jenis tagihan", names, index=names.index(name) if name else 0)
    deadline = st.date_input("Jatuh tempo", value=due or date.today())
    nominal = st.number_input("Nominal (Rp)", min_value=0, value=amount, step=1000)
    return selected, deadline, nominal


initialize()

st.html("""
    <style>
    [data-testid="stRadio"] [data-testid="stRadioOption"][data-selected] > div > div:first-child,
    [data-testid="stRadio"] label[data-baseweb="radio"]:has(input:checked) > div:first-of-type {
        background-color: #1d4ed8;
        border-color: #1d4ed8;
    }
    </style>
""")
page = st.radio("Menu", ["Daftar belanja", "Tagihan", "Rekap"], horizontal=True)
st.button("Perbarui tampilan")
st.html("""
    <style>
    .st-key-shopping_add .stFormSubmitButton button {
        background-color: #1d4ed8;
        border-color: #1d4ed8;
        color: white;
    }
    .st-key-shopping_add .stFormSubmitButton button:hover,
    .st-key-shopping_add .stFormSubmitButton button:active {
        background-color: #1e40af;
        border-color: #1e40af;
    }
    .st-key-shopping_list [data-testid="stHorizontalBlock"] {
        flex-wrap: nowrap;
        gap: 0.5rem;
    }
    .st-key-shopping_list [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        min-width: 0;
        width: auto;
    }
    .st-key-shopping_list [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {
        flex: 1 1 0;
        overflow-wrap: anywhere;
    }
    .st-key-shopping_list [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:not(:first-child) {
        flex: 0 0 auto;
    }
    .st-key-shopping_list .stButton button {
        padding-inline: 0.625rem;
        white-space: nowrap;
    }
    .st-key-shopping_list .stButton button p {
        font-size: 1.125rem;
    }
    .st-key-shopping_list [data-testid="stCheckbox"] label[data-selected] > div:has(> svg),
    .st-key-shopping_list [data-baseweb="checkbox"]:has(input:checked) > :first-child {
        background-color: #1d4ed8;
        border-color: #1d4ed8;
    }
    </style>
""")

if page == "Daftar belanja":
    with st.container(key="shopping_add"), st.form("shop", clear_on_submit=True, border=False):
        name = st.text_input("Barang", max_chars=100).strip()
        if st.form_submit_button("Tambah barang", type="primary"):
            if name:
                write("INSERT INTO shopping(name) VALUES (?)", (name,))
            else:
                st.warning("Isi nama barang.")
    shopping = read("SELECT id, name, bought FROM shopping ORDER BY id")
    with st.container(key="shopping_list", border=bool(shopping)):
        for number, (ident, name, bought) in enumerate(shopping, start=1):
            item, edit, remove = st.columns([5, 1, 1], vertical_alignment="center")
            checkbox_key = f"shopping_bought_{ident}"
            st.session_state[checkbox_key] = bool(bought)
            item.checkbox(
                f"{number}. {name}",
                key=checkbox_key,
                on_change=save_check,
                args=("UPDATE shopping SET bought=? WHERE id=?", ident, checkbox_key),
            )
            if edit.button("✎", key=f"edit_shop_{ident}", help=f"Ubah nama {name}"):
                st.session_state.shopping_action = ("edit", ident)
            if remove.button("×", key=f"remove_shop_{ident}", help=f"Hapus {name}"):
                st.session_state.shopping_action = ("remove", ident, name)

            action = st.session_state.get("shopping_action")
            if action == ("edit", ident):
                with st.form(f"shop_edit_{ident}"):
                    edited_name = st.text_input("Nama barang", value=name, max_chars=100).strip()
                    save_edit = st.form_submit_button("Simpan perubahan")
                    cancel_edit = st.form_submit_button("Batal")
                    if save_edit:
                        if edited_name:
                            write("UPDATE shopping SET name=? WHERE id=?", (edited_name, ident))
                            st.session_state.pop("shopping_action", None)
                            st.rerun()
                        st.warning("Isi nama barang.")
                    if cancel_edit:
                        st.session_state.pop("shopping_action", None)
                        st.rerun()
            elif action == ("remove", ident, name):
                with st.form(f"shop_remove_{ident}"):
                    st.write(f"Hapus {name} dari daftar belanja?")
                    confirm_remove = st.form_submit_button("Hapus barang", type="primary")
                    cancel_remove = st.form_submit_button("Batal")
                    if confirm_remove:
                        write("DELETE FROM shopping WHERE id=? AND name=?", (ident, name))
                    if confirm_remove or cancel_remove:
                        st.session_state.pop("shopping_action", None)
                        st.rerun()

elif page == "Tagihan":
    with st.container(key="shopping_add"), st.form("bill", clear_on_submit=True, border=False):
        name, due, amount = bill_fields()
        if st.form_submit_button("Catat tagihan", type="primary"):
            if amount > 0:
                write("INSERT INTO bills(name,due,amount) VALUES (?,?,?)", (name, due.isoformat(), amount))
            else:
                st.warning("Isi nominal tagihan.")

    rows = read("SELECT id, name, due, amount, paid FROM bills ORDER BY id")
    st.metric("Total masih harus dibayar", rupiah(sum(amount for _, _, _, amount, paid in rows if not paid)))
    with st.container(key="shopping_list", border=bool(rows)):
        for number, (ident, name, due, amount, paid) in enumerate(rows, start=1):
            detail, edit, remove = st.columns([5, 1, 1], vertical_alignment="center")
            deadline = date.fromisoformat(due)
            status = "Lunas" if paid else ("Lewat jatuh tempo" if deadline < date.today() else "Belum dibayar")
            checkbox_key = f"bill_paid_{ident}"
            st.session_state[checkbox_key] = bool(paid)
            with detail:
                st.checkbox(
                    f"{number}. {name}",
                    key=checkbox_key,
                    on_change=save_check,
                    args=("UPDATE bills SET paid=? WHERE id=?", ident, checkbox_key),
                )
                st.caption(f"{rupiah(amount)} · Jatuh tempo {deadline:%d/%m/%Y} · {status}")
            if edit.button("✎", key=f"edit_bill_{ident}", help=f"Ubah tagihan {name}"):
                st.session_state.bill_action = ("edit", ident)
            if remove.button("×", key=f"remove_bill_{ident}", help=f"Hapus tagihan {name}"):
                st.session_state.bill_action = ("remove", ident, name, due, amount)

            action = st.session_state.get("bill_action")
            if action == ("edit", ident):
                with st.form(f"bill_edit_{ident}"):
                    edited_name, edited_due, edited_amount = bill_fields(name, deadline, amount)
                    save_edit = st.form_submit_button("Simpan perubahan")
                    cancel_edit = st.form_submit_button("Batal")
                    if save_edit:
                        if edited_amount > 0:
                            write(
                                "UPDATE bills SET name=?, due=?, amount=? WHERE id=?",
                                (edited_name, edited_due.isoformat(), edited_amount, ident),
                            )
                            st.session_state.pop("bill_action", None)
                            st.rerun()
                        st.warning("Isi nominal tagihan.")
                    if cancel_edit:
                        st.session_state.pop("bill_action", None)
                        st.rerun()
            elif action == ("remove", ident, name, due, amount):
                with st.form(f"bill_remove_{ident}"):
                    st.write(f"Hapus tagihan {name} jatuh tempo {deadline:%d/%m/%Y}?")
                    confirm_remove = st.form_submit_button("Hapus tagihan", type="primary")
                    cancel_remove = st.form_submit_button("Batal")
                    if confirm_remove:
                        write("DELETE FROM bills WHERE id=? AND name=? AND due=? AND amount=?", (ident, name, due, amount))
                    if confirm_remove or cancel_remove:
                        st.session_state.pop("bill_action", None)
                        st.rerun()
elif page == "Rekap":
    visits = read("""
        SELECT visits.id, visits.saved, items.name, items.qty, items.price
        FROM visits JOIN items ON items.visit = visits.id
        ORDER BY visits.saved DESC, MAX(items.id) OVER (PARTITION BY visits.id) DESC, items.id
    """)
    bills = read("SELECT due, amount, paid FROM bills")
    current_month = date.today().isoformat()[:7]
    months = {current_month}
    months.update(saved[:7] for _, saved, _, _, _ in visits)
    months.update(due[:7] for due, _, _ in bills)
    month = st.selectbox(
        "Bulan rekap",
        [current_month, *sorted(months - {current_month}, reverse=True)],
        format_func=lambda value: f"{value[5:]}/{value[:4]}",
    )

    month_visits = {}
    for ident, saved, name, qty, price in visits:
        if saved[:7] == month:
            month_visits.setdefault((ident, saved), []).append((name, qty, price))
    visit_totals = {
        visit: sum(subtotal(qty, price) for _, qty, price in items)
        for visit, items in month_visits.items()
    }
    month_bills = [(amount, paid) for due, amount, paid in bills if due[:7] == month]
    paid_total = sum(amount for amount, paid in month_bills if paid)
    unpaid_total = sum(amount for amount, paid in month_bills if not paid)

    st.metric("Belanja tersimpan", rupiah(sum(visit_totals.values())))
    st.metric("Tagihan lunas", rupiah(paid_total))
    st.metric("Tagihan belum dibayar", rupiah(unpaid_total))
    st.caption("Belanja dihitung dari tanggal kunjungan. Tagihan dihitung dari tanggal jatuh tempo.")

    if month_visits:
        st.subheader("Riwayat kunjungan")
        for visit, items in month_visits.items():
            _, saved = visit
            with st.expander(f"{datetime.fromisoformat(saved):%d/%m/%Y %H:%M} · {rupiah(visit_totals[visit])}"):
                for name, qty, price in items:
                    st.write(f"{name} · {qty:g} × {rupiah(price)} = {rupiah(subtotal(qty, price))}")
