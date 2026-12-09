"""
app.py (Fase 10 - Database UI)
"""
import os
import streamlit as st
import pandas as pd

# Jembatan Secrets: Hanya jalankan jika di Streamlit Cloud
try:
    for key, value in st.secrets.items():
        os.environ[key] = str(value)
except Exception:
    pass  # Di laptop, abaikan karena kita pakai file .env

# Inisialisasi Database (Otomatis buat jika belum ada di cloud)
from db_setup import init_db
init_db()

import sqlite3
from crew_runner import run_diagnosis, run_usulan, run_rencana, run_eksekusi
from db_setup import DB_PATH

st.set_page_config(page_title="MP-Connector", page_icon="🛒", layout="wide", initial_sidebar_state="expanded")

# --- State ---
if "stage" not in st.session_state: st.session_state.stage = "idle"
if "diagnosis" not in st.session_state: st.session_state.diagnosis = ""
if "usulan" not in st.session_state: st.session_state.usulan = ""
if "payload_rencana" not in st.session_state: st.session_state.payload_rencana = ""
if "hasil_eksekusi" not in st.session_state: st.session_state.hasil_eksekusi = ""

# --- Sidebar ---
with st.sidebar:
    st.title("MP-Connector")
    st.caption("Agentic AI (Database Edition)")
    
    if st.button("🔄 Reset Database ke Awal", use_container_width=True):
        # Hapus DB lama, lalu buat ulang
        if os.path.exists(DB_PATH): os.remove(DB_PATH)
        init_db()
        st.session_state.stage = "idle"
        st.success("Database di-reset ke kondisi awal!")
        st.rerun()

    if st.button("❌ Reset Sesi (Tanpa Ubah DB)", use_container_width=True):
        st.session_state.stage = "idle"
        st.rerun()

# --- Header & Metrik Atas ---
st.title("🛒 MP-Connector Dashboard")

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
    st.warning(f"Menunggu inisialisasi database... {e}")

st.divider()

# --- Alur Kerja ---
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
    st.warning("Periksa usulan. Jika disetujui, agen akan menyusun payload eksekusi.")
    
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
    st.warning("Payload ini akan mengubah Database secara permanen.")
    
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
    
    # Tampilkan Tabel Produk
    st.markdown("### 📊 Data Toko Terkini")
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql_query("SELECT sku, nama_produk, stok, harga_jual, biaya_iklan_7d FROM produk", conn)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # Tampilkan Tabel Memori (Riwayat)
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