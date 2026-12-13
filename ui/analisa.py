"""
ui/analisa.py - Halaman Analisa (Diagnosis, harga, stok, saran) menggunakan services/ backend.
"""
import streamlit as st
from services import daftar_toko, ringkasan_omzet

def render():
    st.title("📈 Analisa & Ringkasan Toko")
    st.write("Analisa performa dan omzet toko secara real-time dari database.")

    res_toko = daftar_toko()
    if not res_toko["ok"]:
        st.error("Gagal memuat daftar toko.")
        return

    toko_list = res_toko["data"]
    platform_options = {t["nama_toko"]: t["platform"] for t in toko_list}

    col1, col2 = st.columns(2)
    with col1:
        pilihan_nama_toko = st.selectbox("Pilih Toko:", list(platform_options.keys()))
        platform_aktif = platform_options[pilihan_nama_toko]
    with col2:
        periode = st.selectbox("Periode:", ["hari_ini", "7_hari", "bulan_ini"], format_func=lambda x: {
            "hari_ini": "Hari Ini",
            "7_hari": "7 Hari Terakhir",
            "bulan_ini": "Bulan Ini"
        }[x])

    if st.button("📊 Ambil Ringkasan Analisa", type="primary", use_container_width=True):
        res = ringkasan_omzet(platform_aktif, periode)
        if res["ok"]:
            d = res["data"]
            st.success(f"Analisa untuk **{pilihan_nama_toko}** periode **{periode}**:")
            c1, c2, c3 = st.columns(3)
            c1.metric("Omzet", f"Rp {d['omzet']:,.0f}".replace(",", "."))
            c2.metric("Profit", f"Rp {d['profit']:,.0f}".replace(",", "."))
            c3.metric("Jumlah Pesanan", f"{d['jumlah_pesanan']} transaksi")
        else:
            st.error(f"Gagal mengambil ringkasan: {res['error']}")
