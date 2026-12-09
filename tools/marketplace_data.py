"""
tools/marketplace_data.py
-------------------------
Tool untuk membaca dan menganalisis data marketplace (CSV lokal).
"""

import csv
import os
from typing import Dict, List

from crewai.tools import tool

DATA_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                          "data", "sample_marketplace.csv")


def _baca_csv() -> List[Dict[str, str]]:
    with open(DATA_PATH, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _hitung_metrik(row: Dict[str, str]) -> Dict[str, float]:
    harga = float(row["harga_jual"])
    modal = float(row["harga_modal"])
    stok = int(row["stok"])
    laku7 = int(row["terjual_7d"])
    laku30 = int(row["terjual_30d"])
    iklan = float(row["biaya_iklan_7d"])
    konversi = float(row["konversi_7d"])

    margin = harga - modal
    margin_persen = (margin / harga * 100) if harga > 0 else 0
    velocity_harian = laku30 / 30 if laku30 > 0 else 0
    hari_habis = (stok / velocity_harian) if velocity_harian > 0 else 999
    acos = (iklan / (laku7 * harga) * 100) if laku7 > 0 and harga > 0 else 999
    omzet_7d = laku7 * harga
    profit_7d = laku7 * margin - iklan

    return {
        "margin_rp": margin,
        "margin_persen": margin_persen,
        "velocity_per_hari": velocity_harian,
        "hari_habis": hari_habis,
        "acos_persen": acos,
        "omzet_7d": omzet_7d,
        "profit_7d": profit_7d,
    }


@tool("Baca Data Toko")
def baca_data_toko(keterangan: str = "semua") -> str:
    """
    Baca seluruh data marketplace (10 SKU) dalam format tabel ringkas.
    Gunakan tool ini PERTAMA KALI untuk melihat kondisi toko keseluruhan.
    Parameter 'keterangan' bersifat informatif — isi 'semua'.
    """
    try:
        rows = _baca_csv()
    except FileNotFoundError:
        return f"Data marketplace tidak ditemukan di {DATA_PATH}"
    except Exception as exc:
        return f"Gagal baca data: {type(exc).__name__}: {exc}"

    if not rows:
        return "Data marketplace kosong."

    lines = ["DATA MARKETPLACE (ringkas)", ""]
    header = (
        f"{'SKU':<10} {'Produk':<22} {'Stok':>5} {'7d':>4} "
        f"{'Iklan':>8} {'Konv%':>6}"
    )
    lines.append(header)
    lines.append("-" * len(header))

    for r in rows:
        lines.append(
            f"{r['sku']:<10} {r['nama_produk'][:21]:<22} "
            f"{int(r['stok']):>5} {int(r['terjual_7d']):>4} "
            f"{int(r['biaya_iklan_7d']):>8,} "
            f"{float(r['konversi_7d']):>5.1f}%"
        )
    return "\n".join(lines)


@tool("Hitung Metrik SKU")
def hitung_metrik_sku(sku: str) -> str:
    """
    Hitung metrik mendalam untuk satu SKU: margin, velocity, hari sampai habis,
    ACOS, profit 7 hari. Gunakan untuk SKU yang mencurigakan.
    Input: kode SKU (misal 'SKU-001').
    """
    try:
        rows = _baca_csv()
    except Exception as exc:
        return f"Gagal baca data: {type(exc).__name__}: {exc}"

    row = next((r for r in rows if r["sku"] == sku), None)
    if not row:
        return f"SKU '{sku}' tidak ditemukan."

    m = _hitung_metrik(row)

    lines = [
        f"METRIK SKU {sku} — {row['nama_produk']}",
        "",
        f"Harga jual        : Rp {int(row['harga_jual']):>10,}",
        f"Harga modal       : Rp {int(row['harga_modal']):>10,}",
        f"Margin            : Rp {int(m['margin_rp']):>10,} ({m['margin_persen']:.1f}%)",
        "",
        f"Stok saat ini     : {row['stok']} unit",
        f"Terjual 30 hari   : {row['terjual_30d']} unit",
        f"Velocity          : {m['velocity_per_hari']:.2f} unit/hari",
        f"Perkiraan habis   : {m['hari_habis']:.1f} hari lagi",
        "",
        f"Biaya iklan 7 hari: Rp {int(row['biaya_iklan_7d']):>10,}",
        f"Klik 7 hari       : {row['klik_7d']}",
        f"Konversi          : {row['konversi_7d']}%",
        f"ACOS              : {m['acos_persen']:.1f}%",
        f"Omzet 7 hari      : Rp {int(m['omzet_7d']):>10,}",
        f"Profit 7 hari     : Rp {int(m['profit_7d']):>10,}",
        "",
        "INTERPRETASI OTOMATIS:",
    ]

    flagged = False
    if m["hari_habis"] < 7:
        lines.append(f"  STOK KRITIS: akan habis dalam {m['hari_habis']:.0f} hari")
        flagged = True
    if m["acos_persen"] > 50:
        lines.append(f"  IKLAN BOROS: ACOS {m['acos_persen']:.0f}% (>50% omzet)")
        flagged = True
    if m["margin_persen"] < 20:
        lines.append(f"  MARGIN TIPIS: hanya {m['margin_persen']:.0f}%")
        flagged = True
    if m["velocity_per_hari"] < 0.1 and int(row["stok"]) > 20:
        lines.append(f"  STOK MATI: {row['stok']} unit, velocity <0.1/hari")
        flagged = True
    if float(row["konversi_7d"]) < 2 and int(row["klik_7d"]) > 200:
        lines.append(f"  KONVERSI RENDAH: {row['konversi_7d']}% dari {row['klik_7d']} klik")
        flagged = True

    if not flagged:
        lines.append("  Tidak ada masalah signifikan terdeteksi.")

    return "\n".join(lines)