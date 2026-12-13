"""
ui/beranda.py - Halaman Beranda (Omzet, profit, status toko) menggunakan services/ backend.
"""
import streamlit as st
from services import daftar_toko, ringkasan_omzet, status_koneksi

def render():
    st.title("📊 Beranda & Ringkasan Toko")
    st.write("Pantau omzet, profit, dan status koneksi seluruh toko Anda di sini.")

    res_toko = daftar_toko()
    if not res_toko["ok"]:
        st.error(f"Gagal memuat daftar toko: {res_toko['error']}")
        return

    toko_list = res_toko["data"]

    # Cek status koneksi per toko dan tampilkan pesan error jika terputus
    for toko in toko_list:
        res_stat = status_koneksi(toko["platform"])
        if res_stat["ok"]:
            is_conn = res_stat["data"]["terhubung"]
            if not is_conn:
                st.warning(f"⚠️ Toko **{toko['nama_toko']}** (`{toko['platform']}`) terputus atau belum terhubung.")
        else:
            st.error(f"Gagal cek status koneksi {toko['platform']}: {res_stat['error']}")

    # Pilih Periode
    periode = st.selectbox("Periode Analisis:", ["hari_ini", "7_hari", "bulan_ini"], format_func=lambda x: {
        "hari_ini": "Hari Ini",
        "7_hari": "7 Hari Terakhir",
        "bulan_ini": "Bulan Ini"
    }[x])

    st.markdown("### Ringkasan Performa per Toko")
    cols = st.columns(len(toko_list))

    for idx, toko in enumerate(toko_list):
        with cols[idx]:
            st.markdown(f"#### {toko['nama_toko']}")
            st.caption(f"Platform: `{toko['platform']}`")
            status_badge = "🟢 Terhubung" if toko["terhubung"] else "🔴 Terputus"
            st.markdown(f"Status: **{status_badge}**")

            res_ringkasan = ringkasan_omzet(toko["platform"], periode)
            if res_ringkasan["ok"]:
                d = res_ringkasan["data"]
                st.metric("Omzet", f"Rp {d['omzet']:,.0f}".replace(",", "."))
                st.metric("Profit", f"Rp {d['profit']:,.0f}".replace(",", "."))
                st.metric("Pesanan", f"{d['jumlah_pesanan']} transaksi")
            else:
                st.metric("Omzet", "Rp 0")
                st.metric("Profit", "Rp 0")
                st.metric("Pesanan", "0 transaksi")
