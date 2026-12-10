import os
import requests
from dotenv import load_dotenv, set_key

load_dotenv()

def proses_tiktok_token(auth_code):
    app_key = os.getenv("TIKTOK_APP_KEY")
    app_secret = os.getenv("TIKTOK_APP_SECRET")

    print(f"🔄 Menukar kode {auth_code[:10]}... menjadi token...")

    # 1. Dapatkan Access Token
    token_url = "https://auth.tiktok-shops.com/api/v2/token/get"
    token_params = {
        "app_key": app_key,
        "app_secret": app_secret,
        "auth_code": auth_code,
        "grant_type": "authorized_code"
    }
    
    res = requests.get(token_url, params=token_params, timeout=15)
    data = res.json()

    if data.get("code") != 0:
        print(f"❌ Gagal mendapatkan token: {data.get('message')}")
        return

    access_token = data["data"]["access_token"]
    print(f"✅ Access Token didapat: {access_token[:15]}...")

    # 2. Dapatkan Shop Cipher
    print("🔄 Mengambil Shop Cipher...")
    shop_url = "https://open-api.tiktokglobalshop.com/authorization/202309/shops"
    
    # Coba kirim token di header DAN query parameter untuk berjaga-jaga
    headers = {
        "x-tts-access-token": access_token,
        "content-type": "application/json"
    }
    query = {
        "app_key": app_key,
        "access_token": access_token,
        "timestamp": str(int(res.headers.get("date", "0"))) # Tidak terlalu penting untuk auth
    }
    
    shop_res = requests.get(shop_url, headers=headers, timeout=15)
    shop_data = shop_res.json()

    # --- LIHAT ERROR ASLINYA DI SINI ---
    if shop_data.get("code") != 0:
        print(f"❌ Gagal mendapatkan Shop Cipher.")
        print(f"Pesan Error : {shop_data.get('message')}")
        print(f"Kode Error  : {shop_data.get('code')}")
        print(f"Detail      : {shop_data}")
        return

    shops = shop_data.get("data", {}).get("shops", [])
    if not shops:
        print("❌ Token valid, tapi TikTok mengembalikan daftar toko KOSONG.")
        print("Kemungkinan: Izin 'Shop Info' belum dicentang di Partner Center, atau toko belum terotorisasi.")
        return

    shop_cipher = shops[0].get("cipher")
    print(f"✅ Shop Cipher didapat: {shop_cipher}")

    # 3. Simpan ke .env
    set_key(".env", "TIKTOK_ACCESS_TOKEN", access_token)
    set_key(".env", "TIKTOK_SHOP_CIPHER", shop_cipher)
    print("🎉 SUKSES! Access Token dan Shop Cipher tersimpan ke .env")

# ==========================================
# TEMPEL URL DARI BROWSER ANDA DI BAWAH INI:
# ==========================================
url_browser = "https://mp-connector-cbzhayemrzmoevwu3egz5v.streamlit.app/?app_key=6m4tvit0bu734&code=ROW_Eg2wgwAAAADHsDq5nFBTkHGPNn6oTpcScGrLJXF3zTTcCTQpHChEQiM_lw-D75xrcgrHGLM3MfIGmCoOIbJBod_zOKY12TwBHWcpMfsi6WUJkRTkRjliI2DA3smjdDbO5aA5FkMj9QcbkKu2iEqIBe2Xwkq1getrDPt3ksJ5sestMw-6u9HV7Ix85T3AO826XA05LF4wTWIq7mHmF2nZ4ls_R99NaD1o&locale=id-ID&shop_region=ID"

if "code=" in url_browser:
    kode_otentikasi = url_browser.split("code=")[1].split("&")[0]
    proses_tiktok_token(kode_otentikasi)
else:
    print("❌ Kode otorisasi tidak ditemukan.")