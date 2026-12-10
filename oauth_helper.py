"""
oauth_helper.py
---------------
OAuth TikTok Shop: tukar code -> token, simpan toko, refresh token otomatis,
putuskan toko, dan helper tanda tangan (sign) untuk semua request Open API.
"""
import os
import time
import hmac
import hashlib
import sqlite3
import requests
from dotenv import load_dotenv
from db_setup import DB_PATH

load_dotenv()

AUTH_URL = "https://auth.tiktok-shops.com/api/v2/token"
OPEN_API = "https://open-api.tiktokglobalshop.com"


# ---------------------------------------------------------------
# Tanda tangan (sign) Open API
# ---------------------------------------------------------------
def buat_sign(path: str, params: dict, body: str = "") -> str:
    """HMAC-SHA256: secret + path + (param terurut key+value) + body + secret."""
    secret = os.getenv("TIKTOK_APP_SECRET", "")
    items = {k: str(v) for k, v in params.items() if k not in ("sign", "access_token")}
    base = path + "".join(f"{k}{items[k]}" for k in sorted(items))
    base = f"{secret}{base}{body}{secret}"
    return hmac.new(secret.encode(), base.encode(), hashlib.sha256).hexdigest()


# ---------------------------------------------------------------
# Simpan / baca toko
# ---------------------------------------------------------------
def _simpan_toko(platform, shop_name, shop_id, access_token, refresh_token,
                 shop_cipher, access_expire_at, refresh_expire_at):
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        INSERT INTO toko_terhubung
            (platform, shop_name, shop_id, access_token, refresh_token, shop_cipher,
             access_expire_at, refresh_expire_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(platform) DO UPDATE SET
            shop_name=excluded.shop_name, shop_id=excluded.shop_id,
            access_token=excluded.access_token, refresh_token=excluded.refresh_token,
            shop_cipher=excluded.shop_cipher,
            access_expire_at=excluded.access_expire_at,
            refresh_expire_at=excluded.refresh_expire_at,
            updated_at=CURRENT_TIMESTAMP
    """, (platform, shop_name, shop_id, access_token, refresh_token, shop_cipher,
          access_expire_at, refresh_expire_at))
    conn.commit()
    conn.close()


def proses_oauth_tiktok(auth_code: str):
    """Tukar code -> token -> ambil toko -> simpan. Return (ok: bool, pesan: str)."""
    app_key = os.getenv("TIKTOK_APP_KEY")
    app_secret = os.getenv("TIKTOK_APP_SECRET")
    if not app_key or not app_secret:
        return False, "TIKTOK_APP_KEY / TIKTOK_APP_SECRET belum diisi di .env atau Secrets."

    # 1. Tukar kode jadi access token
    try:
        res = requests.get(f"{AUTH_URL}/get", timeout=30, params={
            "app_key": app_key, "app_secret": app_secret,
            "auth_code": auth_code, "grant_type": "authorized_code",
        })
        data = res.json()
    except Exception as e:
        return False, f"Gagal menghubungi server token TikTok: {e}"

    if data.get("code") != 0:
        return False, f"Gagal dapat token: {data.get('message')} (code {data.get('code')})"

    d = data["data"]
    access_token = d["access_token"]
    refresh_token = d.get("refresh_token")
    access_exp = d.get("access_token_expire_in")
    refresh_exp = d.get("refresh_token_expire_in")

    # 2. Ambil daftar toko (butuh sign)
    path = "/authorization/202309/shops"
    params = {"app_key": app_key, "timestamp": int(time.time())}
    params["sign"] = buat_sign(path, params)
    try:
        shop_res = requests.get(OPEN_API + path, params=params, timeout=30, headers={
            "x-tts-access-token": access_token, "Content-Type": "application/json",
        })
        shop_data = shop_res.json()
    except Exception as e:
        return False, f"Gagal mengambil daftar toko: {e}"

    shops = (shop_data.get("data") or {}).get("shops")
    if shop_data.get("code") != 0 or not shops:
        return False, f"Gagal dapat toko: {shop_data.get('message')} (code {shop_data.get('code')})"

    shop = shops[0]
    shop_name = shop.get("name") or shop.get("shop_name") or "Toko TikTok"
    _simpan_toko("tiktok", shop_name, shop.get("id"), access_token, refresh_token,
                 shop.get("cipher"), access_exp, refresh_exp)
    return True, f"Terhubung ke {shop_name}"


def ambil_toko_terhubung(platform: str):
    """Return (shop_name, access_token, shop_cipher) atau None."""
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT shop_name, access_token, shop_cipher FROM toko_terhubung WHERE platform = ?",
        (platform,),
    ).fetchone()
    conn.close()
    return row


def hapus_toko_terhubung(platform: str):
    """Putuskan toko (hapus token lokal) -> aplikasi kembali ke halaman login."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM toko_terhubung WHERE platform = ?", (platform,))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------
# Refresh token otomatis
# ---------------------------------------------------------------
def ambil_kredensial(platform: str = "tiktok") -> dict:
    """Ambil kredensial lengkap; refresh access token otomatis jika hampir habis."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM toko_terhubung WHERE platform = ?", (platform,)).fetchone()
    conn.close()
    if not row:
        raise RuntimeError("Toko belum terhubung. Hubungkan toko lewat halaman login.")
    k = dict(row)

    exp = k.get("access_expire_at")
    if exp and k.get("refresh_token") and exp - time.time() < 300:
        r = requests.get(f"{AUTH_URL}/refresh", timeout=30, params={
            "app_key": os.getenv("TIKTOK_APP_KEY"),
            "app_secret": os.getenv("TIKTOK_APP_SECRET"),
            "refresh_token": k["refresh_token"],
            "grant_type": "refresh_token",
        }).json()
        if r.get("code") != 0:
            raise RuntimeError(
                f"Refresh token gagal: {r.get('message')}. Silakan putuskan & hubungkan ulang toko."
            )
        d = r["data"]
        _simpan_toko(platform, k["shop_name"], k.get("shop_id"), d["access_token"],
                     d.get("refresh_token", k["refresh_token"]), k["shop_cipher"],
                     d.get("access_token_expire_in"), d.get("refresh_token_expire_in"))
        k.update(access_token=d["access_token"])
    return k
