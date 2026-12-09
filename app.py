"""
app.py — Fase 9a (Polish Dashboard)
-----------------------------------
Streamlit UI dengan visualisasi, filter, dan tombol reset data.
"""

import os
import shutil
import pandas as pd
import streamlit as st
import os

# MENGHUBUNGKAN STREAMLIT SECRETS KE OS.ENVIRON
for key, value in st.secrets.items():
    os.environ[key] = str(value)

# ... sisa kode Anda di bawahnya ...

from crew_runner import (
    run_diagnosis,
    run_usulan,
    run_rencana,
    run_eksekusi,
    read_pending_payload,
)
from tools.marketplace_actions import BACKUP_PATH, DATA_PATH, LOG_PATH, PENDING_PATH

# === Konfigurasi halaman ===
st.set_page_config(
    page_title="MP-Connector",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="expanded",
)

# === Inisialisasi state ===
if "stage" not in st.session_state:
    st.session_state.stage = "idle"
if "diagnosis" not in st.session_state:
    st.session_state.diagnosis = ""
if "usulan" not in st.session_state:
    st.session_state.usulan = ""
if "rencana" not in st.session_state:
    st.session_state.rencana = ""
if "hasil_eksekusi" not in st.session_state:
    st.session_state.hasil_eksekusi = ""

# === Sidebar ===
with st.sidebar:
    st.image("https://img.icons8.com/color/96/shopping-cart--v1.png", width=60)
    st.title("MP-Connector")
    st.caption("Agentic AI untuk Toko Online")
    
    st.divider()
    st.subheader("Status Sistem")
    stage_labels = {
        "idle": "🟢 Siap memulai",
        "diagnosis": "🟡 Diagnosis selesai",
        "usulan": "🟡 Menunggu persetujuan usulan",
        "rencana": "🟠 Menunggu persetujuan eksekusi",
        "selesai": "✅ Eksekusi selesai",
    }
    st.info(stage_labels.get(st.session_state.stage, "Unknown"))

    st.divider()
    st.subheader("Kontrol")
    
    # Tombol Reset Data (Baru di Fase 9a)
    if st.button("🔄 Reset Data Toko", use_container_width=True, help="Kembalikan CSV ke kondisi awal dan hapus log"):
        if os.path.exists(BACKUP_PATH):
            shutil.copy2(BACKUP_PATH, DATA_PATH)
            for p in (LOG_PATH, PENDING_PATH):
                if os.path.exists(p):
                    os.remove(p)
            st.session_state.stage = "idle"
            st.session_state.diagnosis = ""
            st.session_state.usulan = ""
            st.session_state.rencana = ""
            st.session_state.hasil_eksekusi = ""
            st.toast("✅ Data toko berhasil di-reset ke kondisi awal!", icon="🔄")
            st.rerun()
        else:
            st.error("File backup tidak ditemukan.")

    if st.button("❌ Reset Sesi Saja", use_container_width=True, help="Kembali ke layar awal tanpa mengubah data"):
        st.session_state.stage = "idle"
        st.session_state.diagnosis = ""
        st.session_state.usulan = ""
        st.session_state.rencana = ""
        st.session_state.hasil_eksekusi = ""
        st.rerun()

# === Header Utama ===
st.title("🛒 MP-Connector Dashboard")
st.markdown("Agen AI pengusul tindakan toko — dengan **persetujuan manusia** di setiap langkah.")

# === Tampilkan Metrik Ringkasan (Hanya jika data CSV ada) ===
try:
    df_awal = pd.read_csv(DATA_PATH)
    
    # Hitung metrik ringkasan
    total_omzet = (df_awal["terjual_7d"] * df_awal["harga_jual"]).sum()
    total_profit = ((df_awal["harga_jual"] - df_awal["harga_modal"]) * df_awal["terjual_7d"] - df_awal["biaya_iklan_7d"]).sum()
    sku_kritis = len(df_awal[df_awal["stok"] < 10])
    sku_mati = len(df_awal[(df_awal["stok"] > 20) & (df_awal["terjual_30d"] < 5)])
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Omzet (7 Hari)", f"Rp {total_omzet:,.0f}".replace(",", "."))
    col2.metric("Total Profit (7 Hari)", f"Rp {total_profit:,.0f}".replace(",", "."))
    col3.metric("SKU Stok Kritis (<10)", sku_kritis, delta="-Bahaya" if sku_kritis > 0 else "Aman", delta_color="inverse")
    col4.metric("SKU Stok Mati (>20)", sku_mati, delta="-Rugi" if sku_mati > 0 else "Aman", delta_color="inverse")
    
    st.divider()
except Exception as e:
    st.warning(f"Gagal membaca data awal: {e}")

# === Tahap 1: Belum mulai ===
if st.session_state.stage == "idle":
    st.info("Klik tombol di bawah untuk memulai analisis toko. Proses ini memakan waktu 30–90 detik.")
    if st.button("▶️ Mulai Analisis Toko", type="primary", use_container_width=True):
        with st.spinner("Analis membaca data dan menghitung metrik..."):
            ok, hasil = run_diagnosis()
        if ok:
            st.session_state.diagnosis = hasil
            st.session_state.stage = "diagnosis"
            st.rerun()
        else:
            st.error(f"Diagnosis gagal: {hasil}")

