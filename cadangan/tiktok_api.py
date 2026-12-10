"""
tools/tiktok_api.py (Perbaikan)
-------------------------------
Tool untuk berinteraksi dengan TikTok Shop API (versi 202502).
"""
import os
import time
import hmac
import hashlib
import requests
from typing import Dict, Optional
from crewai.tools import tool
from dotenv import load_dotenv

load_dotenv()

def _generate_signature(path: str, app_secret: str, query_params: Dict[str, str], body: str = "") -> str:
    # Urutkan parameter berdasarkan abjad
    sorted_keys = sorted(query_params.keys())
    base_string = app_secret + path
    for key in sorted_keys:
        if key not in ["sign", "access_token"]:
            base_string += key + str(query_params[key])
    base_string += body
    return hmac.new(app_secret.encode('utf-8'), base_string.encode('utf-8'), hashlib.sha256).hexdigest()

def _call_tiktok_api(path: str, method: str = "GET", extra_params: Optional[Dict] = None, body: Optional[Dict] = None) -> Dict:
    app_key = os.getenv("TIKTOK_APP_KEY")
    app_secret = os.getenv("TIKTOK_APP_SECRET")
    access_token = os.getenv("TIKTOK_ACCESS_TOKEN")
    shop_cipher = os.getenv("TIKTOK_SHOP_CIPHER")
    timestamp = str(int(time.time()))

    if not all([app_key, app_secret, access_token, shop_cipher]):
        raise ValueError("Kredensial TikTok (App Key/Secret, Token, Shop Cipher) belum lengkap di .env")

    query_params = {
        "app_key": app_key,
        "timestamp": timestamp,
        "shop_cipher": shop_cipher,
        "access_token": access_token,
        "version": "202309", # Versi parameter umum
    }
    if extra_params:
        query_params.update(extra_params)

    # Buat signature (body dalam bentuk string JSON)
    body_str = "" if body is None else str(body).replace("'", '"')
    sign = _generate_signature(path, app_secret, query_params, body_str)
    query_params["sign"] = sign

    headers = {
        "content-type": "application/json",
        "x-tts-access-token": access_token, # Beberapa endpoint butuh ini di header
    }

    url = f"https://open-api.tiktokglobalshop.com{path}"

    if method.upper() == "GET":
        response = requests.get(url, params=query_params, headers=headers, timeout=15)
    else:
        response = requests.post(url, params=query_params, json=body, headers=headers, timeout=15)

    response.raise_for_status()
    return response.json()

@tool("Ambil Daftar Produk TikTok")
def get_tiktok_products(page_size: int = 10) -> str:
    """
    Mengambil daftar produk dari toko TikTok Shop.
    Menggunakan endpoint /product/202502/products/search dengan metode POST.
    """
    try:
        path = "/product/202502/products/search"
        body = {"page_size": page_size}
        
        data = _call_tiktok_api(path, method="POST", body=body)
        
        if data.get("code") != 0:
            return f"Error dari TikTok: {data.get('message')} (Code: {data.get('code')})"
            
        products = data.get("data", {}).get("products", [])
        if not products:
            return "Tidak ada produk yang ditemukan."

        result_lines = [f"Ditemukan {len(products)} Produk:"]
        for item in products:
            name = item.get("title", "Tanpa Nama")
            result_lines.append(f"- ID: {item.get('id')} | Nama: {name}")
        return "\n".join(result_lines)
    except Exception as exc:
        return f"Gagal mengambil produk TikTok: {type(exc).__name__}: {exc}"