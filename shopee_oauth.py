import os
import time
import hmac
import hashlib
import requests
import sqlite3
from dotenv import load_dotenv
from db_setup import DB_PATH

load_dotenv()

def _generate_sign(path: str, partner_id: str, partner_key: str, access_token: str = "", shop_id: str = "") -> tuple:
    timestamp = int(time.time())
    base_string = f"{partner_id}{path}{timestamp}{access_token}{shop_id}"
    sign = hmac.new(partner_key.encode('utf-8'), base_string.encode('utf-8'), hashlib.sha256).hexdigest()
    return timestamp, sign

def get_shopee_auth_url() -> str:
    partner_id = os.getenv("SHOPEE_PARTNER_ID")
    partner_key = os.getenv("SHOPEE_PARTNER_KEY")
    
    redirect_url = "https://mp-connector-cbzhayemrzmoevwu3egz5v.streamlit.app" 
    
    path = "/api/v2/shop/auth_partner"
    timestamp, sign = _generate_sign(path, partner_id, partner_key)
    
    url = f"https://partner.shopeemobile.com{path}?partner_id={partner_id}&timestamp={timestamp}&sign={sign}&redirect={redirect_url}"
    return url

def proses_oauth_shopee(code: str, shop_id: str) -> tuple[bool, str]:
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
        
        # TANGKAP SHOP_ID ASLI DARI RESPONS API (Sangat Akurat)
        # Di dalam fungsi proses_oauth_shopee, setelah data = res.json()
if "access_token" not in data:
    return False, f"Gagal: {data.get('error', 'Unknown error')} - {data.get('message', '')}"

access_token = data["access_token"]
actual_shop_id = data.get("shop_id")   # ← Ambil langsung dari respons API

if not actual_shop_id:
    return False, "Gagal: Shopee tidak mengembalikan shop_id. Pastikan otorisasi berhasil."

# Simpan actual_shop_id (bukan parameter shop_id dari URL) ke database
cursor.execute("""
    INSERT INTO toko_terhubung (platform, shop_name, access_token, shop_cipher)
    VALUES ('shopee', ?, ?, ?)
    ON CONFLICT(platform) DO UPDATE SET
    shop_name=excluded.shop_name, access_token=excluded.access_token, shop_cipher=excluded.shop_cipher
""", ("Shopee Store", access_token, str(actual_shop_id)))