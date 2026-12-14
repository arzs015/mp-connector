import unittest
import time
import sqlite3
import os

from db_setup import init_db, DB_PATH
import services

class TestServices(unittest.TestCase):
    def setUp(self):
        init_db()
        conn = sqlite3.connect(DB_PATH)
        conn.execute("DELETE FROM produk")
        conn.execute("DELETE FROM toko_terhubung")
        
        # Masukkan data tiruan toko
        conn.execute(
            "INSERT INTO toko_terhubung (platform, shop_name, access_expire_at) VALUES (?, ?, ?)",
            ("tiktok", "Toko Stroban Mock", int(time.time()) + 3600)
        )
        
        # Masukkan data tiruan produk
        conn.executemany(
            """INSERT INTO produk (sku, nama_produk, kategori, harga_jual, harga_modal, stok, sumber, product_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                ("SKU-TEST-1", "Produk Mock 1", "Fashion", 50000, 25000, 10, "tiktok", "p1"),
                ("SKU-TEST-2", "Produk Mock 2", "Elektronik", 150000, 100000, 0, "tiktok", "p2"),
                ("SKU-TEST-3", "Produk Shopee 1", "Kecantikan", 75000, 40000, 5, "shopee_jabar", "s1"),
            ]
        )
        conn.commit()
        conn.close()

    def test_daftar_toko(self):
        res = services.daftar_toko()
        self.assertIsInstance(res, dict)
        self.assertTrue(res["ok"])
        self.assertIsNone(res["error"])
        data = res["data"]
        self.assertEqual(len(data), 3)
        tiktok_info = next((item for item in data if item["platform"] == "tiktok"), None)
        self.assertIsNotNone(tiktok_info)
        self.assertTrue(tiktok_info["terhubung"])
        self.assertEqual(tiktok_info["nama_toko"], "Toko Stroban Mock")

    def test_status_koneksi(self):
        res_tiktok = services.status_koneksi("tiktok")
        self.assertTrue(res_tiktok["ok"])
        self.assertTrue(res_tiktok["data"]["terhubung"])
        self.assertIsNotNone(res_tiktok["data"]["kedaluwarsa_pada"])

        res_shopee = services.status_koneksi("shopee_jabar")
        self.assertTrue(res_shopee["ok"])
        self.assertFalse(res_shopee["data"]["terhubung"])
        self.assertIsNone(res_shopee["data"]["kedaluwarsa_pada"])

    def test_daftar_produk(self):
        res = services.daftar_produk()
        self.assertTrue(res["ok"])
        self.assertEqual(res["data"]["total"], 3)
        self.assertEqual(len(res["data"]["item"]), 3)

        res_cari = services.daftar_produk(cari="Mock 1")
        self.assertTrue(res_cari["ok"])
        self.assertEqual(res_cari["data"]["total"], 1)
        self.assertEqual(res_cari["data"]["item"][0]["sku"], "SKU-TEST-1")

        res_shopee = services.daftar_produk(platform="shopee_jabar")
        self.assertTrue(res_shopee["ok"])
        self.assertEqual(res_shopee["data"]["total"], 1)
        self.assertEqual(res_shopee["data"]["item"][0]["sku"], "SKU-TEST-3")

if __name__ == "__main__":
    def test_tiktok_sign(self):
        from tools.tiktok_api import _buat_sign
        path = "/product/202502/products/search"
        params = {
            "app_key": "test_app_key",
            "timestamp": 1700000000,
            "shop_cipher": "test_cipher",
            "page_size": 10
        }
        body_str = '{"status":"ALL"}'
        app_secret = "test_secret_123"
        
        sign = _buat_sign(path, params, body_str, app_secret)
        self.assertIsInstance(sign, str)
        self.assertEqual(len(sign), 64) # SHA256 hex length

    unittest.main()


    def test_ambil_kredensial_shopee_refresh(self):
        # Masukkan kredensial Shopee dengan expired di masa lalu (< 30 menit)
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            """INSERT INTO toko_terhubung (platform, shop_name, shop_id, access_token, refresh_token, access_expire_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            ("shopee", "Shopee Store", "12345", "old_access", "old_refresh", int(time.time()) - 100)
        )
        conn.commit()
        conn.close()

        # Mock request refresh token agar tidak memanggil internet sungguhan
        import unittest.mock
        with unittest.mock.patch("shopee_oauth.requests.post") as mock_post:
            mock_resp = unittest.mock.MagicMock()
            mock_resp.json.return_value = {
                "access_token": "new_shopee_access",
                "refresh_token": "new_shopee_refresh",
                "expire_in": 14400,
                "shop_id": 12345
            }
            mock_post.return_value = mock_resp

            from shopee_oauth import ambil_kredensial_shopee
            k = ambil_kredensial_shopee("shopee")
            self.assertEqual(k["access_token"], "new_shopee_access")
            self.assertEqual(k["refresh_token"], "new_shopee_refresh")

    def test_usulkan_ubah_stok(self):
        res = services.usulkan_ubah_stok("SKU-TEST-1", 25, ["tiktok", "shopee_jabar", "invalid_plat"])
        self.assertTrue(res["ok"])
        data = res["data"]
        self.assertEqual(len(data["usulan"]), 1)
        self.assertEqual(data["usulan"][0]["platform"], "tiktok")
        self.assertEqual(data["usulan"][0]["stok_baru"], 25)
        self.assertEqual(len(data["dilewati"]), 2)

    def test_persetujuan_tindakan(self):
        # 1. Usulkan ubah stok
        res_usul = services.usulkan_ubah_stok("SKU-TEST-1", 30, ["tiktok"])
        self.assertTrue(res_usul["ok"])
        tindakan_id = res_usul["data"]["usulan"][0]["tindakan_id"]

        # 2. Daftar tindakan menunggu
        res_daftar = services.daftar_tindakan(status="menunggu")
        self.assertTrue(res_daftar["ok"])
        self.assertEqual(len(res_daftar["data"]), 1)
        self.assertEqual(res_daftar["data"][0]["tindakan_id"], tindakan_id)

        # 3. Setujui tindakan (harus mengembalikan gagal karena belum tersambung, status tetap menunggu)
        res_setuju = services.setujui_tindakan(tindakan_id)
        self.assertTrue(res_setuju["ok"])
        self.assertEqual(res_setuju["data"]["status"], "gagal")
        self.assertEqual(res_setuju["data"]["pesan"], "Pengiriman ke marketplace belum tersambung")

        res_daftar_lagi = services.daftar_tindakan(status="menunggu")
        self.assertEqual(len(res_daftar_lagi["data"]), 1)

        # 4. Tolak tindakan
        res_tolak = services.tolak_tindakan(tindakan_id, alasan="Uji coba penolakan")
        self.assertTrue(res_tolak["ok"])
        self.assertEqual(res_tolak["data"]["status"], "ditolak")

        res_ditolak = services.daftar_tindakan(status="ditolak")
        self.assertEqual(len(res_ditolak["data"]), 1)
        self.assertEqual(res_ditolak["data"][0]["tindakan_id"], tindakan_id)

