"""
hardening.py
------------
Utilitas pertahanan untuk MP-Connector:
- Validasi URL (memastikan tautan benar-benar hidup)
- Validasi struktur output agen (hanya laporan utama, bukan bagian Catatan)
- Setup logging ke file
"""

import logging
import os
import re
from datetime import datetime
from typing import Dict, List, Tuple

import requests


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def setup_logging(log_dir: str = "logs") -> logging.Logger:
    """Siapkan logger yang menulis ke file dan juga ke konsol."""
    os.makedirs(log_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(log_dir, f"run_{timestamp}.log")

    logger = logging.getLogger("mp_connector")
    logger.setLevel(logging.INFO)

    if logger.handlers:
        logger.handlers.clear()

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)-7s | %(message)s"
    ))
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    logger.addHandler(console_handler)

    logger.info(f"Log file: {os.path.abspath(log_file)}")
    return logger


# ---------------------------------------------------------------------------
# Validasi URL
# ---------------------------------------------------------------------------

URL_PATTERN = re.compile(r"https?://[^\s\)\]\>\"']+", re.IGNORECASE)


def extract_urls(text: str) -> List[str]:
    """Ambil semua URL unik dari teks, buang tanda baca di ujung."""
    found = URL_PATTERN.findall(text)
    cleaned = []
    for u in found:
        u = u.rstrip(".,;:)]}\"'`")
        if u not in cleaned:
            cleaned.append(u)
    return cleaned


def validate_url(url: str, timeout: int = 8) -> Tuple[bool, int, str]:
    """
    Cek apakah URL bisa diakses.
    Return: (ok, status_code, keterangan)
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "id-ID,id;q=0.9,en;q=0.8",
    }
    try:
        r = requests.head(url, headers=headers, timeout=timeout, allow_redirects=True)
        if r.status_code in (403, 405, 501):
            r = requests.get(url, headers=headers, timeout=timeout,
                             allow_redirects=True, stream=True)
        if hasattr(r, "close"):
            r.close()

        if 200 <= r.status_code < 400:
            return True, r.status_code, "OK"
        if r.status_code == 403:
            return False, 403, "Diblokir situs (akses terprogram ditolak)"
        return False, r.status_code, f"HTTP {r.status_code}"
    except requests.exceptions.Timeout:
        return False, 0, "Timeout"
    except requests.exceptions.ConnectionError as e:
        return False, 0, f"Connection error: {type(e).__name__}"
    except requests.exceptions.RequestException as e:
        return False, 0, f"Request error: {type(e).__name__}"


def validate_all_urls(urls: List[str], logger: logging.Logger) -> Dict[str, Dict]:
    """Validasi setiap URL, kembalikan dict berisi hasil."""
    results = {}
    for url in urls:
        ok, status, msg = validate_url(url)
        results[url] = {"ok": ok, "status": status, "message": msg}
        level = logging.INFO if ok else logging.WARNING
        logger.log(level, f"URL {'OK ' if ok else 'FAIL'} [{status:>3}] {msg:<35} {url}")
    return results


# ---------------------------------------------------------------------------
# Validasi struktur output
# ---------------------------------------------------------------------------

def _split_main_and_notes(text: str) -> Tuple[str, str]:
    """
    Pisahkan laporan utama dari bagian Catatan.
    Deteksi heading 'Catatan' (## Catatan, **Catatan**, dsb.).
    """
    marker = re.search(r"\n#+\s*Catatan|\n\*\*Catatan", text, re.IGNORECASE)
    if marker:
        return text[:marker.start()], text[marker.start():]
    return text, ""


def validate_output_structure(text: str, urls: List[str],
                              min_urls: int = 3) -> Tuple[bool, List[str]]:
    """
    Cek bahwa LAPORAN UTAMA (sebelum bagian 'Catatan') memenuhi kontrak:
    - Minimal `min_urls` URL di laporan utama
    - Ada tanggal di laporan utama
    - Ada minimal 3 poin bernomor di laporan utama
    URL di bagian Catatan (kandidat dibuang) tidak dihitung.
    Return: (lulus, daftar masalah)
    """
    issues = []

    main_text, _ = _split_main_and_notes(text)
    main_urls = extract_urls(main_text)

    if len(main_urls) < min_urls:
        issues.append(
            f"URL di laporan utama terlalu sedikit: {len(main_urls)} (minimal {min_urls})"
        )

    date_patterns = [
        r"\b20\d{2}\b",
        r"\b(januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember)\b",
        r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
    ]
    if not any(re.search(p, main_text, re.IGNORECASE) for p in date_patterns):
        issues.append("Tidak ada tanggal di laporan utama")

       # Hitung poin bernomor: '1.', '### 1.', '**1.', dll.
    point_lines = [
        line for line in main_text.splitlines()
        if re.match(r"^\s*(#+\s*)?\**\d+\.\s", line)
    ]
    if len(point_lines) < 3:
        issues.append(f"Poin terlalu sedikit: {len(point_lines)} (minimal 3)")

    return (len(issues) == 0), issues