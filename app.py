"""
app.py (Fase 12 - OAuth fix, sidebar toko, sinkron produk TikTok)
"""
import os
import streamlit as st
import pandas as pd
import sqlite3
import re

# Muat .env dari folder yang sama dengan app.py (untuk jalan di komputer sendiri)
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# Jembatan Secrets Streamlit Cloud
try:
    for key, value in st.secrets.items():
        if isinstance(value, (str, int, float, bool)):
            os.environ[key] = str(value).strip()
        else:  # Secrets ditulis di dalam bagian [nama_bagian]
            for k2, v2 in dict(value).items():
                os.environ[k2] = str(v2).strip()
except Exception as e:
    # "No secrets found" itu normal saat jalan lokal; selain itu biasanya format TOML salah
    if "No secrets found" not in str(e):
        print(f"[Secrets] tidak terbaca: {type(e).__name__}: {e}")

from db_setup import init_db, DB_PATH
from oauth_helper import proses_oauth_tiktok, ambil_toko_terhubung, hapus_toko_terhubung
from crew_runner import run_diagnosis, run_usulan, run_rencana, run_eksekusi, get_llm_terakhir

# Inisialisasi Database + migrasi kolom (aman untuk DB lama)
init_db()

st.set_page_config(page_title="MP-Connector", page_icon="🛒", layout="wide", initial_sidebar_state="expanded")

# ==========================================
# 1. HANDLER OAUTH (Menangkap Redirect dari TikTok)
# ==========================================
query_params = st.query_params
if "code" in query_params:
    auth_code = query_params["code"]
    with st.spinner("Menghubungkan ke TikTok Shop... Mohon tunggu."):
        sukses, pesan = proses_oauth_tiktok(auth_code)

    # Bersihkan URL agar kode (sekali pakai) tidak diproses ulang
    st.query_params.clear()

    if sukses:
        st.session_state["pesan_login"] = ("success", f"🎉 {pesan}")
        st.rerun()
    else:
        st.error(f"❌ {pesan}")

# ==========================================
# 2. CEK STATUS KONEKSI TOKO
# ==========================================
toko_aktif = ambil_toko_terhubung("tiktok")

if not toko_aktif:
    # --- HALAMAN LOGIN (Jika belum terhubung) ---
    st.title("🛒 Selamat Datang di MP-Connector")
    st.subheader("Hubungkan toko Anda untuk mulai menganalisis.")
    
    st.info("Aplikasi ini membutuhkan akses baca ke data produk Anda. Pilih platform toko Anda:")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 🎵 TikTok Shop")
        st.write("Hubungkan toko TikTok Anda.")
        # Link TikTok
        service_id = os.getenv("TIKTOK_SERVICE_ID", "ISI_SERVICE_ID_DISINI")
        redirect_uri = "https://mp-connector-cbzhayemrzmoevwu3egz5v.streamlit.app"
        auth_url_tiktok = f"https://services.tiktokshop.com/open/authorize?service_id={service_id}&redirect_uri={redirect_uri}"
        st.markdown(f'<a href="{auth_url_tiktok}" target="_blank"><button style="background-color:#ff0050; color:white; padding:10px 20px; border:none; border-radius:5px; width:100%;">Hubungkan TikTok</button></a>', unsafe_allow_html=True)

    with col2:
        st.markdown("### 🛍️ Shopee")
        st.write("Hubungkan toko Shopee Anda.")
        from shopee_oauth import get_shopee_auth_url
        auth_url_shopee = get_shopee_auth_url()
        st.markdown(f'<a href="{auth_url_shopee}" target="_blank"><button style="background-color:#ee4d2d; color:white; padding:10px 20px; border:none; border-radius:5px; width:100%;">Hubungkan Shopee</button></a>', unsafe_allow_html=True)
    
    st.divider()
    st.write("**Sudah melakukan otorisasi di tab baru?**")
    st.write("Jika browser Anda tidak otomatis kembali ke sini, salin URL yang ada di address bar browser Anda, lalu tempel di bawah ini:")
    
    url_manual = st.text_input("Tempel URL Redirect (yang ada ?code=... dan shop_id=...):", type="password")
    if st.button("Proses Otorisasi"):
        if "code=" in url_manual:
            code_val = url_manual.split("code=")[1].split("&")[0]
            shop_id_val = url_manual.split("shop_id=")[1].split("&")[0] if "shop_id=" in url_manual else ""
            
            if "shopee" in auth_url_shopee or shop_id_val: # Asumsi dari Shopee
                from shopee_oauth import proses_oauth_shopee
                with st.spinner("Menukar kode Shopee..."):
                    ok, msg = proses_oauth_shopee(code_val, shop_id_val)
                    if ok: st.success(msg); st.rerun()
                    else: st.error(msg)
            else:
                from oauth_helper import proses_oauth_tiktok
                with st.spinner("Menukar kode TikTok..."):
                    ok, msg = proses_oauth_tiktok(code_val)
                    if ok: st.success(msg); st.rerun()
                    else: st.error(msg)
        else:
            st.error("URL tidak valid. Pastikan ada ?code=...")
            
    st.stop() BELUM TERHUBUNG

