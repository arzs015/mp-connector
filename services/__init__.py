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
            is_connected = plat in connected_map or (plat.startswith("shopee") and any(r["platform"].startswith("shopee") for r in rows))
            if plat.startswith("shopee") and not is_connected:
                # Cek juga jika ada platform 'shopee' umum di db
                if any(r["platform"] == "shopee" for r in rows):
                    is_connected = True
            
            # Ambil nama toko dari row shopee jika ada
            shop_name = default_name
            if plat in connected_map:
                shop_name = connected_map[plat]
            elif plat.startswith("shopee"):
                for r in rows:
                    if r["platform"].startswith("shopee"):
                        shop_name = r["shop_name"]
                        break

            data.append({
                "platform": plat,
                "nama_toko": shop_name,
                "terhubung": is_connected
            })
        return {"ok": True, "data": data, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal daftar toko: {e}"}

def status_koneksi(platform: str) -> dict:
    try:
        conn = _get_conn()
        row = conn.execute(
            "SELECT shop_name, access_expire_at FROM toko_terhubung WHERE platform = ? OR (? LIKE 'shopee%' AND platform LIKE 'shopee%') OR (? = 'shopee' AND platform LIKE 'shopee%')",
            (platform, platform, platform)
        ).fetchone()
        conn.close()
        
        if not row:
            return {"ok": True, "data": {"terhubung": False, \"kedaluwarsa_pada\": None}, \"error\": f\"Toko {platform} terputus atau belum terhubung.\"}
            
        exp = row["access_expire_at"]
        exp_str = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(exp)) if exp else None
        return {"ok": True, "data": {"terhubung": True, "kedaluwarsa_pada": exp_str}, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, \"error\": f\"Gagal status koneksi: {e}\"}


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
            if platform in ("shopee_jabar", "shopee_jogja", "tiktok"):
                where_clauses.append("sumber = ?")
                params.append(platform)
            elif platform.startswith("shopee"):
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

def usulkan_ubah_stok(sku: str, stok_baru: int, platforms: list) -> dict:
    """Membuat usulan perubahan stok untuk satu atau beberapa platform."""
    try:
        if stok_baru < 0:
            return {"ok": False, "data": None, "error": "Stok baru harus berupa bilangan bulat >= 0."}
        
        conn = _get_conn()
        # Cek apakah SKU ada di database
        prod = conn.execute("SELECT * FROM produk WHERE sku = ?", (sku,)).fetchone()
        if not prod:
            conn.close()
            return {"ok": False, "data": None, "error": f"SKU {sku} tidak ditemukan."}
            
        stok_lama = prod["stok"] if "stok" in prod.keys() else 0
        
        usulan_list = []
        dilewati_list = []
        
        valid_platforms = {"shopee_jabar", "shopee_jogja", "tiktok"}
        
        for plat in platforms:
            if plat not in valid_platforms:
                dilewati_list.append({"platform": plat, "alasan": f"Platform '{plat}' tidak dikenal."})
                continue
                
            # Periksa apakah platform ini memiliki produk dengan SKU tersebut atau sumber yang cocok
            # Sesuai aturan: Platform yang tidak punya SKU itu masuk ke dilewati dengan alasannya
            # Kita cek apakah ada produk dengan sumber terkait atau semua produk bisa diubah kalau ada di database.
            # Mari pastikan: jika platform shopee_jabar / shopee_jogja, cek apakah ada row produk dengan sumber tersebut atau shopee
            matched_prod = conn.execute(
                "SELECT * FROM produk WHERE sku = ? AND (sumber = ? OR (? LIKE 'shopee%' AND sumber LIKE 'shopee%'))",
                (sku, plat, plat)
            ).fetchone()
            
            if not matched_prod:
                dilewati_list.append({"platform": plat, "alasan": f"SKU {sku} tidak ditemukan di platform {plat}."})
                continue
                
            # Masukkan ke riwayat_tindakan dengan status 'menunggu'
            # Di tabel riwayat_tindakan, kolom yang ada: id, waktu, sku, jenis, nilai_lama, nilai_baru
            # Kita perlu memastikan tabel riwayat_tindakan mendukung status, platform, ringkasan, dll. Atau kita buat/migrasikan tabelnya.
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO riwayat_tindakan (sku, jenis, nilai_lama, nilai_baru, platform, status, ringkasan) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (sku, "ubah_stok", str(stok_lama), str(stok_baru), plat, "menunggu", f"Ubah stok SKU {sku} menjadi {stok_baru}")
            )
            tindakan_id = cursor.lastrowid
            conn.commit()
            
            usulan_list.append({
                "platform": plat,
                "tindakan_id": tindakan_id,
                "stok_lama": stok_lama,
                "stok_baru": stok_baru
            })
            
        conn.close()
        return {
            "ok": True,
            "data": {
                "usulan": usulan_list,
                "dilewati": dilewati_list
            },
            "error": None
        }
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal usulkan ubah stok: {e}"}

def daftar_tindakan(status: str = "menunggu") -> dict:
    """Mengambil daftar tindakan berdasarkan status."""
    try:
        conn = _get_conn()
        rows = conn.execute(
            "SELECT * FROM riwayat_tindakan WHERE status = ? ORDER BY id DESC",
            (status,)
        ).fetchall()
        conn.close()
        
        data = []
        for r in rows:
            data.append({
                "tindakan_id": r["id"],
                "jenis": r["jenis"] if "jenis" in r.keys() else "ubah_stok",
                "platform": r["platform"] if "platform" in r.keys() and r["platform"] else "tiktok",
                "ringkasan": r["ringkasan"] if "ringkasan" in r.keys() and r["ringkasan"] else f"Ubah SKU {r['sku']}",
                "dibuat_pada": r["waktu"] if "waktu" in r.keys() else "",
                "status": r["status"] if "status" in r.keys() else "menunggu"
            })
            
        return {"ok": True, "data": data, "error": None}
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal daftar tindakan: {e}"}

def setujui_tindakan(tindakan_id: int) -> dict:
    """Menyetujui tindakan. Karena pengiriman belum tersambung, kembalikan status gagal."""
    try:
        conn = _get_conn()
        row = conn.execute("SELECT * FROM riwayat_tindakan WHERE id = ?", (tindakan_id,)).fetchone()
        if not row:
            conn.close()
            return {"ok": False, "data": None, "error": f"Tindakan ID {tindakan_id} tidak ditemukan."}
            
        # Sesuai instruksi: "setujui_tindakan JANGAN pura-pura sukses. Kembalikan status: 'gagal' dengan pesan Indonesia 'Pengiriman ke marketplace belum tersambung', dan status usulan tetap menunggu."
        conn.close()
        return {
            "ok": True,
            "data": {
                "status": "gagal",
                "pesan": "Pengiriman ke marketplace belum tersambung"
            },
            "error": None
        }
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal menyetujui tindakan: {e}"}

def tolak_tindakan(tindakan_id: int, alasan: str = "") -> dict:
    """Menolak tindakan dan mengubah status menjadi ditolak."""
    try:
        conn = _get_conn()
        cursor = conn.cursor()
        cursor.execute("UPDATE riwayat_tindakan SET status = ? WHERE id = ?", ("ditolak", tindakan_id))
        conn.commit()
        conn.close()
        return {
            "ok": True,
            "data": {
                "status": "ditolak"
            },
            "error": None
        }
    except Exception as e:
        return {"ok": False, "data": None, "error": f"Gagal menolak tindakan: {e}"}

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

