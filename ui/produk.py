"""
ui/produk.py - Halaman Produk (Daftar, cari, filter per toko)
"""
import streamlit as st
from ui.mock_data import daftar_toko, daftar_produk

def render():
    st.title("📦 Daftar & Manajemen Produk")
    st.write("Cari dan filter produk dari berbagai platform toko Anda.")

    res_toko = daftar_toko()
    if not res_toko["ok"]:
        st.error(f"Gagal memuat toko: {res_toko['error']}")
        return

    toko_list = res_toko["data"]
    platform_options = {t["nama_toko"]: t["platform"] for t in toko_list}

    col1, col2 = st.columns([2, 1])
    with col1:
        pilihan_nama_toko = st.selectbox("Pilih Toko:", list(platform_options.keys()))
        platform_aktif = platform_options[pilihan_nama_toko]
    with col2:
        cari_keyword = st.text_input("Cari Produk / SKU:", placeholder="Ketik nama atau SKU...")

    res_prod = daftar_produk(platform=platform_aktif, cari=cari_keyword)
    if not res_prod["ok"]:
        st.error(f"Gagal memuat produk: {res_prod['error']}")
        return

    data_prod = res_prod["data"]
    items = data_prod["item"]
    total = data_prod["total"]

    st.markdown(f"Ditemukan **{total}** produk untuk toko **{pilihan_nama_toko}**.")

    if items:
        # Tampilkan sebagai tabel rapi
        import pandas as pd
        df = pd.DataFrame(items)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Tidak ada produk yang ditemukan.")
