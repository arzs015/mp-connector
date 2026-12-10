import os
import requests
import sqlite3
from db_setup import DB_PATH
from dotenv import load_dotenv

load_dotenv()

def proses_oauth_tiktok(auth_code: str) -> bool:
    """Menukar code dengan token dan menyimpannya ke database."""
    app_key = os.getenv("TIKTOK_APP_KEY")
    app_secret = os.getenv("TIKTOK_APP_SECRET")

    # 1. Tukar kode jadi Access Token
    token_url = "https://auth.tiktok-shops.com/api/v2/token/get"
    token_params = {
        "app_key": app_key,
        "app_secret": app_secret,
        "auth_code": auth_code,
        "grant_type": "authorized_code" # Gunakan authorized_code untuk penukaran awal
    }
    
    res = requests.get(token_url, params=token_params)
    data = res.json()

    if data.get("code") != 0:
        print(f"Gagal dapet token: {data.get('message')}")
        return False

    access_token = data["data"]["access_token"]

    # 2. Ambil Shop Cipher
    shop_url = "https://open-api.tiktokglobalshop.com/authorization/202309/shops"
    shop_res = requests.get(shop_url, headers={"x-tts-access-token": access_token})
    shop_data = shop_res.json()

    if shop_data.get("code") != 0 or not shop_data.get("data", {}).get("shops"):
        print(f"Gagal dapet shop: {shop_data.get('message')}")
        return False

    shop = shop_data["data"]["shops"][0]
    shop_name = shop.get("name")
    shop_cipher = shop.get("cipher")

    # 3. Simpan ke Database
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO toko_terhubung (platform, shop_name, access_token, shop_cipher)
        VALUES ('tiktok', ?, ?, ?)
        ON CONFLICT(platform) DO UPDATE SET
        shop_name=excluded.shop_name, access_token=excluded.access_token, shop_cipher=excluded.shop_cipher
    """, (shop_name, access_token, shop_cipher))
    conn.commit()
    conn.close()
    
    return True

def ambil_toko_terhubung(platform: str):
    """Mengecek apakah toko sudah terhubung di database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT shop_name, access_token, shop_cipher FROM toko_terhubung WHERE platform = ?", (platform,))
    row = cursor.fetchone()
    conn.close()
    return row # Mengembalikan (shop_name, access_token, shop_cipher) atau None