# ==========================================
# 3. DASHBOARD UTAMA (Jika toko sudah terhubung)
# ==========================================
nama_toko, access_token, shop_cipher = toko_aktif
nama_toko = nama_toko or "Toko TikTok"   # cadangan jika nama toko kosong di DB

# Pesan sekali tampil setelah login berhasil
if "pesan_login" in st.session_state:
    jenis, teks = st.session_state.pop("pesan_login")
    getattr(st, jenis)(teks)

# --- Sinkron otomatis: jika tabel produk kosong / masih berisi data contoh ---
def _perlu_sinkron():
    c = sqlite3.connect(DB_PATH)
    n_contoh = c.execute("SELECT COUNT(*) FROM produk WHERE sumber IS NULL").fetchone()[0]
    n_total = c.execute("SELECT COUNT(*) FROM produk").fetchone()[0]
    c.close()
    return n_contoh > 0 or n_total == 0

if _perlu_sinkron() and not st.session_state.get("auto_sync_dicoba"):
    st.session_state["auto_sync_dicoba"] = True   # hanya dicoba sekali per sesi
    from tools.tiktok_api import sinkron_produk
    with st.spinner("Mengambil produk asli dari TikTok Shop..."):
        try:
            hasil_sync = sinkron_produk()
            st.session_state["pesan_sync"] = (
                "success",
                f"✅ {hasil_sync['produk']} produk / {hasil_sync['sku']} SKU tersinkron.",
            )
        except Exception as e:
            st.session_state["pesan_sync"] = ("error", f"❌ Sinkron gagal: {e}")
    st.rerun()

with st.sidebar:
    st.title("MP-Connector")
    st.success(f"✅ Terhubung ke:\n\n**{nama_toko}**")

    # --- Sinkronisasi produk asli dari TikTok ---
    if st.button("📥 Sinkron Produk dari TikTok", type="primary", use_container_width=True):
        from tools.tiktok_api import sinkron_produk
        with st.spinner("Mengambil produk dari TikTok Shop..."):
            try:
                hasil_sync = sinkron_produk()
                st.session_state["pesan_sync"] = (
                    "success",
                    f"✅ {hasil_sync['produk']} produk / {hasil_sync['sku']} SKU tersinkron.",
                )
            except Exception as e:
                st.session_state["pesan_sync"] = ("error", f"❌ Sinkron gagal: {e}")
        st.rerun()

    if "pesan_sync" in st.session_state:
        jenis, teks = st.session_state["pesan_sync"]
        getattr(st, jenis)(teks)

    st.caption(f"🤖 Model AI terakhir dipakai: {get_llm_terakhir()}")

    st.divider()

    # --- Putuskan toko -> kembali ke halaman login ---
    if st.button("🚪 Putuskan Toko / Kembali ke Login", use_container_width=True):
        hapus_toko_terhubung("tiktok")
        st.session_state.clear()
        st.rerun()

    # --- Reset data produk & memori (TIDAK menghapus koneksi toko) ---
    with st.expander("⚠️ Zona berbahaya"):
        if st.button("🗑️ Kosongkan data produk & memori agen", use_container_width=True):
            conn = sqlite3.connect(DB_PATH)
            conn.execute("DELETE FROM produk")
            conn.execute("DELETE FROM riwayat_tindakan")
            conn.commit()
            conn.close()
            for k in ("stage", "diagnosis", "usulan", "payload_rencana", "hasil_eksekusi", "pesan_sync"):
                st.session_state.pop(k, None)
            st.rerun()

