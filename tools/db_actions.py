"""
tools/db_actions.py
-------------------
Tool untuk membaca & mengubah data marketplace langsung dari SQLite.
Termasuk tool 'Baca Riwayat' untuk fungsi Memori Agen.
"""
import sqlite3
import os
from typing import Dict, List
from crewai.tools import tool
from db_setup import DB_PATH

def _get_conn():
    return sqlite3.connect(DB_PATH)

def _baca_semua_produk() -> List[Dict]:
    conn = _get_conn()
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM produk")
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def _hitung_metrik(row: Dict) -> Dict[str, float]:
    harga = float(row["harga_jual"])
    modal = float(row["harga_modal"])
    stok = int(row["stok"])
    laku7 = int(row["terjual_7d"])
    laku30 = int(row["terjual_30d"])
    iklan = float(row["biaya_iklan_7d"])
    konversi = float(row["konversi_7d"])

    margin = harga - modal
    velocity = laku30 / 30 if laku30 > 0 else 0
    hari_habis = (stok / velocity) if velocity > 0 else 999
    acos = (iklan / (laku7 * harga) * 100) if laku7 > 0 and harga > 0 else 999

    return {
        "margin_rp": margin, "margin_persen": (margin / harga * 100) if harga > 0 else 0,
        "velocity": velocity, "hari_habis": hari_habis, "acos": acos,
    }

@tool("Baca Data Toko")
def baca_data_toko(keterangan: str = "semua") -> str:
    """Baca seluruh data produk dari database."""
    try:
        rows = _baca_semua_produk()
    except Exception as exc:
        return f"Gagal baca database: {exc}"
    if not rows: return "Database kosong."

    lines = ["DATA MARKETPLACE (Database)", ""]
    header = f"{'SKU':<10} {'Produk':<22} {'Stok':>5} {'7d':>4} {'Iklan':>8} {'Konv%':>6}"
    lines.append(header)
    lines.append("-" * len(header))
    for r in rows:
        lines.append(
            f"{r['sku']:<10} {r['nama_produk'][:21]:<22} {r['stok']:>5} {r['terjual_7d']:>4} "
            f"{r['biaya_iklan_7d']:>8,} {r['konversi_7d']:>5.1f}%"
        )
    return "\n".join(lines)

@tool("Hitung Metrik SKU")
def hitung_metrik_sku(sku: str) -> str:
    """Hitung metrik mendalam untuk satu SKU dari database."""
    try:
        rows = _baca_semua_produk()
        row = next((r for r in rows if r["sku"] == sku), None)
        if not row: return f"SKU '{sku}' tidak ditemukan."
        m = _hitung_metrik(row)
        return f"METRIK {sku} — {row['nama_produk']}\nMargin: Rp{m['margin_rp']:,} ({m['margin_persen']:.1f}%)\nStok: {row['stok']} unit\nHabis dalam: {m['hari_habis']:.1f} hari\nACOS: {m['acos']:.1f}%"
    except Exception as exc:
        return f"Gagal: {exc}"

@tool("Baca Riwayat Tindakan SKU")
def baca_riwayat_sku(sku: str) -> str:
    """
    Gunakan tool ini SEBELUM mengusulkan tindakan untuk melihat riwayat (memori) 
    apakah SKU ini sudah pernah ditangani sebelumnya.
    """
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT waktu, jenis, nilai_lama, nilai_baru FROM riwayat_tindakan WHERE sku = ? ORDER BY id DESC LIMIT 5", (sku,))
    rows = cursor.fetchall()
    conn.close()
    
    if not rows:
        return f"Belum ada riwayat tindakan untuk {sku}. Ini pertama kalinya."
    
    lines = [f"RIWAYAT TINDAKAN {sku} (5 terakhir):"]
    for r in rows:
        lines.append(f"- {r[0]}: {r[1]} diubah dari {r[2]} ke {r[3]}")
    return "\n".join(lines)

@tool("Jalankan Tindakan Database")
def jalankan_tindakan(sku: str, jenis: str, nilai_baru: str) -> str:
    """Jalankan tindakan, ubah data produk, dan simpan ke riwayat (memori)."""
    conn = _get_conn()
    cursor = conn.cursor()

    field_map = {"stok": "stok", "harga": "harga_jual", "iklan": "biaya_iklan_7d"}
    if jenis.lower() not in field_map:
        conn.close(); return f"Jenis '{jenis}' tidak valid."
    
    field = field_map[jenis.lower()]

    try:
        cursor.execute(f"SELECT {field} FROM produk WHERE sku = ?", (sku,))
        res = cursor.fetchone()
        if not res:
            conn.close(); return f"SKU {sku} tidak ditemukan."
        
        nilai_lama = res[0]
        if str(nilai_lama) == str(nilai_baru):
            conn.close(); return f"SKU {sku} TIDAK BERUBAH ({nilai_lama} -> {nilai_baru}). Dibatalkan."

        # Update tabel produk
        cursor.execute(f"UPDATE produk SET {field} = ? WHERE sku = ?", (nilai_baru, sku))
        # Tulis ke tabel memori
        cursor.execute("INSERT INTO riwayat_tindakan (sku, jenis, nilai_lama, nilai_baru) VALUES (?, ?, ?, ?)",
                       (sku, jenis, str(nilai_lama), str(nilai_baru)))
        
        conn.commit(); conn.close()
        return f"OK {sku}: {jenis} diubah dari {nilai_lama} -> {nilai_baru}. Tercatat di memori."
    except Exception as exc:
        conn.close(); return f"Error: {exc}"