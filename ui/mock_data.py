"""
ui/mock_data.py - Data tiruan sesuai kontrak docs/API.md untuk frontend sebelum backend siap.
"""

def daftar_toko():
    return {
        "ok": True,
        "data": [
            {"platform": "shopee_jabar", "nama_toko": "Shopee Jabar Official", "terhubung": True},
            {"platform": "shopee_jogja", "nama_toko": "Shopee Jogja Store", "terhubung": True},
            {"platform": "tiktok", "nama_toko": "Stroban TikTok Shop", "terhubung": True}
        ],
        "error": None
    }

def status_koneksi(platform):
    return {
        "ok": True,
        "data": {"terhubung": True, "kedaluwarsa_pada": "2026-12-31 23:59:59"},
        "error": None
    }

def sinkron_produk(platform):
    return {
        "ok": True,
        "data": {"jumlah_produk": 45, "jumlah_sku": 52},
        "error": None
    }

def daftar_produk(platform, cari="", halaman=1):
    items = [
        {"id": 1, "sku": "SKU-001", "nama": "Kemeja Flanel Casual Pria", "harga": 125000, "stok": 40, "status": "aktif"},
        {"id": 2, "sku": "SKU-002", "nama": "Celana Chinos Panjang Slim Fit", "harga": 165000, "stok": 8, "status": "aktif"},
        {"id": 3, "sku": "SKU-003", "nama": "Kaos Polos Cotton Combed 30s", "harga": 55000, "stok": 120, "status": "aktif"},
        {"id": 4, "sku": "SKU-004", "nama": "Jaket Hoodie Zipper Fleece", "harga": 195000, "stok": 3, "status": "habis"},
        {"id": 5, "sku": "SKU-005", "nama": "Tas Selempang Kanvas Vintage", "harga": 85000, "stok": 25, "status": "aktif"}
    ]
    if cari:
        items = [i for i in items if cari.lower() in i["nama"].lower() or cari.lower() in i["sku"].lower()]
    return {
        "ok": True,
        "data": {"item": items, "total": len(items)},
        "error": None
    }

def detail_produk(produk_id):
    return {
        "ok": True,
        "data": {
            "id": produk_id,
            "sku": f"SKU-{produk_id:03d}",
            "nama": "Produk Contoh Tiruan",
            "deskripsi": "Deskripsi lengkap produk tiruan sesuai kontrak API.",
            "harga": 125000,
            "stok": 20,
            "status": "aktif",
            "platform": "shopee_jabar"
        },
        "error": None
    }

def usulkan_edit_produk(produk_id, perubahan: dict):
    return {
        "ok": True,
        "data": {"tindakan_id": "TINDAKAN-999"},
        "error": None
    }

def usulkan_produk_baru(platform, data: dict):
    return {
        "ok": True,
        "data": {"tindakan_id": "TINDAKAN-888"},
        "error": None
    }

def daftar_tindakan(status="menunggu"):
    return {
        "ok": True,
        "data": [
            {
                "tindakan_id": "TINDAKAN-001",
                "jenis": "edit_harga",
                "platform": "shopee_jabar",
                "ringkasan": "Ubah harga SKU-001 dari Rp 120.000 jadi Rp 125.000",
                "dibuat_pada": "2026-12-13 10:00:00",
                "status": "menunggu"
            },
            {
                "tindakan_id": "TINDAKAN-002",
                "jenis": "tambah_stok",
                "platform": "tiktok",
                "ringkasan": "Tambah stok SKU-004 sebanyak 50 pcs",
                "dibuat_pada": "2026-12-13 11:30:00",
                "status": "menunggu"
            }
        ],
        "error": None
    }

def setujui_tindakan(tindakan_id):
    return {
        "ok": True,
        "data": {"status": "terkirim", "pesan": "Tindakan berhasil dikirim ke marketplace."},
        "error": None
    }

def tolak_tindakan(tindakan_id, alasan=""):
    return {
        "ok": True,
        "data": {"status": "ditolak"},
        "error": None
    }

def ringkasan_omzet(platform, periode):
    return {
        "ok": True,
        "data": {"omzet": 15500000, "profit": 4200000, "jumlah_pesanan": 128},
        "error": None
    }

def jalankan_analisa(jenis, platform, periode):
    return {
        "ok": True,
        "data": {
            "judul": f"Analisa {jenis.capitalize()} - {platform}",
            "ringkasan": "Performa toko stabil, ada beberapa SKU dengan stok menipis.",
            "saran": [
                "Segera restock SKU-002 dan SKU-004.",
                "Tingkatkan anggaran iklan untuk produk terlaris.",
                "Evaluasi produk dengan penjualan rendah."
            ]
        },
        "error": None
    }
