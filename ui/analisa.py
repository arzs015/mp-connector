"""
ui/analisa.py - Halaman Analisa (Diagnosis, harga, stok, saran)
"""
import streamlit as st
from ui.mock_data import daftar_toko, jalankan_analisa

def render():
    st.title("📈 Analisa & Diagnosis Toko")
    st.write("Gunakan AI untuk mendiagnosis kesehatan toko dan mendapatkan rekomendasi strategi.")

    res_toko = daftar_toko()
    if not res_toko["ok"]:
        st.error("Gagal memuat daftar toko.")
        return

    toko_list = res_toko["data"]
    platform_options = {t["nama_toko"]: t["platform"] for t in toko_list}

    col1, col2, col3 = st.columns(3)
    with col1:
        pilihan_nama_toko = st.selectbox("Pilih Toko:", list(platform_options.keys()))
        platform_aktif = platform_options[pilihan_nama_toko]
    with col2:
        jenis_analisa = st.selectbox("Jenis Analisa:", ["diagnosis", "harga", "stok", "saran_aksi"], format_func=lambda x: {
            "diagnosis": "🔍 Diagnosis Menyeluruh",
            "harga": "💰 Analisa Harga & Margin",
            "stok": "📦 Analisa Stok & SKU",
            "saran_aksi": "🚀 Saran Aksi Strategis"
        }[x])
    with col3:
        periode = st.selectbox("Periode:", ["hari_ini", "7_hari", "bulan_ini"], format_func=lambda x: {
            "hari_ini": "Hari Ini",
            "7_hari": "7 Hari Terakhir",
            "bulan_ini": "Bulan Ini"
        }[x])

    if st.button("🚀 Jalankan Analisa AI", type="primary", use_container_width=True):
        with st.spinner(f"Menjalankan analisa {jenis_analisa} untuk {pilihan_nama_toko}..."):
            res = jalankan_analisa(jenis_analisa, platform_aktif, periode)
            if res["ok"]:
                d = res["data"]
                st.success("Analisa selesai!")
                st.markdown(f"### {d['judul']}")
                st.info(d["ringkasan"])
                st.markdown("#### Rekomendasi / Saran:")
                for saran in d["saran"]:
                    st.markdown(f"- {saran}")
            else:
                st.error("Gagal menjalankan analisa.")
