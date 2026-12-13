"""
app.py (Final Clean UI - Fase 16: Anti-Crash OAuth)
"""
import os
import re
import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime

st.set_page_config(page_title="MP-Connector", page_icon="🛒", layout="wide", initial_sidebar_state="expanded")

try:
    for key, value in st.secrets.items():
        os.environ[key] = str(value)
except Exception:
    pass

from db_setup import init_db, DB_PATH
from oauth_helper import proses_oauth_tiktok, ambil_toko_terhubung, hapus_toko_terhubung

try:
    from shopee_oauth import get_shopee_auth_url, proses_oauth_shopee
except ImportError:
    get_shopee_auth_url = None
    proses_oauth_shopee = None

try:
    from tools.shopee_api import sinkron_produk_shopee
except ImportError:
    sinkron_produk_shopee = None

try:
    from tools.tiktok_api import sinkron_produk
except ImportError:
    sinkron_produk = None

from crew_runner import run_diagnosis, run_usulan, run_rencana, run_eksekusi

init_db()

def get_last_sync(platform: str) -> str:
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("SELECT MAX(diperbarui) FROM produk WHERE sumber = ?", (platform,))
        row = cursor.fetchone()
        conn.close()
        if row and row[0]: return str(row[0])[:16]
        return "Belum pernah"
    except:
        return "Belum pernah"

# ==========================================
# 1. HANDLER OAUTH (Dilindungi Try-Except)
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
        if st.button("Kembali ke Dashboard", type="primary", key="btn_kembali_oauth"):
            st.rerun()
        st.stop()
    else:
        st.error(f"❌ Gagal Otorisasi: {pesan}")
        if st.button("Kembali ke Dashboard", type="primary", key="btn_kembali_oauth_err"):
            st.rerun()
        st.stop()

# ==========================================
# 2. AMBIL STATUS KONEKSI DATABASE
# ==========================================
toko_tiktok = ambil_toko_terhubung("tiktok")
toko_shopee = ambil_toko_terhubung("shopee")

# ==========================================
# 3. HEADER & TAB MENU
# ==========================================
st.title("🛒 MP-Connector Dashboard")
st.markdown("Agen AI cerdas — dengan persetujuan manusia di setiap langkah.")

tab_dashboard, tab_pengaturan = st.tabs(["📊 Dashboard Analisis", "🔗 Hubungkan Toko"])

