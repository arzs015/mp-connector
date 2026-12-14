"""
tools/tiktok_api.py (Mandiri - Tanpa oauth_helper)
"""
import os
import json
import time
import hmac
import hashlib
import sqlite3
import requests
from crewai.tools import tool
from db_setup import DB_PATH

PRODUK_VERSI = "202502"
PATH_CARI_PRODUK = f"/product/{PRODUK_VERSI}/products/search"
OPEN_API = "https://open-api.tiktokglobalshop.com"

import threading

_tiktok_refresh_lock = threading.Lock()

def _get_kredensial():
    """Ambil kredensial lengkap dari database, dan segarkan otomatis jika hampir kedaluwarsa dengan thread lock."""
    with _tiktok_refresh_lock:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM toko_terhubung WHERE platform = 'tiktok'").fetchone()
        conn.close()
        
        if not row:
            return None
            
        k = dict(row)
        access_expire_at = k.get("access_expire_at") or 0
        now = int(time.time())
        
        # Jika token akan kedaluwarsa dalam 5 menit (300 detik)
        if access_expire_at and k.get("refresh_token") and access_expire_at - now < 300:
            app_key = os.getenv("TIKTOK_APP_KEY")
            app_secret = os.getenv("TIKTOK_APP_SECRET")
            if app_secret:
                app_secret = app_secret.strip()
                
            token_url = "https://auth.tiktok-shops.com/api/v2/token/refresh"
            params = {
                "app_key": app_key,
                "app_secret": app_secret,
                "refresh_token": k["refresh_token"],
                "grant_type": "refresh_token"
            }
            try:
                res = requests.get(token_url, params=params, timeout=30)
                r = res.json()
                if r.get("code") == 0:
                    d = r.get("data", {})
                    new_access = d.get("access_token")
                    new_refresh = d.get("refresh_token", k["refresh_token"])
                    access_exp = int(time.time()) + int(d.get("access_token_expire_in", 86400))
                    refresh_exp = int(time.time()) + int(d.get("refresh_token_expire_in", 2592000))
                    
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute("""
                        UPDATE toko_terhubung
                        SET access_token = ?, refresh_token = ?, access_expire_at = ?, refresh_expire_at = ?, updated_at = datetime('now')
                        WHERE platform = 'tiktok'
                    """, (new_access, new_refresh, access_exp, refresh_exp))
                    conn.commit()
                    conn.close()
                    
                    k["access_token"] = new_access
                    k["refresh_token"] = new_refresh
                    k["access_expire_at"] = access_exp
                    k["refresh_expire_at"] = refresh_exp
            except Exception:
                pass
                
        return k


def _buat_sign(path: str, params: dict, body_str: str, app_secret: str) -> str:
    """Membuat signature HMAC-SHA256 untuk TikTok API."""
    if app_secret:
        app_secret = app_secret.strip()
    sorted_keys = sorted(params.keys())
    base_string = app_secret + path
    for key in sorted_keys:
        if key not in ["sign", "access_token"]:
            base_string += key + str(params[key])
    base_string += body_str
    return hmac.new(app_secret.encode('utf-8'), base_string.encode('utf-8'), hashlib.sha256).hexdigest()

def sinkron_toko_tiktok() -> tuple[bool, str]:
    """
    Fungsi baca-saja (read-only / sync) yang memanggil GET /authorization/202309/shops.
    Mengambil: name, id, cipher, code (atau region).
    Menyimpan ke tabel toko_terhubung (name sebagai nama_toko, cipher sebagai shop_cipher) dengan upsert.
    Mencetak/melaporkan hanya nama toko dan region.
    """
    try:
        k = _get_kredensial()
        if not k or not k.get("access_token"):
            return False, "Token akses TikTok tidak ditemukan."
            
        app_key = os.getenv("TIKTOK_APP_KEY")
        app_secret = os.getenv("TIKTOK_APP_SECRET")
        if app_secret:
            app_secret = app_secret.strip()
            
        path = "/authorization/202309/shops"
        timestamp = int(time.time())
        params = {
            "app_key": app_key,
            "timestamp": timestamp,
        }
        params["sign"] = _buat_sign(path, params, "", app_secret)
        
        headers = {
            "x-tts-access-token": k["access_token"],
            "Content-Type": "application/json"
        }
        
        r = requests.get(OPEN_API + path, params=params, headers=headers, timeout=30)
        data = r.json()
        
        if data.get("code") != 0:
            return False, f"TikTok API shops error -> code {data.get('code')}: {data.get('message')}"
            
        shops_list = (data.get("data") or {}).get("shops", [])
        if not shops_list:
            return False, "Tidak ada toko yang terotorisasi di akun TikTok ini."
            
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        laporan = []
        for shop in shops_list:
            shop_name = shop.get("name") or shop.get("shop_name") or "Toko TikTok"
            shop_id = shop.get("id") or shop.get("shop_id")
            shop_cipher = shop.get("cipher")
            region = shop.get("region") or shop.get("country") or "ID"
            
            # Upsert ke toko_terhubung
            cursor.execute("""
                INSERT INTO toko_terhubung
                    (platform, shop_name, shop_id, shop_cipher, updated_at)
                VALUES ('tiktok', ?, ?, ?, datetime('now'))
                ON CONFLICT(platform) DO UPDATE SET
                    shop_name=excluded.shop_name,
                    shop_id=excluded.shop_id,
                    shop_cipher=excluded.shop_cipher,
                    updated_at=excluded.updated_at
            """, (shop_name, str(shop_id) if shop_id else None, shop_cipher))
            
            laporan.append(f"Toko: {shop_name} | Region: {region}")
            
        conn.commit()
        conn.close()
        
        return True, " | ".join(laporan)
    except Exception as e:
        return False, f"Gagal sinkron toko TikTok: {e}"


def _post(path: str, query: dict, body: dict) -> dict:
    k = _get_kredensial()
    if not k:
        raise RuntimeError("Toko TikTok belum terhubung.")
        
    app_key = os.getenv("TIKTOK_APP_KEY")
    app_secret = os.getenv("TIKTOK_APP_SECRET")
    
    params = {
        "app_key": app_key,
        "timestamp": int(time.time()),
        "shop_cipher": k["shop_cipher"],
        **query,
    }
    body_str = json.dumps(body, separators=(",", ":"))
    params["sign"] = _buat_sign(path, params, body_str, app_secret)

    r = requests.post(
        OPEN_API + path, params=params, data=body_str, timeout=30,
        headers={"x-tts-access-token": k["access_token"], "Content-Type": "application/json"},
    )
    data = r.json()
    if data.get("code") != 0:
        raise RuntimeError(f"TikTok API -> code {data.get('code')}: {data.get('message')}")
    return data.get("data") or {}

def ambil_semua_produk() -> list:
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

def sinkron_produk(hapus_dummy: bool = True) -> tuple[bool, str]:
    """Tarik produk dari TikTok -> upsert ke tabel produk."""
    try:
        produk = ambil_semua_produk()
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        n_sku = 0

        conn = sqlite3.connect(DB_PATH)
        try:
            if hapus_dummy:
                conn.execute("DELETE FROM produk WHERE sumber IS NULL")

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

        return True, f"Berhasil menyinkronkan {len(produk)} produk ({n_sku} SKU) dari TikTok."
    except Exception as e:
        return False, f"Gagal Sinkron TikTok: {e}"

@tool("Ambil Daftar Produk TikTok")
def get_tiktok_products(page_size: int = 10) -> str:
    """Mengambil daftar produk langsung dari toko TikTok Shop."""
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