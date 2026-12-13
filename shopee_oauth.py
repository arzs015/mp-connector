import os
import time
import hmac
import hashlib
import requests
import sqlite3
import threading
from dotenv import load_dotenv
from db_setup import DB_PATH

load_dotenv()

_shopee_refresh_lock = threading.Lock()

def _generate_sign(path: str, partner_id: str, partner_key: str, access_token: str = "", shop_id: str = "") -> tuple:
    timestamp = int(time.time())
    base_string = f"{partner_id}{path}{timestamp}{access_token}{shop_id}"
    sign = hmac.new(partner_key.encode('utf-8'), base_string.encode('utf-8'), hashlib.sha256).hexdigest()
    return timestamp, sign
def _ambil_nama_toko_shopee(partner_id, partner_key, access_token, shop_id) -> str:
    """Mengambil nama toko asli dari endpoint Shopee /api/v2/shop/get_shop_info."""
    try:
        path = "/api/v2/shop/get_shop_info"
        timestamp, sign = _generate_sign(path, partner_id, partner_key, access_token, str(shop_id))
        url = f"https://partner.shopeemobile.com{path}?partner_id={partner_id}&timestamp={timestamp}&access_token={access_token}&shop_id={shop_id}&sign={sign}"
        res = requests.get(url, timeout=10)
        data = res.json()
        if "response" in data:
            return data["response"].get("shop_name", "Shopee Store")
    except Exception:
        pass
    return "Shopee Store"


def get_shopee_auth_url() -> str:
    partner_id = os.getenv("SHOPEE_PARTNER_ID")
    partner_key = os.getenv("SHOPEE_PARTNER_KEY")
    redirect_url = "https://mp-connector-cbzhayemrzmoevwu3egz5v.streamlit.app" 
    path = "/api/v2/shop/auth_partner"
    timestamp, sign = _generate_sign(path, partner_id, partner_key)
    return f"https://partner.shopeemobile.com{path}?partner_id={partner_id}&timestamp={timestamp}&sign={sign}&redirect={redirect_url}"

def proses_oauth_shopee(code: str, shop_id: str) -> tuple[bool, str]:
    partner_id = os.getenv("SHOPEE_PARTNER_ID")
    partner_key = os.getenv("SHOPEE_PARTNER_KEY")
    path = "/api/v2/auth/token/get"
    timestamp, sign = _generate_sign(path, partner_id, partner_key)
    url = f"https://partner.shopeemobile.com{path}?partner_id={partner_id}&timestamp={timestamp}&sign={sign}"
    
    payload = {"code": code, "shop_id": int(shop_id), "partner_id": int(partner_id)}
    
    try:
        res = requests.post(url, json=payload, timeout=15)
        data = res.json()
        if "access_token" not in data:
            return False, f"Gagal: {data.get('error', 'Unknown error')} - {data.get('message', '')}"
            
        access_token = data["access_token"]
        refresh_token = data.get("refresh_token", "")
        expire_in = int(data.get("expire_in", 14400))
        now = int(time.time())
        access_expire_at = now + expire_in
        refresh_expire_at = now + 2592000
        
        actual_shop_id = data.get("shop_id", shop_id) 
        shop_name = _ambil_nama_toko_shopee(partner_id, partner_key, access_token, actual_shop_id)
        
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO toko_terhubung (platform, shop_name, shop_id, access_token, refresh_token, shop_cipher, access_expire_at, refresh_expire_at)
            VALUES ('shopee', ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(platform) DO UPDATE SET
            shop_name=excluded.shop_name,
            shop_id=excluded.shop_id,
            access_token=excluded.access_token,
            refresh_token=excluded.refresh_token,
            shop_cipher=excluded.shop_cipher,
            access_expire_at=excluded.access_expire_at,
            refresh_expire_at=excluded.refresh_expire_at
        """, (shop_name, str(actual_shop_id), access_token, refresh_token, str(actual_shop_id), access_expire_at, refresh_expire_at))
        conn.commit()
        conn.close()
        return True, f"Berhasil terhubung ke {shop_name}!"
    except Exception as e:
        return False, f"Error jaringan: {e}"


def ambil_kredensial_shopee(platform: str = "shopee") -> dict:
    """Mengambil kredensial Shopee dan menyegarkan token otomatis jika hampir kedaluwarsa."""
    with _shopee_refresh_lock:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT * FROM toko_terhubung WHERE platform = ?", (platform,)).fetchone()
        conn.close()
        
        if not row:
            raise RuntimeError("Toko Shopee belum terhubung. Silakan hubungkan melalui pengaturan.")
            
        k = dict(row)
        access_expire_at = k.get("access_expire_at") or 0
        now = int(time.time())
        
        if access_expire_at - now < 1800:
            refresh_token = k.get("refresh_token")
            shop_id = k.get("shop_id") or k.get("shop_cipher")
            partner_id = os.getenv("SHOPEE_PARTNER_ID")
            partner_key = os.getenv("SHOPEE_PARTNER_KEY")
            
            if not refresh_token or not partner_id or not partner_key or not shop_id:
                raise RuntimeError("Token penyegar Shopee tidak ditemukan. Silakan hubungkan ulang toko Shopee Anda.")
                
            path = "/api/v2/auth/access_token/get"
            timestamp, sign = _generate_sign(path, partner_id, partner_key)
            url = f"https://partner.shopeemobile.com{path}?partner_id={partner_id}&timestamp={timestamp}&sign={sign}"
            
            payload = {"refresh_token": refresh_token, "shop_id": int(shop_id), "partner_id": int(partner_id)}
            
            try:
                res = requests.post(url, json=payload, timeout=15)
                data = res.json()
                
                if "access_token" not in data:
                    raise RuntimeError(f"Gagal menyegarkan token Shopee: {data.get('error', 'Token kedaluwarsa')}. Silakan hubungkan ulang toko Shopee.")
                    
                new_access_token = data["access_token"]
                new_refresh_token = data.get("refresh_token", refresh_token)
                expire_in = int(data.get("expire_in", 14400))
                
                new_access_expire_at = int(time.time()) + expire_in
                new_refresh_expire_at = int(time.time()) + 2592000
                
                # Update shop_name juga saat refresh untuk memastikan selalu up-to-date
                shop_name = _ambil_nama_toko_shopee(partner_id, partner_key, new_access_token, shop_id)
                
                conn = sqlite3.connect(DB_PATH)
                conn.execute("""
                    UPDATE toko_terhubung 
                    SET shop_name = ?, access_token = ?, refresh_token = ?, access_expire_at = ?, refresh_expire_at = ?
                    WHERE platform = ?
                """, (shop_name, new_access_token, new_refresh_token, new_access_expire_at, new_refresh_expire_at, platform))
                conn.commit()
                conn.close()
                
                k["access_token"] = new_access_token
                k["refresh_token"] = new_refresh_token
            except Exception as e:
                raise RuntimeError(f"Gagal menyegarkan token Shopee: {e}. Silakan hubungkan ulang toko.")
                
        return k

        return False, f"Error jaringan: {e}"