# ==========================================
# TAB 1: PENGATURAN TOKO
# ==========================================
with tab_pengaturan:
    st.subheader("Hubungkan Toko Anda")
    st.write("Hubungkan platform marketplace Anda agar AI dapat menganalisis data toko secara *real-time*.")
    
    col1, col2 = st.columns(2)
    
    # KOLOM TIKTOK
    with col1:
        st.markdown("### 🎵 TikTok Shop")
        if toko_tiktok:
            st.success(f"✅ Terhubung: **{toko_tiktok[0]}**")
            st.info(f"⏱️ Sinkron terakhir: **{get_last_sync('tiktok')}**")
            
            if st.button("🔄 Sinkron Produk dari TikTok", key="sync_tiktok_btn", use_container_width=True):
                if sinkron_produk is None:
                    st.error("Fungsi sinkron_produk belum ada.")
                else:
                    with st.spinner("Menarik data dari TikTok..."):
                        try:
                            ok, msg = sinkron_produk()
                            if ok: 
                                st.success(msg)
                                st.rerun()
                            else: 
                                st.error(msg)
                        except Exception as e:
                            st.error(f"Gagal: {e}")
                            
            if st.button("Putuskan Koneksi TikTok", key="disconnect_tiktok_btn", use_container_width=True):
                hapus_toko_terhubung("tiktok")
                st.session_state.clear()
                st.rerun()
        else:
            service_id = os.getenv("TIKTOK_SERVICE_ID", "ISI_SERVICE_ID")
            redirect_uri = "https://mp-connector-cbzhayemrzmoevwu3egz5v.streamlit.app"
            auth_url_tiktok = f"https://services.tiktokshop.com/open/authorize?service_id={service_id}&redirect_uri={redirect_uri}"
            st.markdown(f'<a href="{auth_url_tiktok}" target="_blank"><button style="background-color:#ff0050; color:white; padding:10px 20px; border:none; border-radius:5px; width:100%;">Hubungkan TikTok</button></a>', unsafe_allow_html=True)

    # KOLOM SHOPEE
    with col2:
        st.markdown("### 🛍️ Shopee")
        if toko_shopee:
            st.success(f"✅ Terhubung: **{toko_shopee[0]}**")
            st.info(f"⏱️ Sinkron terakhir: **{get_last_sync('shopee')}**")
            
            if st.button("🔄 Sinkron Produk dari Shopee", key="sync_shopee_btn", use_container_width=True):
                if sinkron_produk_shopee is None:
                    st.error("Fungsi sinkron_produk_shopee belum ada.")
                else:
                    with st.spinner("Menarik data dari Shopee..."):
                        try:
                            ok, msg = sinkron_produk_shopee()
                            if ok: 
                                st.success(msg)
                                st.rerun()
                            else: 
                                st.error(msg)
                        except Exception as e:
                            st.error(f"Gagal: {e}")
            
            if st.button("Putuskan Koneksi Shopee", key="disconnect_shopee_btn", use_container_width=True):
                hapus_toko_terhubung("shopee")
                st.session_state.clear()
                st.rerun()
        else:
            if get_shopee_auth_url is None:
                st.error("Modul shopee_oauth tidak ditemukan.")
            else:
                try:
                    # Membuat URL baru setiap kali halaman dirender agar timestamp tidak expired
                    auth_url_shopee = get_shopee_auth_url()
                    st.markdown(f'<a href="{auth_url_shopee}" target="_blank"><button style="background-color:#ee4d2d; color:white; padding:10px 20px; border:none; border-radius:5px; width:100%;">Hubungkan Shopee (Klik Segera)</button></a>', unsafe_allow_html=True)
                    st.caption("⚠️ Link Shopee hanya berlaku 5 menit. Klik segera setelah halaman dimuat.")
                except Exception as e:
                    st.error(f"Gagal memuat tombol Shopee: {e}")

    st.divider()
    st.write("**Manual Otorisasi (Jika browser tidak kembali otomatis):**")
    st.write("Salin URL dari address bar browser Anda setelah login, lalu tempel di bawah ini:")
    
    col_input1, col_input2 = st.columns([1, 3])
    with col_input1:
        platform_pilihan = st.selectbox("Platform:", ["TikTok", "Shopee"])
    with col_input2:
        url_manual = st.text_input("URL (?code=...):", type="password")
        
    if st.button("Proses URL", key="btn_proses_url_manual"):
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

