import os
from dotenv import load_dotenv
load_dotenv()

from tools.shopee_api import get_shopee_items, get_shopee_item_details

print("--- Mengambil Daftar Produk ---")
hasil_list = get_shopee_items.run({})
print(hasil_list)

# Jika berhasil, coba ambil detail dari 1 ID (ambil ID pertama dari string hasil)
# Misal hasil: "Berhasil mengambil 2 produk. Item IDs: 123, 456"
if "Item IDs:" in hasil_list:
    ids = hasil_list.split("Item IDs:")[1].strip()
    first_id = ids.split(",")[0].strip()
    print(f"\n--- Mengambil Detail untuk ID: {first_id} ---")
    hasil_detail = get_shopee_item_details.run({"item_ids": first_id})
    print(hasil_detail)