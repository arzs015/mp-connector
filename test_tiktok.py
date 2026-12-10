from dotenv import load_dotenv
load_dotenv()
from tools.tiktok_api import get_tiktok_products

print("--- Mengambil Produk TikTok ---")
hasil = get_tiktok_products.run({})
print(hasil)