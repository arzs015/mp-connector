"""
services/__init__.py - Backend services for MP-Connector
"""
import sqlite3
import time
from db_setup import DB_PATH

def _get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def daftar_toko() -> dict:
    try:
        platforms_def = [
            ("shopee_jabar", "Shopee Jabar Official"),
            ("shopee_jogja", "Shopee Jogja Store"),
            ("tiktok", "Stroban TikTok Shop")
        ]
        conn = _get_conn()
        rows = conn.execute("SELECT platform, shop_name FROM toko_terhubung").fetchall()
        conn.close()
        
        connected_map = {row["platform"]: row["shop_name"] for row in rows}
        data = []
        for plat, default_name in platforms_def:
            data.append({
                "platform": plat,
                "nama_toko": connected_map.get(plat, default_name),
                "terhubung": plat in connected_map
            })
        return {"ok": True, "data": data, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal daftar toko: {e}"}

def status_koneksi(platform: str) -> dict:
    try:
        conn = _get_conn()
        row = conn.execute(
            "SELECT shop_name, access_expire_at FROM toko_terhubung WHERE platform = ? OR (? = 'shopee' AND platform LIKE 'shopee%')",
            (platform, platform)
        ).fetchone()
        conn.close()
        
        if not row:
            return {"ok": True, "data": {"terhubung": False, "kedaluwarsa_pada": None}, "error": f"Toko {platform} terputus atau belum terhubung."}
            
        exp = row["access_expire_at"]
        exp_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(exp)) if exp else None
        return {"ok": True, "data": {"terhubung": True, "kedaluwarsa_pada": exp_str}, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal status koneksi: {e}"}


def sinkron_produk(platform: str) -> dict:
    try:
        if platform == "tiktok":
            from tools.tiktok_api import sinkron_produk as _sync_tiktok
            ok, msg = _sync_tiktok(hapus_dummy=False)
            if not ok:
                return {"ok": False, "data": None, "error": msg}
        elif platform in ("shopee_jabar", "shopee_jogja", "shopee"):
            from tools.shopee_api import sinkron_produk_shopee as _sync_shopee
            ok, msg = _sync_shopee(platform=platform)
            if not ok:
                return {"ok": False, "data": None, "error": msg}
        else:
            return {"ok": False, "data": None, "error": f"Platform '{platform}' tidak dikenal."}
            
        conn = _get_conn()
        if platform == "tiktok":
            prod_rows = conn.execute("SELECT DISTINCT product_id FROM produk WHERE sumber = 'tiktok'").fetchall()
            sku_rows = conn.execute("SELECT COUNT(*) FROM produk WHERE sumber = 'tiktok'").fetchone()
            jumlah_produk = len(prod_rows)
            jumlah_sku = sku_rows[0] if sku_rows else 0
        else:
            prod_rows = conn.execute("SELECT COUNT(*) FROM produk WHERE sumber = ?", (platform,)).fetchone()
            jumlah_produk = prod_rows[0] if prod_rows else 0
            jumlah_sku = jumlah_produk
        conn.close()
        
        return {"ok": True, "data": {"jumlah_produk": jumlah_produk, "jumlah_sku": jumlah_sku}, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal sinkron produk: {e}"}

def daftar_produk(platform: str = "", cari: str = "", halaman: int = 1) -> dict:
    try:
        limit = 20
        offset = (max(1, halaman) - 1) * limit
        conn = _get_conn()
        
        where_clauses, params = [], []
        if platform:
            if platform.startswith("shopee"):
                where_clauses.append("sumber LIKE ?")
                params.append("shopee%")
            else:
                where_clauses.append("sumber = ?")
                params.append(platform)
        if cari:
            where_clauses.append("(nama_produk LIKE ? OR sku LIKE ?)")
            params.extend([f"%{cari}%", f"%{cari}%"])
            
        where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""
        total = conn.execute(f"SELECT COUNT(*) FROM produk {where_sql}", params).fetchone()[0]
        
        rows = conn.execute(f"SELECT * FROM produk {where_sql} LIMIT ? OFFSET ?", params + [limit, offset]).fetchall()
        conn.close()
        
        items = []
        for r in rows:
            items.append({
                "id": r["product_id"] if "product_id" in r.keys() and r["product_id"] else r["sku"],
                "sku": r["sku"],
                "nama": r["nama_produk"],
                "harga": r["harga_jual"],
                "stok": r["stok"],
                "status": "Aktif" if r["stok"] > 0 else "Habis"
            })
            
        return {"ok": True, "data": {"item": items, "total": total}, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal daftar produk: {e}"}

def ringkasan_omzet(platform: str, periode: str) -> dict:
    try:
        conn = _get_conn()
        rows = conn.execute("SELECT * FROM produk WHERE sumber LIKE ? OR sumber = ?", (f"{platform}%", platform)).fetchall()
        conn.close()
        
        total_omzet = 0
        total_profit = 0
        jumlah_pesanan = 0
        
        for r in rows:
            h_jual = float(r["harga_jual"] or 0)
            h_modal = float(r["harga_modal"] or 0)
            terjual = float(r["terjual_7d"] or 0)
            biaya_iklan = float(r["biaya_iklan_7d"] or 0)
            
            if periode == "hari_ini":
                terjual = terjual / 7.0
            elif periode == "bulan_ini":
                terjual = terjual * 4.3
                
            total_omzet += terjual * h_jual
            total_profit += ((h_jual - h_modal) * terjual) - biaya_iklan
            jumlah_pesanan += int(terjual)
            
        return {
            "ok": True,
            "data": {
                "omzet": max(0, total_omzet),
                "profit": max(0, total_profit),
                "jumlah_pesanan": max(0, jumlah_pesanan)
            },
            "error": None
        }
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal ringkasan omzet: {e}"}
