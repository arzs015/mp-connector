"""
ui/beranda.py - Halaman Beranda (Omzet, profit, status toko) menggunakan services/ backend.
"""
import streamlit as st
from services import daftar_toko, ringkasan_omzet, status_koneksi, sinkron_produk

def render():
    st.markdown("""
        <style>
        .toko-card {
            background-color: #ffffff;
            padding: 20px;
            border-radius: 10px;
            border: 1px solid #e0e0e0;
            box-shadow: 0 2px 4px rgba(0,0,0,0.02);
            margin-bottom: 15px;
        }
        </style>
    """, unsafe_allow_html=True)

    st.title("📊 Beranda & Ringkasan Toko")
    st.write("Pantau omzet, profit, dan status koneksi seluruh toko Anda secara *real-time*.")

    res_toko = daftar_toko()
    if not res_toko["ok"]:
        st.error(f"Gagal memuat daftar toko: {res_toko['error']}")
        return

    toko_list = res_toko["data"]

    # Cek status koneksi per toko dan tampilkan peringatan jika terputus
    for toko in toko_list:
        res_stat = status_koneksi(toko["platform"])
        if res_stat["ok"]:
            is_conn = res_stat["data"]["terhubung"]
            if not is_conn:
                st.warning(f"⚠️ Toko **{toko['nama_toko']}** (`{toko['platform']}`) terputus atau belum terhubung.")
        else:
            st.error(f"Gagal cek status koneksi {toko['platform']}: {res_stat['error']}")

    # Pilih Periode
    col_p1, col_p2 = st.columns([2, 2])
    with col_p1:
        periode = st.selectbox("Periode Analisis:", ["hari_ini", "7_hari", "bulan_ini"], format_func=lambda x: {
            "hari_ini": "Hari Ini",
            "7_hari": "7 Hari Terakhir",
            "bulan_ini": "Bulan Ini"
        }[x])
    with col_p2:
        st.write("")
        st.write("")
        if st.button("📥 Sinkron Semua Toko Sekarang", type="primary", use_container_width=True):
            with st.spinner("Menyinkronkan data produk dari semua toko aktif..."):
                for t in toko_list:
                    if t["terhubung"]:
                        sinkron_produk(t["platform"])
                st.success("✅ Sinkronisasi semua toko berhasil!")
                st.rerun()

    st.markdown("---")
    st.markdown("### 🏬 Ringkasan Performa per Toko")
    cols = st.columns(len(toko_list) if toko_list else 1)

    for idx, toko in enumerate(toko_list):
        with cols[idx]:
            with st.container():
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

                if toko["terhubung"]:
                    if st.button(f"📥 Sinkron {toko['nama_toko']}", key=f"sync_{toko['platform']}", use_container_width=True):
                        with st.spinner(f"Sinkron {toko['nama_toko']}..."):
                            res_s = sinkron_produk(toko["platform"])
                            if res_s["ok"]:
                                st.success("Sinkron sukses!")
                                st.rerun()
                            else:
                                st.error(f"Gagal: {res_s['error']}")

