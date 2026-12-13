"""
ui/produk.py - Halaman Produk (Daftar, cari, filter aktif/tidak aktif & platform) menggunakan services/ backend.
"""
import streamlit as st
import pandas as pd
from services import daftar_toko, daftar_produk

def render():
    st.title("📦 Daftar & Manajemen Produk")
    st.write("Cari dan filter produk dari toko yang aktif maupun belum terhubung.")

    res_toko = daftar_toko()
    if not res_toko["ok"]:
        st.error(f"Gagal memuat toko: {res_toko['error']}")
        return

    toko_list = res_toko["data"]
    
    # Filter status koneksi (Aktif / Tidak Aktif) di sidebar atau atas
    st.sidebar.markdown("### 🔍 Filter Toko & Status")
    status_filter = st.sidebar.radio("Status Toko:", ["Semua Toko", "Hanya Toko Aktif (Terhubung)", "Hanya Toko Belum Terhubung"], key="filter_status_toko")
    
    filtered_toko = []
    for t in toko_list:
        if status_filter == "Hanya Toko Aktif (Terhubung)" and not t["terhubung"]:
            continue
        if status_filter == "Hanya Toko Belum Terhubung" and t["terhubung"]:
            continue
        filtered_toko.append(t)

    platform_options = {f"{t['nama_toko']} ({'🟢 Aktif' if t['terhubung'] else '🔴 Belum Terhubung'})": t["platform"] for t in filtered_toko}

    col1, col2 = st.columns([2, 1])
    with col1:
        selected_display_names = st.multiselect("Pilih Toko Target:", list(platform_options.keys()), default=list(platform_options.keys()))
        selected_platforms = [platform_options[name] for name in selected_display_names]
    with col2:
        cari_keyword = st.text_input("Cari Produk / SKU:", placeholder="Ketik nama atau SKU...")

    all_items = []
    total_count = 0

    target_platforms = selected_platforms if selected_platforms else [t["platform"] for t in toko_list]
    for plat in target_platforms:
        res_prod = daftar_produk(platform=plat, cari=cari_keyword)
        if res_prod["ok"]:
            d = res_prod["data"]
            for item in d["item"]:
                item["toko"] = plat
                all_items.append(item)
            total_count += d["total"]

    st.markdown(f"Ditemukan total **{len(all_items)}** produk dari toko yang dipilih.")

    if all_items:
        df = pd.DataFrame(all_items)
        st.dataframe(df, width="stretch", hide_index=True)
    else:
        st.info("Tidak ada produk yang ditemukan untuk filter tersebut.")

