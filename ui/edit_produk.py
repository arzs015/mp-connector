"""
ui/edit_produk.py - Halaman Persetujuan & Usulan Tindakan menggunakan services/ backend.
"""
import streamlit as st
from services import daftar_toko, daftar_tindakan, setujui_tindakan, tolak_tindakan, usulkan_ubah_stok

def render():
    st.title("🛡️ Persetujuan Tindakan & Ubah Stok (GATE)")
    st.write("Semua aksi perubahan data ke marketplace wajib melalui persetujuan (GATE) manusia.")

    tab_persetujuan, tab_edit = st.tabs(["📝 Daftar Tindakan (GATE)", "✍️ Usulkan Ubah Stok"])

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

    with tab_edit:
        st.subheader("Usulkan Perubahan Stok SKU")
        sku_input = st.text_input("SKU Produk:", value="SKU-001")
        stok_baru_input = st.number_input("Stok Baru:", min_value=0, value=25, step=1)

        res_toko = daftar_toko()
        toko_list = res_toko["data"] if res_toko["ok"] else []
        all_platforms = [t["platform"] for t in toko_list]

        selected_platforms = st.multiselect("Pilih Platform Target:", all_platforms, default=all_platforms)

        if st.button("Kirim Usulan Ubah Stok", type="primary"):
            if not selected_platforms:
                st.error("Pilih minimal satu platform target.")
            else:
                res_usul = usulkan_ubah_stok(sku_input, int(stok_baru_input), selected_platforms)
                if res_usul["ok"]:
                    d = res_usul["data"]
                    st.success(f"Berhasil membuat {len(d['usulan'])} usulan tindakan.")
                    for item in d["usulan"]:
                        st.info(f"Platform: {item['platform']}, Tindakan ID: {item['tindakan_id']}, Stok: {item['stok_lama']} ➡️ {item['stok_baru']}")
                    for item in d["dilewati"]:
                        st.warning(f"Dilewati ({item['platform']}): {item['alasan']}")
                else:
                    st.error(f"Gagal usulkan ubah stok: {res_usul['error']}")
