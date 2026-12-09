from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import uuid

import streamlit as st
from storage import database, initialize, read, write

st.set_page_config(page_title="Kebutuhan Rumah", page_icon="🏠")


def rupiah(value):
    return "Rp" + f"{value:,}".replace(",", ".")


def subtotal(qty, price):
    return int((Decimal(str(qty)) * price).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def update_shopping_check(ident, checkbox_key):
    bought = int(st.session_state[checkbox_key])
    write("UPDATE shopping SET bought=? WHERE id=?", (bought, ident))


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
page = st.radio("Menu", ["Daftar belanja", "Kalkulator swalayan", "Tagihan", "Rekap"], horizontal=True)
st.button("Perbarui tampilan")
if page == "Daftar belanja":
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
                on_change=update_shopping_check,
                args=(ident, checkbox_key),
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
    with st.form("bill", clear_on_submit=True):
        name = st.selectbox("Jenis tagihan", ["Air", "Listrik", "Internet 1", "Internet 2"])
        due = st.date_input("Jatuh tempo")
        amount = st.number_input("Nominal (Rp)", min_value=0, step=1000)
        if st.form_submit_button("Catat tagihan"):
            if amount > 0:
                write("INSERT INTO bills(name,due,amount) VALUES (?,?,?)", (name, due.isoformat(), amount))
            else:
                st.warning("Isi nominal tagihan.")
    rows = read("SELECT * FROM bills ORDER BY paid, due, id")
    st.metric("Total masih harus dibayar", rupiah(sum(row[3] for row in rows if not row[4])))
    for ident, name, due, amount, paid in rows:
        deadline = date.fromisoformat(due)
        status = "Lunas" if paid else ("Lewat jatuh tempo" if deadline < date.today() else "Belum dibayar")
        st.write(f"{name} · {rupiah(amount)} · {status}")
        st.caption("Jatuh tempo " + deadline.strftime("%d/%m/%Y"))
        if st.button("Batalkan lunas" if paid else "Tandai lunas", key=f"bill{ident}"):
            write("UPDATE bills SET paid=? WHERE id=?", (1-paid, ident))
            st.rerun()
elif page == "Rekap":
    visits = read("""
        SELECT visits.saved, items.qty, items.price
        FROM visits JOIN items ON items.visit = visits.id
        ORDER BY visits.saved DESC, items.id
    """)
    bills = read("SELECT due, amount, paid FROM bills")
    current_month = date.today().isoformat()[:7]
    months = {current_month}
    months.update(saved[:7] for saved, _, _ in visits)
    months.update(due[:7] for due, _, _ in bills)
    month = st.selectbox(
        "Bulan rekap",
        [current_month, *sorted(months - {current_month}, reverse=True)],
        format_func=lambda value: f"{value[5:]}/{value[:4]}",
    )
    shopping_total = sum(subtotal(qty, price) for saved, qty, price in visits if saved[:7] == month)
    month_bills = [(amount, paid) for due, amount, paid in bills if due[:7] == month]
    paid_total = sum(amount for amount, paid in month_bills if paid)
    unpaid_total = sum(amount for amount, paid in month_bills if not paid)

    st.metric("Belanja tersimpan", rupiah(shopping_total))
    st.metric("Tagihan lunas", rupiah(paid_total))
    st.metric("Tagihan belum dibayar", rupiah(unpaid_total))
    st.caption("Belanja dihitung dari tanggal kunjungan. Tagihan dihitung dari tanggal jatuh tempo.")

else:
    cart = st.session_state.setdefault("cart", [])
    visit = st.session_state.setdefault("visit", str(uuid.uuid4()))
    history = read("SELECT name, price FROM items ORDER BY id DESC")
    known = {}
    for name, price in history:
        known.setdefault(name.casefold(), (name, price))
    for (name,) in read("SELECT name FROM shopping ORDER BY id DESC"):
        known.setdefault(name.casefold(), (name, None))
    selected = st.selectbox("Pilih barang", [None, *known], format_func=lambda k: known[k][0] if k else "Barang baru")
    name = known[selected][0] if selected else st.text_input("Nama barang baru", max_chars=100).strip()
    old = known.get(name.casefold(), (None, None))[1]
    if old is not None:
        st.caption("Harga terakhir per satuan " + rupiah(old))
    with st.form("item"):
        qty = st.number_input("Jumlah satuan", min_value=0.001, value=1.0, step=1.0, format="%.3f")
        price = st.number_input("Harga satuan hari ini (Rp)", min_value=0, value=old or 0, step=100, key="price_"+name.casefold())
        if st.form_submit_button("Masukkan ke keranjang"):
            if name and price > 0:
                cart.append((name, qty, price))
            else:
                st.warning("Isi nama dan harga barang.")
    for index, (name, qty, price) in enumerate(cart):
        st.write(f"{name} · {qty:g} × {rupiah(price)} = {rupiah(subtotal(qty, price))}")
        if st.button("Edit barang", key=f"edit_cart_{index}"):
            st.session_state.cart_edit = index
        if st.button("Hapus dari keranjang", key=f"remove{index}"):
            cart.pop(index)
            st.session_state.pop("cart_edit", None)
            st.rerun()
        if st.session_state.get("cart_edit") == index:
            with st.form(f"cart_edit_{index}"):
                edited_name = st.text_input("Nama barang", value=name, max_chars=100).strip()
                edited_qty = st.number_input(
                    "Jumlah satuan", min_value=0.001, value=qty, step=1.0, format="%.3f"
                )
                edited_price = st.number_input("Harga satuan (Rp)", min_value=1, value=price, step=100)
                save_edit = st.form_submit_button("Simpan perubahan")
                cancel_edit = st.form_submit_button("Batal")
                if save_edit:
                    if edited_name:
                        cart[index] = (edited_name, edited_qty, edited_price)
                        st.session_state.pop("cart_edit", None)
                        st.rerun()
                    st.warning("Isi nama barang.")
                if cancel_edit:
                    st.session_state.pop("cart_edit", None)
                    st.rerun()
    st.metric("Total keranjang", rupiah(sum(subtotal(q, p) for _, q, p in cart)))
    if st.button("Simpan kunjungan", disabled=not cart or "cart_edit" in st.session_state):
        with database() as db:
            added = db.execute(
                "INSERT INTO visits(id, saved) VALUES (?, ?) ON CONFLICT(id) DO NOTHING",
                (visit, datetime.now().isoformat(timespec="seconds")),
            )
            if added.rowcount:
                db.executemany("INSERT INTO items(visit,name,qty,price) VALUES (?,?,?,?)", [(visit, *row) for row in cart])
        cart.clear()
        st.session_state.pop("cart_edit", None)
        st.session_state.visit = str(uuid.uuid4())
        st.rerun()
    st.subheader("Riwayat kunjungan")
    for ident, saved in read("""
        SELECT visits.id, visits.saved
        FROM visits LEFT JOIN items ON items.visit = visits.id
        GROUP BY visits.id, visits.saved
        ORDER BY visits.saved DESC, COALESCE(MAX(items.id), 0) DESC, visits.id
    """):
        rows = read("SELECT name,qty,price FROM items WHERE visit=? ORDER BY id", (ident,))
        total = sum(subtotal(q, p) for _, q, p in rows)
        with st.expander(f"{datetime.fromisoformat(saved):%d/%m/%Y %H:%M} · {rupiah(total)}"):
            for name, qty, price in rows:
                st.write(f"{name} · {qty:g} × {rupiah(price)} = {rupiah(subtotal(qty, price))}")