# ==========================================
# TAB 2: DASHBOARD ANALISIS UTAMA
# ==========================================
with tab_dashboard:
    if not toko_tiktok and not toko_shopee:
        st.info("👈 Silakan buka tab **'🔗 Hubungkan Toko'** terlebih dahulu untuk menyambungkan akun toko Anda.")
    else:
        pilihan_toko = []
        if toko_tiktok: pilihan_toko.append(("TikTok", toko_tiktok))
        if toko_shopee: pilihan_toko.append(("Shopee", toko_shopee))
        
        with st.sidebar:
            st.header("Pengaturan Aktif")
            
            def reset_state_on_change():
                st.session_state.stage = "idle"
                st.session_state.diagnosis = ""
                st.session_state.usulan = ""
                st.session_state.payload_rencana = ""
                st.session_state.hasil_eksekusi = ""

            platform_aktif = st.radio(
                "Pilih Toko yang Dianalisis:", 
                [p[0] for p in pilihan_toko],
                on_change=reset_state_on_change
            )
            
            nama_toko = [p[1][0] for p in pilihan_toko if p[0] == platform_aktif][0]
            st.success(f"✅ Menganalisis:\n**{nama_toko}** ({platform_aktif})")
            
            if st.button("🔄 Reset Database", key="btn_reset_db_sidebar", use_container_width=True):
                if os.path.exists(DB_PATH): 
                    os.remove(DB_PATH)
                init_db()
                st.session_state.clear()
                st.rerun()

        st.markdown(f"Agen AI terhubung dengan **{nama_toko}** — dengan persetujuan manusia di setiap langkah.")

        # --- METRIK ATAS ---
        try:
            conn = sqlite3.connect(DB_PATH)
            df_awal = pd.read_sql_query("SELECT * FROM produk", conn)
            conn.close()

            if not df_awal.empty:
                df_awal['harga_jual'] = pd.to_numeric(df_awal['harga_jual'], errors='coerce').fillna(0)
                df_awal['harga_modal'] = pd.to_numeric(df_awal['harga_modal'], errors='coerce').fillna(0)
                df_awal['terjual_7d'] = pd.to_numeric(df_awal['terjual_7d'], errors='coerce').fillna(0)
                df_awal['biaya_iklan_7d'] = pd.to_numeric(df_awal['biaya_iklan_7d'], errors='coerce').fillna(0)
                df_awal['stok'] = pd.to_numeric(df_awal['stok'], errors='coerce').fillna(0)
                df_awal['terjual_30d'] = pd.to_numeric(df_awal['terjual_30d'], errors='coerce').fillna(0)

                total_omzet = (df_awal["terjual_7d"] * df_awal["harga_jual"]).sum()
                total_profit = ((df_awal["harga_jual"] - df_awal["harga_modal"]) * df_awal["terjual_7d"] - df_awal["biaya_iklan_7d"]).sum()
                sku_kritis = len(df_awal[df_awal["stok"] < 10])
                sku_mati = len(df_awal[(df_awal["stok"] > 20) & (df_awal["terjual_30d"] < 5)])
                
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("Total Omzet (7 Hari)", f"Rp {total_omzet:,.0f}".replace(",", "."))
                col2.metric("Total Profit (7 Hari)", f"Rp {total_profit:,.0f}".replace(",", "."))
                col3.metric("SKU Stok Kritis (<10)", sku_kritis, delta="-Bahaya" if sku_kritis > 0 else "Aman", delta_color="inverse")
                col4.metric("SKU Stok Mati (>20)", sku_mati, delta="-Rugi" if sku_mati > 0 else "Aman", delta_color="inverse")
            else:
                st.info("Database kosong. Silakan sinkron produk di tab Pengaturan.")
        except Exception as e:
            st.warning(f"Menunggu data produk... {e}")

        st.divider()

        if "stage" not in st.session_state: st.session_state.stage = "idle"
        if "diagnosis" not in st.session_state: st.session_state.diagnosis = ""
        if "usulan" not in st.session_state: st.session_state.usulan = ""
        if "payload_rencana" not in st.session_state: st.session_state.payload_rencana = ""
        if "hasil_eksekusi" not in st.session_state: st.session_state.hasil_eksekusi = ""

        if st.session_state.stage == "idle":
            if st.button("▶️ Mulai Analisis Toko", key="btn_analisis", type="primary", use_container_width=True):
                with st.spinner(f"Menganalisis data {platform_aktif}..."):
                    ok, hasil = run_diagnosis(platform=platform_aktif) 
                if ok: 
                    st.session_state.diagnosis = hasil
                    st.session_state.stage = "diagnosis"
                    st.rerun()
                else: 
                    st.error(f"Gagal: {hasil}")

        elif st.session_state.stage == "diagnosis":
            st.subheader("Tahap 1 — Diagnosis")
            st.markdown(st.session_state.diagnosis)
            if st.button("📝 Buat Usulan Tindakan", key="btn_buat_usulan", type="primary", use_container_width=True):
                with st.spinner("Menyusun usulan..."):
                    ok, hasil = run_usulan(st.session_state.diagnosis)
                if ok: 
                    st.session_state.usulan = hasil
                    st.session_state.stage = "usulan"
                    st.rerun()
                else: 
                    st.error(f"Gagal: {hasil}")

        elif st.session_state.stage == "usulan":
            st.subheader("Tahap 2 — Usulan (GATE #1)")
            
            def parse_usulan(teks):
                pattern = r'(?m)^\s*\d+\.\s+.*'
                matches = list(re.finditer(pattern, teks))
                if not matches: return [teks]
                usulan_list = []
                for i in range(len(matches)):
                    start = matches[i].start()
                    end = matches[i+1].start() if i+1 < len(matches) else len(teks)
                    usulan_list.append(teks[start:end].strip())
                return usulan_list

            daftar_usulan = parse_usulan(st.session_state.usulan)
            usulan_terpilih = []
            
            for idx, usulan_teks in enumerate(daftar_usulan):
                judul_singkat = usulan_teks.split('\n')[0] 
                if st.checkbox(judul_singkat, value=True, key=f"cb_usulan_{idx}"):
                    usulan_terpilih.append(usulan_teks)
                st.info(usulan_teks)

            st.divider()
            col1, col2 = st.columns(2)
            with col1:
                if st.button("✅ Setujui yang Dicentang", key="btn_setujui_usulan", type="primary", use_container_width=True):
                    if not usulan_terpilih:
                        st.error("Pilih minimal satu usulan.")
                    else:
                        teks_terpilih = "\n\n".join(usulan_terpilih)
                        with st.spinner("Menyusun payload JSON..."):
                            ok, hasil = run_rencana(teks_terpilih)
                        if ok: 
                            st.session_state.payload_rencana = hasil
                            st.session_state.stage = "rencana"
                            st.rerun()
                        else: 
                            st.error(f"Gagal: {hasil}")
            with col2:
                if st.button("❌ Tolak Semua Usulan", key="btn_tolak_usulan", use_container_width=True):
                    st.session_state.stage = "idle"
                    st.rerun()

        elif st.session_state.stage == "rencana":
            st.subheader("Tahap 3 — Rencana (GATE #2)")
            st.markdown("Payload JSON yang disetujui:")
            st.code(st.session_state.payload_rencana, language="json")
            
            col1, col2 = st.columns(2)
            with col1:
                if st.button("🚀 Eksekusi Sekarang", key="btn_eksekusi", type="primary", use_container_width=True):
                    with st.spinner("Mengeksekusi..."):
                        ok, hasil = run_eksekusi(st.session_state.payload_rencana)
                    if ok: 
                        st.session_state.hasil_eksekusi = hasil
                        st.session_state.stage = "selesai"
                        st.rerun()
                    else: 
                        st.error(f"Gagal: {hasil}")
            with col2:
                if st.button("❌ Batalkan Eksekusi", key="btn_batal_eksekusi", use_container_width=True):
                    st.session_state.stage = "idle"
                    st.rerun()

        elif st.session_state.stage == "selesai":
            st.subheader("Tahap 4 — Selesai")
            st.success("Database telah diperbarui dan memori agen tersimpan.")
            st.markdown(st.session_state.hasil_eksekusi)
            st.divider()
            
            conn = sqlite3.connect(DB_PATH)
            df = pd.read_sql_query("SELECT sku, nama_produk, stok, harga_jual FROM produk LIMIT 20", conn)
            st.markdown("### 📊 Sampel Data Toko Terkini")
            st.dataframe(df, use_container_width=True, hide_index=True)

            df_log = pd.read_sql_query("SELECT waktu, sku, jenis, nilai_lama, nilai_baru FROM riwayat_tindakan ORDER BY id DESC LIMIT 10", conn)
            conn.close()
            
            st.markdown("### 🧠 Memori Agen (10 Tindakan Terakhir)")
            if not df_log.empty:
                st.dataframe(df_log, use_container_width=True, hide_index=True)
            else:
                st.info("Belum ada tindakan yang tercatat.")

            if st.button("🔄 Mulai Analisis Baru", key="btn_mulai_baru", type="primary", use_container_width=True):
                st.session_state.stage = "idle"
                st.rerun()