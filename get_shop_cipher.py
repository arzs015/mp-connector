import os
import time
import hmac
import hashlib
import requests
from dotenv import load_dotenv

load_dotenv()

def generate_signature(path, app_secret, query_params):
    # 1. Urutkan parameter berdasarkan abjad (wajib)
    sorted_keys = sorted(query_params.keys())
    
    # 2. Buat base string: app_secret + path + (key1+value1) + (key2+value2) + ...
    base_string = app_secret + path
    for key in sorted_keys:
        if key not in ["sign", "access_token"]:
            base_string += key + str(query_params[key])
    
    # 3. Buat HMAC-SHA256
    sign = hmac.new(
        app_secret.encode('utf-8'),
        base_string.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return sign

def main():
    app_key = os.getenv("TIKTOK_APP_KEY")
    app_secret = os.getenv("TIKTOK_APP_SECRET")
    access_token = os.getenv("TIKTOK_ACCESS_TOKEN")

    if not all([app_key, app_secret, access_token]):
        print("Error: Pastikan TIKTOK_APP_KEY, TIKTOK_APP_SECRET, dan TIKTOK_ACCESS_TOKEN sudah ada di .env")
        return

    path = "/authorization/202309/shops"
    timestamp = str(int(time.time()))

    # Parameter yang wajib ada di query
    query_params = {
        "app_key": app_key,
        "timestamp": timestamp,
        "version": "202309",
        "access_token": access_token,  # Sertakan juga di query (beberapa endpoint butuh ini)
    }

    # Buat signature
    sign = generate_signature(path, app_secret, query_params)
    query_params["sign"] = sign

    url = f"https://open-api.tiktokglobalshop.com{path}"
    
    headers = {
        "content-type": "application/json",
    }

    print("Meminta daftar toko yang terotorisasi...")
    try:
        response = requests.get(url, params=query_params, headers=headers, timeout=15)
        response.raise_for_status()
        data = response.json()

        if data.get("code") == 0:
            shops = data.get("data", {}).get("shops", [])
            if not shops:
                print("Tidak ada toko yang terotorisasi untuk aplikasi ini.")
            else:
                for shop in shops:
                    print("\n--- Detail Toko ---")
                    print(f"Nama Toko   : {shop.get('name')}")
                    print(f"Shop ID     : {shop.get('id')}")
                    print(f"Shop Cipher : {shop.get('cipher')}")
                    print(f"Region      : {shop.get('region')}")
        else:
            print(f"Gagal: {data.get('message')} (Code: {data.get('code')})")
            
    except requests.exceptions.HTTPError as e:
        print(f"HTTP Error: {e}")
        print(f"Response: {e.response.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()