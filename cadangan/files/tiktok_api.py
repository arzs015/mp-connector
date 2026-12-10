"""
tools/tiktok_api.py
-------------------
Memanggil TikTok Shop Open API dan menyinkronkan produk asli ke tabel `produk`.

Kolom yang diisi dari TikTok : sku, nama_produk, harga_jual, stok, product_id
Kolom yang TIDAK disentuh    : harga_modal, terjual_7d/30d, biaya_iklan_7d, klik, konversi, rating
(kolom itu tidak ada di endpoint produk; isi manual / dari endpoint lain nanti)
"""
import json
import time
import sqlite3
import requests

from db_setup import DB_PATH
from oauth_helper import OPEN_API, buat_sign, ambil_kredensial


def _post(path: str, query: dict, body: dict):
    k = ambil_kredensial("tiktok")
    params = {"app_key": __import__("os").getenv("TIKTOK_APP_KEY"),
              "timestamp": int(time.time()),
              "shop_cipher": k["shop_cipher"], **query}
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
        data = _post("/product/202312/products/search", query, {"status": "ALL"})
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
            # baris lama/dummy (sumber NULL) diganti data asli
            conn.execute("DELETE FROM produk WHERE sumber IS NULL")

        for p in produk:
            skus = p.get("skus") or []
            for s in skus:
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
