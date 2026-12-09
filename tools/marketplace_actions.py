"""
tools/marketplace_actions.py
----------------------------
Tool untuk MENULIS perubahan ke data marketplace (CSV).
Semua tindakan dicatat ke action_log.csv untuk audit.
Data asli di-backup otomatis sekali sebelum perubahan pertama.

Tool tanpa parameter diberi parameter dummy 'keterangan' agar schema
kompatibel dengan Groq (yang mewajibkan 'properties' hadir bersama 'required').
"""

import csv
import json
import os
import shutil
from datetime import datetime
from typing import Dict, List

from crewai.tools import tool

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DATA_PATH = os.path.join(DATA_DIR, "sample_marketplace.csv")
BACKUP_PATH = os.path.join(DATA_DIR, "sample_marketplace_backup.csv")
PENDING_PATH = os.path.join(DATA_DIR, "pending_execution.json")
LOG_PATH = os.path.join(DATA_DIR, "action_log.csv")


def _baca_csv() -> List[Dict[str, str]]:
    with open(DATA_PATH, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _tulis_csv(rows: List[Dict[str, str]]) -> None:
    if not rows:
        return
    with open(DATA_PATH, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def _backup_sekali() -> None:
    if not os.path.exists(BACKUP_PATH):
        shutil.copy2(DATA_PATH, BACKUP_PATH)


def _catat_log(sku: str, jenis: str, nilai_lama: str, nilai_baru: str) -> None:
    is_new = not os.path.exists(LOG_PATH)
    with open(LOG_PATH, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if is_new:
            writer.writerow(["waktu", "sku", "jenis", "nilai_lama", "nilai_baru"])
        writer.writerow([
            datetime.now().isoformat(timespec="seconds"),
            sku, jenis, nilai_lama, nilai_baru,
        ])


@tool("Tulis Rencana Eksekusi")
def tulis_rencana_eksekusi(payload_json: str) -> str:
    """
    Simpan rencana eksekusi ke file pending TANPA menyentuh data asli.
    Payload harus JSON list, contoh:
    [{"sku": "SKU-001", "jenis": "stok", "nilai": "65"}, ...]
    jenis: "stok" | "harga" | "iklan"
    """
    try:
        payload = json.loads(payload_json)
        if not isinstance(payload, list):
            raise ValueError("Payload harus list")
    except Exception as exc:
        return f"Payload JSON tidak valid: {type(exc).__name__}: {exc}"

    with open(PENDING_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    return (
        f"Rencana eksekusi disimpan ke {PENDING_PATH}. "
        f"Total {len(payload)} tindakan. Data asli BELUM diubah."
    )


@tool("Baca Rencana Eksekusi")
def baca_rencana_eksekusi(keterangan: str = "baca") -> str:
    """
    Baca rencana eksekusi yang sudah disetujui manusia.
    Parameter 'keterangan' bersifat informatif — isi 'baca'.
    Output: JSON list tindakan yang harus dijalankan.
    """
    if not os.path.exists(PENDING_PATH):
        return "Tidak ada rencana eksekusi. File pending tidak ditemukan."

    with open(PENDING_PATH, encoding="utf-8") as f:
        payload = json.load(f)

    return json.dumps(payload, indent=2, ensure_ascii=False)


@tool("Jalankan Tindakan")
def jalankan_tindakan(sku: str, jenis: str, nilai_baru: str) -> str:
    """
    Jalankan SATU tindakan yang mengubah data marketplace.
    jenis: "stok" | "harga" | "iklan"
    nilai_baru: angka sebagai string (contoh: "65", "89000", "0")
    """
    _backup_sekali()

    rows = _baca_csv()
    row = next((r for r in rows if r["sku"] == sku), None)
    if not row:
        return f"SKU '{sku}' tidak ditemukan. Tindakan dibatalkan."

    jenis = jenis.lower().strip()
    field_map = {"stok": "stok", "harga": "harga_jual", "iklan": "biaya_iklan_7d"}
    if jenis not in field_map:
        return f"Jenis '{jenis}' tidak valid. Gunakan: stok, harga, iklan."

    field = field_map[jenis]
    nilai_lama = row[field]

    try:
        if jenis == "stok":
            int(nilai_baru)
        else:
            float(nilai_baru)
    except ValueError:
        return f"Nilai '{nilai_baru}' tidak valid untuk {jenis}."

    if str(nilai_lama).strip() == str(nilai_baru).strip():
        return (
            f"SKU {sku}: {jenis} TIDAK BERUBAH "
            f"(nilai lama = nilai baru = {nilai_baru}). Tindakan dibatalkan."
        )

    row[field] = nilai_baru
    _tulis_csv(rows)
    _catat_log(sku, jenis, nilai_lama, nilai_baru)

    return (
        f"OK {sku}: {jenis} diubah dari {nilai_lama} -> {nilai_baru}. "
        f"Tercatat di action_log.csv."
    )