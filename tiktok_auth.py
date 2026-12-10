import os
import requests
from dotenv import load_dotenv, set_key

load_dotenv()

def exchange_code_for_token_and_cipher(auth_code: str):
    """
    Menukar auth_code dengan access_token, lalu mengambil shop_cipher,
    dan menyimpannya ke .env.
    """
    app_key = os.getenv("TIKTOK_APP_KEY")
    app_secret = os.getenv("TIKTOK_APP_SECRET")

    if not app_key or not app_secret:
        return "Error: TIKTOK_APP_KEY atau TIKTOK_APP_SECRET belum ada di .env"

    # 1. Tukar auth_code dengan access_token
    token_url = "https://open-api.tiktokglobalshop.com/api/v2/token/get"
    token_params = {
        "app_key": app_key,
        "app_secret": app_secret,
        "auth_code": auth_code,
        "grant_type": "authorized_code"
    }
    token_response = requests.get(token_url, params=token_params)
    token_data = token_response.json()

    if token_data.get("code") != 0:
        return f"Gagal mendapatkan token: {token_data.get('message')}"

    access_token = token_data.get("data", {}).get("access_token")

    # 2. Dapatkan shop_cipher menggunakan access_token
    shop_url = "https://open-api.tiktokglobalshop.com/authorization/202309/shops"
    shop_headers = {"x-tts-access-token": access_token}
    shop_response = requests.get(shop_url, headers=shop_headers)
    shop_data = shop_response.json()

    if shop_data.get("code") != 0:
        return f"Gagal mendapatkan daftar toko: {shop_data.get('message')}"

    shops = shop_data.get("data", {}).get("shops", [])
    if not shops:
        return "Tidak ada toko yang terotorisasi."

    shop_cipher = shops[0].get("cipher")

    # 3. Simpan ke .env secara otomatis
    env_path = ".env"
    set_key(env_path, "TIKTOK_ACCESS_TOKEN", access_token)
    set_key(env_path, "TIKTOK_SHOP_CIPHER", shop_cipher)
    
    return f"SUKSES! Token dan Cipher tersimpan otomatis."