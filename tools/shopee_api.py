"""
tools/shopee_api.py
-------------------
Tool untuk berinteraksi dengan Shopee Open Platform API v2.
Menangani pembuatan signature HMAC-SHA256 dan memanggil endpoint produk.
"""

import os
import time
import hmac
import hashlib
import requests
from typing import Dict, List, Optional
from crewai.tools import tool

# Domain berdasarkan environment
DOMAINS = {
    "production": "https://partner.shopeemobile.com",
    "sandbox": "https://partner.test-stable.shopeemobile.com",
}

def _get_base_url() -> str:
    env = os.getenv("SHOPEE_ENV", "production").lower()
    return DOMAINS.get(env, DOMAINS["production"])

def _generate_signature(path: str, partner_id: str, partner_key: str, access_token: str, shop_id: str, timestamp: int) -> str:
    """
    Membuat signature HMAC-SHA256 sesuai standar Shopee API v2.
    Base string = partner_id + path + timestamp + access_token + shop_id
    """
    base_string = f"{partner_id}{path}{timestamp}{access_token}{shop_id}"
    sign = hmac.new(
        partner_key.encode('utf-8'),
        base_string.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return sign

def _call_shopee_api(method: str, path: str, extra_params: Optional[Dict] = None) -> Dict:
    """Fungsi internal untuk memanggil Shopee API dengan parameter umum."""
    partner_id = os.getenv("SHOPEE_PARTNER_ID")
    partner_key = os.getenv("SHOPEE_PARTNER_KEY")
    access_token = os.getenv("SHOPEE_ACCESS_TOKEN")
    shop_id = os.getenv("SHOPEE_SHOP_ID")
    timestamp = int(time.time())

    if not all([partner_id, partner_key, access_token, shop_id]):
        raise ValueError("Kredensial Shopee (Partner ID/Key, Access Token, Shop ID) belum lengkap di .env")

    sign = _generate_signature(path, partner_id, partner_key, access_token, shop_id, timestamp)
    
    # Parameter umum yang wajib ada di setiap request
    common_params = {
        "partner_id": int(partner_id),
        "timestamp": timestamp,
        "access_token": access_token,
        "shop_id": int(shop_id),
        "sign": sign,
    }
    
    if extra_params:
        common_params.update(extra_params)

    url = f"{_get_base_url()}{path}"
    
    if method.upper() == "GET":
        response = requests.get(url, params=common_params, timeout=15)
    else:
        response = requests.post(url, json=common_params, timeout=15)

    response.raise_for_status()
    return response.json()

@tool("Ambil Daftar Produk Shopee")
def get_shopee_items(page_size: int = 50) -> str:
    """
    Mengambil daftar ID produk dari toko Shopee yang terhubung.
    Gunakan tool ini untuk mendapatkan item_id sebelum meminta detail produk.
    """
    try:
        path = "/api/v2/product/get_item_list"
        params = {"offset": 0, "page_size": page_size, "item_status": "NORMAL"}
        data = _call_shopee_api("GET", path, params)
        
        items = data.get("response", {}).get("item", [])
        if not items:
            return "Tidak ada produk yang ditemukan di toko Shopee."
        
        item_ids = [str(item["item_id"]) for item in items]
        return f"Berhasil mengambil {len(item_ids)} produk. Item IDs: {', '.join(item_ids)}"
    except Exception as exc:
        return f"Gagal mengambil daftar produk Shopee: {type(exc).__name__}: {exc}"

@tool("Ambil Detail Produk Shopee")
def get_shopee_item_details(item_ids: str) -> str:
    """
    Mengambil detail lengkap (nama, harga, stok) untuk daftar ID produk.
    Input harus berupa string ID yang dipisahkan koma (contoh: "123,456,789").
    """
    try:
        path = "/api/v2/product/get_item_base_info"
        # Konversi string "123,456" menjadi list integer
        id_list = [int(i.strip()) for i in item_ids.split(",") if i.strip().isdigit()]
        if not id_list:
            return "Format item_ids tidak valid. Harus berupa angka dipisahkan koma."

        # Shopee membatasi maksimal 50 ID per request
        params = {"item_id_list": ",".join(map(str, id_list))}
        data = _call_shopee_api("GET", path, params)
        
        items = data.get("response", {}).get("item_list", [])
        if not items:
            return "Detail produk tidak ditemukan."

        # Rangkum menjadi teks untuk agen
        result_lines = [f"Detail {len(items)} Produk Shopee:"]
        for item in items:
            name = item.get("item_name", "Tanpa Nama")
            price = item.get("price_info", [{}])[0].get("current_price", 0) if item.get("price_info") else 0
            stock = item.get("stock_info_v2", [{}])[0].get("seller_stock", [{}])[0].get("stock", 0) if item.get("stock_info_v2") else 0
            result_lines.append(f"- ID: {item['item_id']} | Nama: {name} | Harga: Rp{price:,} | Stok: {stock}")
        
        return "\n".join(result_lines)
    except Exception as exc:
        return f"Gagal mengambil detail produk Shopee: {type(exc).__name__}: {exc}"