"""
tools/tiktok_api.py (Gabungan)
------------------------------
1. Tool CrewAI  : get_tiktok_products  (agen bisa melihat produk langsung dari TikTok)
2. Fungsi biasa : sinkron_produk()     (dipanggil tombol sidebar di app.py -> isi tabel `produk`)

Kredensial (token & shop_cipher) diambil dari DATABASE lewat oauth_helper,
BUKAN dari .env, dan token diperbarui otomatis.
"""
import os
import json
import time
import sqlite3
import requests
from crewai.tools import tool

from db_setup import DB_PATH
from oauth_helper import OPEN_API, buat_sign, ambil_kredensial

# Jika TikTok menjawab "version not supported", ganti ke "202312".
PRODUK_VERSI = "202502"
PATH_CARI_PRODUK = f"/product/{PRODUK_VERSI}/products/search"


def _post(path: str, query: dict, body: dict) -> dict:
    k = ambil_kredensial("tiktok")
    params = {
        "app_key": os.getenv("TIKTOK_APP_KEY"),
        "timestamp": int(time.time()),
        "shop_cipher": k["shop_cipher"],
        **query,
    }
    # Body harus PERSIS sama antara yang ditandatangani dan yang dikirim
    body_str = json.dumps(body, separators=(",", ":"))
    params["sign"] = buat_sign(path, params, body_str)

    r = requests.post(
        OPEN_API + path, params=params, data=body_str, timeout=30,
        headers={"x-tts-access-token": k["access_token"], "Content-Type": "application/json"},
    )
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"TikTok API {path} -> code {data.get('code')}: {data.get('message')}")
    return data.get("data") or {}


def ambil_semua_produk() -> list:
    """Ambil semua produk (semua status) dengan pagination."""
    hasil, page_token = [], None
    while True:
        query = {"page_size": 50}
        if page_token:
            query["page_token"] = page_token
        data = _post(PATH_CARI_PRODUK, query, {"status": "ALL"})
        hasil.extend(data.get("products", []))
        page_token = data.get("next_page_token")
        if not page_token:
            break
    return hasil


def sinkron_produk(hapus_dummy: bool = True) -> dict:
    """Tarik produk dari TikTok -> upsert ke tabel produk. Return ringkasan."""
    produk = ambil_semua_produk()
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    n_sku = 0

    conn = sqlite3.connect(DB_PATH)
    try:
        if hapus_dummy:
            conn.execute("DELETE FROM produk WHERE sumber IS NULL")  # baris lama/dummy

        for p in produk:
            for s in (p.get("skus") or []):
                sku = s.get("seller_sku") or s.get("id")
                if not sku:
                    continue
                harga = float((s.get("price") or {}).get("sale_price") or 0)
                stok = sum(int(i.get("quantity", 0)) for i in (s.get("inventory") or []))
                conn.execute("""
                    INSERT INTO produk
                        (sku, nama_produk, kategori, harga_jual, harga_modal, stok,
                         terjual_7d, terjual_30d, biaya_iklan_7d, klik_7d, konversi_7d, rating,
                         product_id, sumber, diperbarui)
                    VALUES (?, ?, '-', ?, 0, ?, 0, 0, 0, 0, 0, 0, ?, 'tiktok', ?)
                    ON CONFLICT(sku) DO UPDATE SET
                        nama_produk=excluded.nama_produk,
                        harga_jual=excluded.harga_jual,
                        stok=excluded.stok,
                        product_id=excluded.product_id,
                        sumber='tiktok',
                        diperbarui=excluded.diperbarui
                """, (str(sku), p.get("title"), int(harga), stok, p.get("id"), now))
                n_sku += 1
        conn.commit()
    finally:
        conn.close()

    return {"produk": len(produk), "sku": n_sku, "waktu": now}


@tool("Ambil Daftar Produk TikTok")
def get_tiktok_products(page_size: int = 10) -> str:
    """
    Mengambil daftar produk langsung dari toko TikTok Shop (nama, SKU, harga, stok).
    Hanya membaca, tidak mengubah database.
    """
    try:
        page_size = max(1, min(int(page_size), 100))
        data = _post(PATH_CARI_PRODUK, {"page_size": page_size}, {"status": "ALL"})
        products = data.get("products", [])
        if not products:
            return "Tidak ada produk yang ditemukan."

        baris = [f"Ditemukan {len(products)} produk:"]
        for p in products:
            for s in (p.get("skus") or [{}]):
                harga = (s.get("price") or {}).get("sale_price", "-")
                stok = sum(int(i.get("quantity", 0)) for i in (s.get("inventory") or []))
                baris.append(
                    f"- {p.get('title', 'Tanpa Nama')} | SKU: {s.get('seller_sku') or s.get('id')} "
                    f"| Harga: {harga} | Stok: {stok}"
                )
        return "\n".join(baris)
    except Exception as exc:
        return f"Gagal mengambil produk TikTok: {type(exc).__name__}: {exc}"
