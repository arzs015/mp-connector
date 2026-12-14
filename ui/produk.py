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
    target_platforms = selected_platforms if selected_platforms else [t["platform"] for t in toko_list]
    for plat in target_platforms:
        halaman = 1
        while True:
            res_prod = daftar_produk(platform=plat, cari=cari_keyword, halaman=halaman)
            if res_prod["ok"]:
                d = res_prod["data"]
                items = d["item"]
                if not items:
                    break
                for item in items:
                    item["toko"] = plat
                    all_items.append(item)
                if len(items) < 20 or len(all_items) >= d["total"]:
                    break
                halaman += 1
            else:
                break

    # Tab Manajemen Produk (Semua, Aktif, Diarsipkan / Tidak Aktif)
    tab_semua, tab_aktif, tab_arsip = st.tabs(["📦 Semua Produk", "✅ Produk Aktif", "🗄️ Produk Diarsipkan / Tidak Aktif"])

    def tampilkan_tabel(items):
        if items:
            df = pd.DataFrame(items)
            st.dataframe(df, width="stretch", hide_index=True)
            st.caption(f"Menampilkan {len(items)} produk.")
        else:
            st.info("Tidak ada produk dalam kategori ini.")

    produk_aktif = [i for i in all_items if i.get("stok", 0) > 0 or i.get("status") == "Aktif"]
    produk_arsip = [i for i in all_items if i not in produk_aktif]

    with tab_semua:
        st.markdown(f"### Semua Produk (Total: {len(all_items)})")
        tampilkan_tabel(all_items)

    with tab_aktif:
        st.markdown(f"### Produk Aktif (Total: {len(produk_aktif)})")
        tampilkan_tabel(produk_aktif)

    with tab_arsip:
        st.markdown(f"### Produk Diarsipkan / Tidak Aktif (Total: {len(produk_arsip)})")
        tampilkan_tabel(produk_arsip)


