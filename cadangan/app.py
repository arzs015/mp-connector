"""
app.py (Fase 11 - Full OAuth & Dashboard UI)
"""
import os
import streamlit as st
import pandas as pd
import sqlite3

# Jembatan Secrets Streamlit Cloud
try:
    for key, value in st.secrets.items():
        os.environ[key] = str(value)
except Exception:
    pass

from db_setup import init_db, DB_PATH
from oauth_helper import proses_oauth_tiktok, ambil_toko_terhubung
from crew_runner import run_diagnosis, run_usulan, run_rencana, run_eksekusi

# Inisialisasi Database (Penting jika di Streamlit Cloud)
init_db()

st.set_page_config(page_title="MP-Connector", page_icon="🛒", layout="wide", initial_sidebar_state="expanded")

# ==========================================
# 1. HANDLER OAUTH (Menangkap Redirect dari TikTok)
# ==========================================
query_params = st.query_params
if "code" in query_params:
    auth_code = query_params["code"]
    with st.spinner("Menghubungkan ke TikTok Shop... Mohon tunggu."):
        sukses = proses_oauth_tiktok(auth_code)
    
    # Bersihkan URL agar kode tidak tersimpan di browser
    st.query_params.clear() 
    
    if sukses:
        st.success("🎉 Toko TikTok berhasil terhubung! Mengalihkan ke dashboard...")
        st.rerun()
    else:
        st.error("❌ Gagal menghubungkan toko. Pastikan Anda sudah memberikan izin (Scopes) di Partner Center dan kode belum kedaluwarsa.")

# ==========================================
# 2. CEK STATUS KONEKSI TOKO
# ==========================================
toko_aktif = ambil_toko_terhubung("tiktok")

if not toko_aktif:
    # --- HALAMAN LOGIN (Jika belum terhubung) ---
    st.title("🛒 Selamat Datang di MP-Connector")
    st.subheader("Hubungkan toko Anda untuk mulai menganalisis.")
    
    st.info("Aplikasi ini membutuhkan akses baca ke data produk dan pesanan Anda. Klik tombol di bawah untuk masuk ke TikTok Shop.")
    
    # Buat URL Otorisasi (Menggunakan SERVICE_ID)
    service_id = os.getenv("TIKTOK_SERVICE_ID", "ISI_SERVICE_ID_DISINI")
    redirect_uri = "https://mp-connector-cbzhayemrzmoevwu3egz5v.streamlit.app" # PASTIKAN URL INI SESUAI
    
    auth_url = f"https://services.tiktokshop.com/open/authorize?service_id={service_id}&redirect_uri={redirect_uri}"
    
    st.markdown(f"""
        <a href="{auth_url}" target="_blank">
            <button style="background-color:#ff0050; color:white; padding:15px 30px; border:none; border-radius:5px; font-size:18px; cursor:pointer; width:100%;">
                🎵 Hubungkan Toko TikTok
            </button>
        </a>
    """, unsafe_allow_html=True)
    st.stop() # HENTIKAN APLIKASI DI SINI JIKA BELUM TERHUBUNG

# ==========================================
# 3. DASHBOARD UTAMA (Jika toko sudah terhubung)
# ==========================================
nama_toko, access_token, shop_cipher = toko_aktif

with st.sidebar:
    st.title("MP-Connector")
    st.success(f"✅ Terhubung ke:\n**{nama_toko}**")
    
    if st.button("🔄 Reset Database ke Awal", use_container_width=True):
        if os.path.exists(DB_PATH): os.remove(DB_PATH)
        init_db()
        st.session_state.clear()
        st.rerun()

st.title(f"🛒 Dashboard Analisis")
st.markdown(f"Agen AI terhubung dengan **{nama_toko}** — dengan persetujuan manusia di setiap langkah.")

# --- METRIK ATAS ---
try:
    conn = sqlite3.connect(DB_PATH)
    df_awal = pd.read_sql_query("SELECT * FROM produk", conn)
    conn.close()

    total_omzet = (df_awal["terjual_7d"] * df_awal["harga_jual"]).sum()
    total_profit = ((df_awal["harga_jual"] - df_awal["harga_modal"]) * df_awal["terjual_7d"] - df_awal["biaya_iklan_7d"]).sum()
    sku_kritis = len(df_awal[df_awal["stok"] < 10])
    sku_mati = len(df_awal[(df_awal["stok"] > 20) & (df_awal["terjual_30d"] < 5)])
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Omzet (7 Hari)", f"Rp {total_omzet:,.0f}".replace(",", "."))
    col2.metric("Total Profit (7 Hari)", f"Rp {total_profit:,.0f}".replace(",", "."))
    col3.metric("SKU Stok Kritis (<10)", sku_kritis, delta="-Bahaya" if sku_kritis > 0 else "Aman", delta_color="inverse")
    col4.metric("SKU Stok Mati (>20)", sku_mati, delta="-Rugi" if sku_mati > 0 else "Aman", delta_color="inverse")
