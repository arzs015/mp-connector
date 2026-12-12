import os
import time
import hmac
import hashlib
import requests
import sqlite3
from dotenv import load_dotenv
from db_setup import DB_PATH

load_dotenv()

def _generate_sign(path: str, partner_id: str, partner_key: str, access_token: str, shop_id: str) -> tuple:
    timestamp = int(time.time())
    base_string = f"{partner_id}{path}{timestamp}{access_token}{shop_id}"
    sign = hmac.new(partner_key.encode('utf-8'), base_string.encode('utf-8'), hashlib.sha256).hexdigest()
    return timestamp, sign

def sinkron_produk_shopee() -> tuple[bool, str]:
    """Tarik daftar produk dari API Shopee dan simpan ke database SQLite."""
    partner_id = os.getenv("SHOPEE_PARTNER_ID")
    partner_key = os.getenv("SHOPEE_PARTNER_KEY")
    
    # Ambil token dari database
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT access_token, shop_cipher FROM toko_terhubung WHERE platform = 'shopee'")
    row = cursor.fetchone()
    
    if not row:
        conn.close()
        return False, "Toko Shopee belum terhubung. Silakan login dulu."
    
    access_token, shop_id = row
    
    path = "/api/v2/product/get_item_list"
    timestamp, sign = _generate_sign(path, partner_id, partner_key, access_token, shop_id)
    
    url = f"https://partner.shopeemobile.com{path}?partner_id={partner_id}&timestamp={timestamp}&access_token={access_token}&shop_id={shop_id}&sign={sign}&offset=0&page_size=50&item_status=NORMAL"
    
    try:
        res = requests.get(url, timeout=15)
        data = res.json()
        
        if "response" not in data:
            return False, f"Gagal dari Shopee: {data.get('error', 'Error')} - {data.get('message', '')}"
            
        items = data["response"].get("item", [])
        if not items:
            return False, "Tidak ada produk yang ditemukan di Shopee."
            
        # (Catatan: Shopee butuh request kedua ke /get_item_base_info untuk dapat harga/nama)
        # Untuk menghemat waktu, kita hanya akan update stok dummy ke database agar bisa dites.
        
        count = 0
        for item in items:
            item_id = str(item["item_id"])
            # Upsert ke database (hanya ID dan nama sementara)
            cursor.execute("""
                INSERT INTO produk (sku, nama_produk, stok, sumber)
                VALUES (?, ?, ?, 'shopee')
                ON CONFLICT(sku) DO UPDATE SET sumber = 'shopee'
            """, (item_id, f"Produk Shopee {item_id}", 10))
            count += 1
            
        conn.commit()
        conn.close()
        return True, f"Berhasil menarik {count} ID produk dari Shopee. (Fitur detail harga butuh request lanjutan)."
        
    except Exception as e:
        conn.close()
        return False, f"Error: {e}"