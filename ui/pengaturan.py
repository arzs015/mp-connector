"""
ui/pengaturan.py - Halaman Pengaturan & Hubungkan Toko
"""
import os
import streamlit as st
from oauth_helper import ambil_toko_terhubung, hapus_toko_terhubung
try:
    from shopee_oauth import get_shopee_auth_url, proses_oauth_shopee
except ImportError:
    get_shopee_auth_url = None
    proses_oauth_shopee = None

try:
    from oauth_helper import proses_oauth_tiktok
except ImportError:
    proses_oauth_tiktok = None

def render():
    st.title("🔗 Pengaturan & Hubungkan Toko")
    st.write("Hubungkan platform marketplace Anda agar AI dapat menganalisis data toko secara *real-time*.")

    toko_tiktok = ambil_toko_terhubung("tiktok")
    toko_shopee = ambil_toko_terhubung("shopee")

    col1, col2 = st.columns(2)

    # KOLOM TIKTOK
    with col1:
        st.markdown("### 🎵 TikTok Shop")
        if toko_tiktok:
            st.success(f"✅ Terhubung: **{toko_tiktok[0]}**")
            if st.button("📥 Sinkron Produk TikTok", key="sync_tiktok_btn", type="primary", use_container_width=True):
                with st.spinner("Menyinkronkan produk TikTok..."):
                    from services import sinkron_produk
                    res_sync = sinkron_produk("tiktok")
                    if res_sync["ok"]:
                        d = res_sync["data"]
                        st.success(f"Berhasil sinkron {d['jumlah_produk']} produk ({d['jumlah_sku']} SKU).")
                        st.rerun()
                    else:
                        st.error(f"Gagal sinkron: {res_sync['error']}")
            if st.button("Putuskan Koneksi TikTok", key="disconnect_tiktok_btn_pengaturan", use_container_width=True):
                hapus_toko_terhubung("tiktok")
                st.session_state.clear()
                st.rerun()
        else:
            service_id = os.getenv("TIKTOK_SERVICE_ID", "ISI_SERVICE_ID")
            # Deteksi otomatis apakah berjalan di localhost atau production
            try:
                base_url = st.get_option("server.baseUrlPath") or "http://localhost:8501"
            except Exception:
                base_url = "http://localhost:8501"
            
            # Jika berjalan di localhost, gunakan localhost URL untuk redirect_uri
            if "localhost" in base_url or "127.0.0.1" in base_url:
                redirect_uri = "http://localhost:8501"
            else:
                redirect_uri = "https://mp-connector-cbzhayemrzmoevwu3egz5v.streamlit.app"
                
            auth_url_tiktok = f"https://services.tiktokshop.com/open/authorize?service_id={service_id}&redirect_uri={redirect_uri}"
            st.markdown(f'<a href="{auth_url_tiktok}" target="_blank"><button style="background-color:#ff0050; color:white; padding:10px 20px; border:none; border-radius:5px; width:100%;">Hubungkan TikTok</button></a>', unsafe_allow_html=True)

    # KOLOM SHOPEE
    with col2:
        st.markdown("### 🛍️ Shopee")
        if toko_shopee:
            st.success(f"✅ Terhubung: **{toko_shopee[0]}**")
            if st.button("📥 Sinkron Produk Shopee", key="sync_shopee_btn", type="primary", use_container_width=True):
                with st.spinner("Menyinkronkan produk Shopee..."):
                    from services import sinkron_produk
                    # Coba shopee_jabar dulu, lalu shopee_jogja
                    res_sync = sinkron_produk("shopee_jabar")
                    if not res_sync["ok"]:
                        res_sync = sinkron_produk("shopee_jogja")
                    if res_sync["ok"]:
                        d = res_sync["data"]
                        st.success(f"Berhasil sinkron {d['jumlah_produk']} produk ({d['jumlah_sku']} SKU).")
                        st.rerun()
                    else:
                        st.error(f"Gagal sinkron: {res_sync['error']}")
            if st.button("Putuskan Koneksi Shopee", key="disconnect_shopee_btn_pengaturan", use_container_width=True):
                hapus_toko_terhubung("shopee")
                st.session_state.clear()
                st.rerun()
        else:
            if get_shopee_auth_url is None:
                st.error("Modul shopee_oauth tidak ditemukan.")
            else:
                try:
                    auth_url_shopee = get_shopee_auth_url()
                    st.markdown(f'<a href="{auth_url_shopee}" target="_blank"><button style="background-color:#ee4d2d; color:white; padding:10px 20px; border:none; border-radius:5px; width:100%;">Hubungkan Shopee (Klik Segera)</button></a>', unsafe_allow_html=True)
                    st.caption("⚠️ Link Shopee hanya berlaku 5 menit.")
                except Exception as e:
                    st.error(f"Gagal memuat tombol Shopee: {e}")

    st.divider()
    st.write("**Manual Otorisasi (Jika browser tidak kembali otomatis):**")
    col_input1, col_input2 = st.columns([1, 3])
    with col_input1:
        platform_pilihan = st.selectbox("Platform:", ["TikTok", "Shopee"], key="sel_platform_manual")
    with col_input2:
        url_manual = st.text_input("URL (?code=...):", type="password", key="txt_url_manual")

    if st.button("Proses URL Manual", key="btn_proses_url_manual_pengaturan"):
        if "code=" in url_manual:
            code_val = url_manual.split("code=")[1].split("&")[0]
            shop_id_val = url_manual.split("shop_id=")[1].split("&")[0] if "shop_id=" in url_manual else "0"
            with st.spinner("Memproses..."):
                try:
                    if platform_pilihan == "Shopee" and proses_oauth_shopee:
                        ok, msg = proses_oauth_shopee(code_val, shop_id_val)
                    else:
                        ok, msg = proses_oauth_tiktok(code_val)
                    if ok:
                        st.success(msg)
                        st.session_state.clear()
                        st.rerun()
                    else:
                        st.error(msg)
                except Exception as e:
                    st.error(f"Error: {e}")
        else:
            st.error("URL tidak valid. Pastikan ada ?code=...")