st.title("🛒 Dashboard Analisis")
st.markdown(f"Agen AI terhubung dengan **{nama_toko}** — dengan persetujuan manusia di setiap langkah.")

# --- METRIK ATAS ---
try:
    conn = sqlite3.connect(DB_PATH)
    df_awal = pd.read_sql_query("SELECT * FROM produk", conn)
    conn.close()

    if df_awal.empty:
        st.info("Tabel produk masih kosong. Klik **📥 Sinkron Produk dari TikTok** di sidebar.")
    else:
        if df_awal["sumber"].isna().any():
            st.warning("⚠️ Data yang tampil masih DATA CONTOH, bukan data toko asli. "
                       "Lihat pesan di sidebar; jika sinkron gagal, salin pesan error-nya.")
        total_omzet = (df_awal["terjual_7d"] * df_awal["harga_jual"]).sum()
        total_profit = ((df_awal["harga_jual"] - df_awal["harga_modal"]) * df_awal["terjual_7d"] - df_awal["biaya_iklan_7d"]).sum()
        sku_kritis = len(df_awal[df_awal["stok"] < 10])
        sku_mati = len(df_awal[(df_awal["stok"] > 20) & (df_awal["terjual_30d"] < 5)])

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Omzet (7 Hari)", f"Rp {total_omzet:,.0f}".replace(",", "."))
        col2.metric("Total Profit (7 Hari)", f"Rp {total_profit:,.0f}".replace(",", "."))
        col3.metric("SKU Stok Kritis (<10)", sku_kritis, delta="-Bahaya" if sku_kritis > 0 else "Aman", delta_color="inverse")
        col4.metric("SKU Stok Mati (>20)", sku_mati, delta="-Rugi" if sku_mati > 0 else "Aman", delta_color="inverse")
        if (df_awal["terjual_7d"] == 0).all():
            st.caption("ℹ️ Omzet/profit masih 0 karena data penjualan, modal & iklan belum disinkronkan dari TikTok.")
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
    elif st.session_state.stage == "usulan":
    st.subheader("Tahap 2 — Usulan (GATE #1)")
    
    # --- FUNGSI UNTUK MEMISAHKAN USULAN BERDASARKAN ANGKA ---
    def parse_usulan(teks):
        # Mencari pola "1.", "2.", dll di awal baris
        pattern = r'(?m)^\s*\d+\.\s+.*'
        matches = list(re.finditer(pattern, teks))
        if not matches:
            return [teks] # Jika gagal di-parse, kembalikan utuh
        
        usulan_list = []
        for i in range(len(matches)):
            start = matches[i].start()
            end = matches[i+1].start() if i+1 < len(matches) else len(teks)
            usulan_list.append(teks[start:end].strip())
        return usulan_list

    daftar_usulan = parse_usulan(st.session_state.usulan)
    
    # Tampilkan setiap usulan dengan Checkbox
    usulan_terpilih = []
    for idx, usulan_teks in enumerate(daftar_usulan):
        # Ambil 1 baris pertama untuk dijadikan judul checkbox (biar ringkas)
        judul_singkat = usulan_teks.split('\n')[0] 
        
        # Tampilkan Checkbox (default tercentang)
        if st.checkbox(judul_singkat, value=True, key=f"cek_{idx}"):
            usulan_terpilih.append(usulan_teks)
        
        # Tampilkan detail usulan di bawah checkbox
        st.info(usulan_teks)

    st.divider()
    st.warning("⚠️ Hanya usulan yang dicentang yang akan diproses ke tahap Rencana Eksekusi.")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Setujui yang Dicentang & Buat Rencana", type="primary", use_container_width=True):
            if not usulan_terpilih:
                st.error("Pilih minimal satu usulan untuk dilanjutkan.")
            else:
                # Gabungkan usulan yang dicentang saja menjadi satu teks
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
        if st.button("❌ Tolak Semua Usulan", use_container_width=True):
            st.session_state.stage = "idle"
            st.rerun()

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