except Exception as e:
    st.warning(f"Menunggu data produk... {e}")

st.divider()

# --- STATE ALUR AGEN ---
if "stage" not in st.session_state: st.session_state.stage = "idle"
if "diagnosis" not in st.session_state: st.session_state.diagnosis = ""
if "usulan" not in st.session_state: st.session_state.usulan = ""
if "payload_rencana" not in st.session_state: st.session_state.payload_rencana = ""
if "hasil_eksekusi" not in st.session_state: st.session_state.hasil_eksekusi = ""

# --- ALUR KERJA ---
if st.session_state.stage == "idle":
    if st.button("▶️ Mulai Analisis Toko", type="primary", use_container_width=True):
        with st.spinner("Menganalisis (Agen membaca DB)..."):
            ok, hasil = run_diagnosis()
        if ok: st.session_state.diagnosis = hasil; st.session_state.stage = "diagnosis"; st.rerun()
        else: st.error(f"Gagal: {hasil}")

elif st.session_state.stage == "diagnosis":
    st.subheader("Tahap 1 — Diagnosis")
    st.markdown(st.session_state.diagnosis)
    if st.button("📝 Buat Usulan Tindakan", type="primary", use_container_width=True):
        with st.spinner("Menyusun usulan (Mengecek memori)..."):
            ok, hasil = run_usulan(st.session_state.diagnosis)
        if ok: st.session_state.usulan = hasil; st.session_state.stage = "usulan"; st.rerun()
        else: st.error(f"Gagal: {hasil}")

elif st.session_state.stage == "usulan":
    st.subheader("Tahap 2 — Usulan (GATE #1)")
    st.markdown(st.session_state.usulan)
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Setujui & Buat Rencana", type="primary", use_container_width=True):
            with st.spinner("Menyusun payload JSON..."):
                ok, hasil = run_rencana(st.session_state.usulan)
            if ok: st.session_state.payload_rencana = hasil; st.session_state.stage = "rencana"; st.rerun()
            else: st.error(f"Gagal: {hasil}")
    with col2:
        if st.button("❌ Tolak Usulan", use_container_width=True):
            st.session_state.stage = "idle"; st.rerun()

elif st.session_state.stage == "rencana":
    st.subheader("Tahap 3 — Rencana (GATE #2)")
    st.markdown("Payload JSON yang disetujui:")
    st.code(st.session_state.payload_rencana, language="json")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🚀 Eksekusi Sekarang", type="primary", use_container_width=True):
            with st.spinner("Mengeksekusi (Menulis ke DB & Memori)..."):
                ok, hasil = run_eksekusi(st.session_state.payload_rencana)
            if ok: st.session_state.hasil_eksekusi = hasil; st.session_state.stage = "selesai"; st.rerun()
            else: st.error(f"Gagal: {hasil}")
    with col2:
        if st.button("❌ Batalkan Eksekusi", use_container_width=True):
            st.session_state.stage = "idle"; st.rerun()

elif st.session_state.stage == "selesai":
    st.subheader("Tahap 4 — Selesai")
    st.success("Database telah diperbarui dan memori agen tersimpan.")
    st.markdown(st.session_state.hasil_eksekusi)
    st.divider()
    
    st.markdown("### 📊 Data Toko Terkini")
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT sku, nama_produk, stok, harga_jual, biaya_iklan_7d FROM produk", conn)
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown("### 🧠 Memori Agen (Riwayat Tindakan)")
    df_log = pd.read_sql_query("SELECT waktu, sku, jenis, nilai_lama, nilai_baru FROM riwayat_tindakan ORDER BY id DESC", conn)
    conn.close()
    
    if not df_log.empty:
        st.dataframe(df_log, use_container_width=True, hide_index=True)
    else:
        st.info("Belum ada tindakan yang tercatat di memori.")

    if st.button("🔄 Mulai Analisis Baru (Data Terkini)", type="primary", use_container_width=True):
        st.session_state.stage = "idle"
        st.rerun()