# === Tahap 2: Diagnosis selesai ===
elif st.session_state.stage == "diagnosis":
    st.subheader("Tahap 1 — Hasil Diagnosis")
    st.markdown(st.session_state.diagnosis)

    st.divider()
    if st.button("📝 Buat Usulan Tindakan", type="primary", use_container_width=True):
        with st.spinner("Pengusul menyusun usulan..."):
            ok, hasil = run_usulan(st.session_state.diagnosis)
        if ok:
            st.session_state.usulan = hasil
            st.session_state.stage = "usulan"
            st.toast("Usulan berhasil dibuat!", icon="✅")
            st.rerun()
        else:
            st.error(f"Gagal buat usulan: {hasil}")

# === Tahap 3: Usulan siap (GATE 1) ===
elif st.session_state.stage == "usulan":
    st.subheader("Tahap 2 — Usulan Tindakan (GATE #1)")
    st.markdown(st.session_state.usulan)

    st.divider()
    st.warning("⚠️ Periksa usulan di atas sebelum menyetujui. Usulan yang disetujui akan diterjemahkan menjadi aksi nyata.")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Setujui & Buat Rencana Eksekusi", type="primary", use_container_width=True):
            with st.spinner("Eksekutor menyusun payload JSON..."):
                ok, hasil = run_rencana(st.session_state.usulan)
            if ok:
                st.session_state.rencana = read_pending_payload()
                st.session_state.stage = "rencana"
                st.rerun()
            else:
                st.error(f"Gagal buat rencana: {hasil}")
    with col2:
        if st.button("❌ Tolak Usulan", use_container_width=True):
            st.session_state.stage = "idle"
            st.toast("Usulan ditolak. Kembali ke awal.", icon="❌")
            st.rerun()

# === Tahap 4: Rencana siap (GATE 2) ===
elif st.session_state.stage == "rencana":
    st.subheader("Tahap 3 — Rencana Eksekusi (GATE #2)")
    st.markdown("**Payload JSON yang akan dieksekusi:**")
    st.code(st.session_state.rencana, language="json")

    st.warning("⚠️ Payload ini akan mengubah data marketplace. Backup otomatis dibuat sebelum perubahan pertama.")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🚀 Eksekusi Sekarang", type="primary", use_container_width=True):
            with st.spinner("Eksekutor menjalankan tindakan..."):
                ok, hasil = run_eksekusi()
            if ok:
                st.session_state.hasil_eksekusi = hasil
                st.session_state.stage = "selesai"
                st.toast("Eksekusi selesai!", icon="🚀")
                st.rerun()
            else:
                st.error(f"Eksekusi gagal: {hasil}")
    with col2:
        if st.button("❌ Batalkan Eksekusi", use_container_width=True):
            st.session_state.stage = "idle"
            st.toast("Eksekusi dibatalkan.", icon="❌")
            st.rerun()

# === Tahap 5: Selesai ===
elif st.session_state.stage == "selesai":
    st.subheader("Tahap 4 — Hasil Eksekusi")
    st.success("Tindakan telah dieksekusi dan dicatat ke audit log.")
    st.markdown(st.session_state.hasil_eksekusi)

    st.divider()
    st.markdown("### 📊 Data Marketplace Terkini")
    
    try:
        df = pd.read_csv(DATA_PATH)
        
        # Tambahkan kolom "Status" untuk filtering
        df["Status"] = "Normal"
        df.loc[df["stok"] < 10, "Status"] = "🔴 Stok Kritis"
        df.loc[(df["stok"] > 20) & (df["terjual_30d"] < 5), "Status"] = "🟡 Stok Mati"
        
        # Filter interaktif
        filter_status = st.multiselect(
            "Filter berdasarkan status:",
            options=["🔴 Stok Kritis", "🟡 Stok Mati", "Normal"],
            default=["🔴 Stok Kritis", "🟡 Stok Mati", "Normal"]
        )
        
        df_filtered = df[df["Status"].isin(filter_status)]
        st.dataframe(
            df_filtered[["sku", "nama_produk", "stok", "harga_jual", "biaya_iklan_7d", "Status"]],
            use_container_width=True,
            hide_index=True
        )

        # Visualisasi stok
        st.markdown("### 📉 Visualisasi Stok")
        chart_data = df_filtered.set_index("sku")["stok"]
        st.bar_chart(chart_data, color="#ff4b4b")

    except Exception as exc:
        st.warning(f"Gagal memuat CSV: {exc}")

    st.markdown("### 📜 Audit Log")
    try:
        log_df = pd.read_csv(LOG_PATH)
        st.dataframe(log_df, use_container_width=True, hide_index=True)
    except FileNotFoundError:
        st.info("Belum ada tindakan yang tercatat.")
    except Exception as exc:
        st.warning(f"Gagal memuat log: {exc}")

    st.divider()
    if st.button("🔄 Mulai Analisis Baru (Data Saat Ini)", type="primary", use_container_width=True):
        st.session_state.stage = "idle"
        st.rerun()