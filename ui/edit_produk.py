"""
ui/edit_produk.py - Halaman Edit/Buat Produk & Persetujuan (GATE)
"""
import streamlit as st
from ui.mock_data import daftar_toko, daftar_tindakan, setujui_tindakan, tolak_tindakan, usulkan_edit_produk, usulkan_produk_baru

def render():
    st.title("🛡️ Persetujuan Tindakan & Edit Produk (GATE)")
    st.write("Semua aksi perubahan data ke marketplace wajib melalui persetujuan (GATE) manusia.")

    tab_persetujuan, tab_edit_buat = st.tabs(["📝 Daftar Tindakan (GATE)", "✍️ Usulkan Perubahan / Produk Baru"])

    with tab_persetujuan:
        st.subheader("Daftar Tindakan Menunggu Persetujuan")
        res_tindakan = daftar_tindakan(status="menunggu")
        if not res_tindakan["ok"]:
            st.error(f"Gagal memuat tindakan: {res_tindakan['error']}")
            return

        tindakan_list = res_tindakan["data"]
        if not tindakan_list:
            st.info("Tidak ada tindakan yang menunggu persetujuan saat ini.")
        else:
            for t in tindakan_list:
                with st.expander(f"[{t['platform'].upper()}] {t['jenis']} — ID: {t['tindakan_id']} ({t['dibuat_pada']})"):
                    st.write(f"**Ringkasan:** {t['ringkasan']}")
                    st.write(f"**Status:** `{t['status']}`")

                    col1, col2 = st.columns(2)
                    with col1:
                        if st.button("✅ Setujui & Kirim", key=f"btn_setuju_{t['tindakan_id']}", type="primary"):
                            res_aksi = setujui_tindakan(t['tindakan_id'])
                            if res_aksi["ok"]:
                                st.success(res_aksi["data"]["pesan"])
                                st.rerun()
                            else:
                                st.error("Gagal menyetujui tindakan.")
                    with col2:
                        if st.button("❌ Tolak Tindakan", key=f"btn_tolak_{t['tindakan_id']}"):
                            res_tolak = tolak_tindakan(t['tindakan_id'], alasan="Ditolak oleh pengguna via UI")
                            if res_tolak["ok"]:
                                st.warning("Tindakan berhasil ditolak.")
                                st.rerun()

    with tab_edit_buat:
        st.subheader("Usulkan Perubahan Harga/Stok atau Produk Baru")
        pilihan_aksi = st.radio("Pilih Jenis Usulan:", ["Usulkan Edit Produk", "Usulkan Produk Baru"])

        res_toko = daftar_toko()
        toko_list = res_toko["data"] if res_toko["ok"] else []
        platform_options = {t["nama_toko"]: t["platform"] for t in toko_list}

        if pilihan_aksi == "Usulkan Edit Produk":
            produk_id = st.number_input("ID Produk:", min_value=1, value=1, step=1)
            harga_baru = st.number_input("Harga Baru (Rp):", min_value=0, value=130000, step=1000)
            stok_baru = st.number_input("Stok Baru:", min_value=0, value=50, step=1)

            if st.button("Kirim Usulan Edit", type="primary"):
                perubahan = {"harga": harga_baru, "stok": stok_baru}
                res_usul = usulkan_edit_produk(produk_id, perubahan)
                if res_usul["ok"]:
                    st.success(f"Usulan berhasil disimpan dengan ID: {res_usul['data']['tindakan_id']}. Silakan setujui di tab Daftar Tindakan.")
                else:
                    st.error("Gagal mengirim usulan.")
        else:
            pilihan_nama_toko = st.selectbox("Toko Platform:", list(platform_options.keys()) if platform_options else ["shopee_jabar"])
            plat_target = platform_options.get(pilihan_nama_toko, "shopee_jabar")
            nama_produk = st.text_input("Nama Produk Baru:", value="Produk Baru Contoh")
            harga_produk = st.number_input("Harga (Rp):", min_value=0, value=100000, step=1000)
            stok_produk = st.number_input("Stok Awal:", min_value=0, value=10, step=1)

            if st.button("Kirim Usulan Produk Baru", type="primary"):
                data_baru = {"nama": nama_produk, "harga": harga_produk, "stok": stok_produk}
                res_usul = usulkan_produk_baru(plat_target, data_baru)
                if res_usul["ok"]:
                    st.success(f"Usulan produk baru berhasil disimpan dengan ID: {res_usul['data']['tindakan_id']}.")
                else:
                    st.error("Gagal mengirim usulan produk baru.")
