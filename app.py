"""
app.py - Main Streamlit Application with Sidebar navigation and Modular UI pages
"""
import os
import streamlit as st

st.set_page_config(page_title="MP-Connector", page_icon="🛒", layout="wide", initial_sidebar_state="expanded")

try:
    for key, value in st.secrets.items():
        os.environ[key] = str(value)
except Exception:
    pass

from db_setup import init_db
from oauth_helper import proses_oauth_tiktok
try:
    from shopee_oauth import proses_oauth_shopee
except ImportError:
    proses_oauth_shopee = None

init_db()

# ==========================================
# 1. HANDLER OAUTH CALLBACK
# ==========================================
query_params = st.query_params
if "code" in query_params:
    auth_code = query_params["code"]
    shop_id = query_params.get("shop_id", "")
    
    with st.spinner("Memproses otorisasi dari Marketplace..."):
        try:
            if shop_id and shop_id.isdigit() and proses_oauth_shopee:
                sukses, pesan = proses_oauth_shopee(auth_code, shop_id)
            elif proses_oauth_tiktok:
                sukses, pesan = proses_oauth_tiktok(auth_code)
            else:
                sukses, pesan = False, "Modul OAuth tidak ditemukan."
        except Exception as e:
            sukses, pesan = False, f"Error sistem saat OAuth: {e}"
            
    st.query_params.clear()
    
    if sukses:
        st.success(pesan)
        st.balloons()
        st.info("👉 Silakan tutup tab ini, lalu **Refresh (F5)** tab utama aplikasi MP-Connector Anda.")
        if st.button("Kembali ke Beranda", type="primary", key="btn_kembali_oauth"):
            st.rerun()
        st.stop()
    else:
        st.error(f"❌ Gagal Otorisasi: {pesan}")
        if st.button("Kembali ke Beranda", type="primary", key="btn_kembali_oauth_err"):
            st.rerun()
        st.stop()

# ==========================================
# 2. SIDEBAR NAVIGATION & BUG FIX
# ==========================================
with st.sidebar:
    st.title("🛒 MP-Connector")
    st.markdown("Navigasi Halaman Utama")
    
    menu = st.radio(
        "Pilih Menu:",
        ["Beranda", "Produk", "Persetujuan", "Analisa", "Pengaturan"]
    )
    
    st.divider()
    st.markdown("### ⚡ Sinkronisasi Cepat")
    if st.button("📥 Sinkron Semua Toko", type="primary", use_container_width=True):
        with st.spinner("Menyinkronkan produk dari semua toko..."):
            from services import sinkron_produk, daftar_toko
            res_toko = daftar_toko()
            if res_toko["ok"]:
                for t in res_toko["data"]:
                    if t["terhubung"]:
                        sinkron_produk(t["platform"])
                st.success("✅ Sinkronisasi berhasil!")
                st.rerun()
            else:
                st.error("Gagal mendapatkan daftar toko.")

    if st.button("🔄 Refresh / Kembali", use_container_width=True):
        st.session_state.clear()
        st.rerun()

# ==========================================
# 3. ROUTING HALAMAN KE ui/
# ==========================================
if menu == "Beranda":
    from ui import beranda
    beranda.render()
elif menu == "Produk":
    from ui import produk
    produk.render()
elif menu == "Persetujuan":
    from ui import edit_produk
    edit_produk.render()
elif menu == "Analisa":
    from ui import analisa
    analisa.render()
elif menu == "Pengaturan":
    from ui import pengaturan
    pengaturan.render()
