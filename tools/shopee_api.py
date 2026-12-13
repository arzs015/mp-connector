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

def sinkron_produk_shopee(platform: str = "shopee_jabar") -> tuple[bool, str]:
    partner_id = os.getenv("SHOPEE_PARTNER_ID")
    partner_key = os.getenv("SHOPEE_PARTNER_KEY")
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT access_token, shop_cipher FROM toko_terhubung WHERE platform = 'shopee'")
    row = cursor.fetchone()
    
    if not row:
        conn.close()
        return False, "Toko Shopee belum terhubung."
    
    access_token = row[0]
    shop_id = int(row[1]) if str(row[1]).isdigit() else row[1]
    
    try:
        path1 = "/api/v2/product/get_item_list"
        timestamp1, sign1 = _generate_sign(path1, partner_id, partner_key, access_token, str(shop_id))
        url1 = f"https://partner.shopeemobile.com{path1}?partner_id={partner_id}&timestamp={timestamp1}&access_token={access_token}&shop_id={shop_id}&sign={sign1}&offset=0&page_size=50&item_status=NORMAL"
        
        res1 = requests.get(url1, timeout=15)
        data1 = res1.json()
        
        if "response" not in data1:
            conn.close()
            return False, f"Gagal Shopee: {data1.get('error', 'Error')} - {data1.get('message', '')}"
            
        items = data1["response"].get("item", [])
        if not items:
            conn.close()
            return False, "Tidak ada produk yang ditemukan di Shopee."

        item_ids = [str(item["item_id"]) for item in items]
        item_ids_str = ",".join(item_ids)

        path2 = "/api/v2/product/get_item_base_info"
        timestamp2, sign2 = _generate_sign(path2, partner_id, partner_key, access_token, str(shop_id))
        url2 = f"https://partner.shopeemobile.com{path2}?partner_id={partner_id}&timestamp={timestamp2}&access_token={access_token}&shop_id={shop_id}&sign={sign2}&item_id_list={item_ids_str}"

        res2 = requests.get(url2, timeout=15)
        data2 = res2.json()

        if "response" not in data2:
             conn.close()
             return False, f"Gagal detail Shopee: {data2.get('error', 'Error')}"

        items_detail = data2["response"].get("item_list", [])
        if not items_detail:
            conn.close()
            return False, "Gagal: Detail produk kosong dari Shopee."

        # Jangan hapus data toko lain (hapus hanya data untuk sumber platform ini)
        cursor.execute("DELETE FROM produk WHERE sumber = ?", (platform,))
        conn.commit()
        
        count = 0
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        for item in items_detail:
            item_id = str(item.get("item_id", ""))
            nama = item.get("item_name", f"Produk Shopee {item_id}")
            
            harga_raw = item.get("price_info", [{}])[0].get("current_price", 0) if item.get("price_info") else 0
            harga_jual = float(harga_raw) / 100000.0 if harga_raw > 0 else 0
            
            stok_raw = item.get("stock_info_v2", {}).get("seller_stock", [{}])[0].get("stock", 0) if item.get("stock_info_v2") else 0
            stok = int(stok_raw) if stok_raw else 0

            cursor.execute("""
                INSERT INTO produk (
                    sku, nama_produk, kategori, harga_jual, harga_modal, stok, 
                    terjual_7d, terjual_30d, biaya_iklan_7d, klik_7d, konversi_7d, rating, 
                    sumber, diperbarui, product_id
                ) VALUES (?, ?, '-', ?, 0, ?, 0, 0, 0, 0, 0, 0, ?, ?, ?)
                ON CONFLICT(sku) DO UPDATE SET
                    nama_produk=excluded.nama_produk,
                    harga_jual=excluded.harga_jual,
                    stok=excluded.stok,
                    sumber=excluded.sumber,
                    diperbarui=excluded.diperbarui,
                    product_id=excluded.product_id
            """, (item_id, nama, harga_jual, stok, platform, now, item_id))
            count += 1
            
        conn.commit()
        conn.close()
        return True, f"Berhasil menyinkronkan {count} produk dari Shopee ({platform})."
        
    except Exception as e:
        conn.close()
        return False, f"Error sistem Shopee: {e}"
