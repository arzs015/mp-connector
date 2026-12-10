"""
db_setup.py
-----------
Membuat database SQLite dan mengisi data awal jika belum ada.
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "mp_connector.db")

DATA_AWAL = [
    ("SKU-001", "Kaos Polos Premium", "Fashion", 89000, 45000, 5, 15, 62, 120000, 450, 8.5, 4.7),
    ("SKU-002", "Tas Ransel Kanvas", "Fashion", 225000, 110000, 45, 3, 12, 200000, 120, 2.1, 4.3),
    ("SKU-003", "Earphone TWS", "Elektronik", 189000, 95000, 80, 2, 8, 350000, 890, 1.1, 3.9),
    ("SKU-004", "Skin Care Serum 30ml", "Kecantikan", 149000, 55000, 12, 25, 98, 180000, 780, 12.4, 4.8),
    ("SKU-005", "Sandal Kulit Pria", "Fashion", 175000, 70000, 120, 1, 4, 80000, 45, 0.8, 4.1),
    ("SKU-006", "Tumbler Stainless 500ml", "Rumah Tangga", 120000, 48000, 60, 8, 32, 90000, 340, 4.2, 4.6),
    ("SKU-007", "Kabel Data Type-C", "Elektronik", 35000, 12000, 200, 40, 180, 15000, 220, 15.8, 4.5),
    ("SKU-008", "Blender Portable", "Rumah Tangga", 299000, 150000, 3, 6, 18, 280000, 210, 3.2, 4.2),
    ("SKU-009", "Masker Wajah Organik", "Kecantikan", 45000, 18000, 90, 18, 75, 60000, 410, 9.1, 4.7),
    ("SKU-010", "Jam Tangan Analog", "Fashion", 650000, 280000, 25, 0, 1, 50000, 25, 0.0, 3.8),
]

def init_db():
    """Buat tabel dan isi data awal jika database belum ada."""
    is_new = not os.path.exists(DB_PATH)
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. Tabel Produk
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS produk (
            sku TEXT PRIMARY KEY, nama_produk TEXT, kategori TEXT,
            harga_jual INTEGER, harga_modal INTEGER, stok INTEGER,
            terjual_7d INTEGER, terjual_30d INTEGER, biaya_iklan_7d INTEGER,
            klik_7d INTEGER, konversi_7d REAL, rating REAL
        )
    """)

    # 2. Tabel Memori (Riwayat Tindakan)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS riwayat_tindakan (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            waktu TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            sku TEXT, jenis TEXT, nilai_lama TEXT, nilai_baru TEXT
        )
    """)

    # 3. Tabel Toko Terhubung (OAuth)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS toko_terhubung (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT UNIQUE,
            shop_name TEXT,
            access_token TEXT,
            shop_cipher TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Isi data awal hanya jika database baru dibuat
    if is_new:
        cursor.executemany("""
            INSERT INTO produk VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, DATA_AWAL)
    
    conn.commit()
    conn.close()
    return is_new

if __name__ == "__main__":
    if init_db():
        print("Database BARU berhasil dibuat dan diisi data awal.")
    else:
        print("Database sudah ada, tidak ada data yang ditimpa.")