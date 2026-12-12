import os
import time
import hmac
import hashlib
import requests
import sqlite3
from dotenv import load_dotenv, set_key
from db_setup import DB_PATH

load_dotenv()

def _generate_sign(path: str, partner_id: str, partner_key: str, access_token: str = "", shop_id: str = "") -> tuple:
    """Membuat signature HMAC-SHA256 wajib untuk Shopee API."""
    timestamp = int(time.time())
    base_string = f"{partner_id}{path}{timestamp}{access_token}{shop_id}"
    sign = hmac.new(partner_key.encode('utf-8'), base_string.encode('utf-8'), hashlib.sha256).hexdigest()
    return timestamp, sign

def get_shopee_auth_url() -> str:
    """Membuat URL otorisasi untuk login ke toko Shopee."""
    partner_id = os.getenv("SHOPEE_PARTNER_ID")
    partner_key = os.getenv("SHOPEE_PARTNER_KEY")
    
    # URL Redirect harus sama dengan yang didaftarkan di Shopee Console
    redirect_url = "https://mp-connector-cbzhayemrzmoevwu3egz5v.streamlit.app" 
    
    path = "/api/v2/shop/auth_partner"
    timestamp, sign = _generate_sign(path, partner_id, partner_key)
    
    url = f"https://partner.shopeemobile.com{path}?partner_id={partner_id}&timestamp={timestamp}&sign={sign}&redirect={redirect_url}"
    return url

def proses_oauth_shopee(code: str, shop_id: str) -> tuple[bool, str]:
    """Menukar code dari Shopee menjadi access_token dan menyimpannya ke DB."""
    partner_id = os.getenv("SHOPEE_PARTNER_ID")
    partner_key = os.getenv("SHOPEE_PARTNER_KEY")
    
    path = "/api/v2/auth/token/get"
    timestamp, sign = _generate_sign(path, partner_id, partner_key)
    
    url = f"https://partner.shopeemobile.com{path}?partner_id={partner_id}&timestamp={timestamp}&sign={sign}"
    
    payload = {
        "code": code,
        "shop_id": int(shop_id),
        "partner_id": int(partner_id)
    }
    
    try:
        res = requests.post(url, json=payload, timeout=15)
        data = res.json()
        
        if "access_token" not in data:
            return False, f"Gagal: {data.get('error', 'Unknown error')} - {data.get('message', '')}"
            
        access_token = data["access_token"]
        refresh_token = data["refresh_token"]
        
        # Ambil nama toko (opsional, butuh request tambahan, sementara kita hardcode saja)
        shop_name = "Shopee Store" 
        
        # Simpan ke Database
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO toko_terhubung (platform, shop_name, access_token, shop_cipher)
            VALUES ('shopee', ?, ?, ?)
            ON CONFLICT(platform) DO UPDATE SET
            shop_name=excluded.shop_name, access_token=excluded.access_token, shop_cipher=excluded.shop_cipher
        """, (shop_name, access_token, refresh_token)) # refresh_token disimpan di kolom shop_cipher sementara
        conn.commit()
        conn.close()
        
        return True, "Berhasil terhubung ke Shopee!"
    except Exception as e:
        return False, f"Error jaringan: {e}"