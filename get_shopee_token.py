import os
import time
import hmac
import hashlib
import requests
from dotenv import load_dotenv

# Muat kredensial dari .env
load_dotenv()

PARTNER_ID = os.getenv("SHOPEE_PARTNER_ID")
PARTNER_KEY = os.getenv("SHOPEE_PARTNER_KEY")

# --- Tempel kode dari Langkah 1 di sini ---
AUTH_CODE = "KODE_OTORISASI_DARI_URL_BROWSER_ANDA" 
SHOP_ID = "SHOP_ID_DARI_URL_BROWSER_ANDA"

# Tentukan host berdasarkan environment
SHOPEE_ENV = os.getenv("SHOPEE_ENV", "production")
if SHOPEE_ENV == "sandbox":
    host = "https://openplatform.sandbox.test-stable.shopee.sg"
else:
    host = "https://partner.shopeemobile.com"

path = "/api/v2/auth/token/get"
timestamp = int(time.time())

# Buat signature
base_string = f"{PARTNER_ID}{path}{timestamp}"
sign = hmac.new(PARTNER_KEY.encode('utf-8'), base_string.encode('utf-8'), hashlib.sha256).hexdigest()

# Susun URL
url = f"{host}{path}?partner_id={PARTNER_ID}&timestamp={timestamp}&sign={sign}"

# Body request
body = {
    "code": AUTH_CODE,
    "shop_id": int(SHOP_ID),
    "partner_id": int(PARTNER_ID)
}

# Panggil API
print("Meminta token...")
response = requests.post(url, json=body)
print("Status Code:", response.status_code)
print("Response:", response.json())

# Jika berhasil, respons akan berisi access_token dan refresh_token