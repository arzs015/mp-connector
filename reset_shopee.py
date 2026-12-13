import sqlite3

conn = sqlite3.connect('mp_connector.db')
cursor = conn.cursor()
cursor.execute("DELETE FROM toko_terhubung WHERE platform='shopee'")
conn.commit()
conn.close()

print("✅ Berhasil menghapus koneksi Shopee lama dari database.")
print("Silakan buka Streamlit dan login Shopee kembali.")