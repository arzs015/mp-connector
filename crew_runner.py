"""
crew_runner.py (Fase 13 - Memori & Database - Strict Mode + Fallback LLM otomatis)
"""
import os
import time
import traceback
from typing import Callable, Tuple
from crewai import Agent, Task, Crew, Process
from dotenv import load_dotenv

from mp_connector import _build_llm_and_tools, _urutan_provider
from tools.db_actions import baca_data_toko, hitung_metrik_sku, baca_riwayat_sku, jalankan_tindakan
from tools.tiktok_api import get_tiktok_products

load_dotenv()


# ==========================================================
# FALLBACK OTOMATIS: Gemini -> Groq (atau sesuai LLM_FALLBACK)
# ==========================================================
_LLM_TERAKHIR = {"provider": None, "cadangan": False}

_KATA_KUOTA = ("429", "resource_exhausted", "rate limit", "ratelimit", "rate_limit",
               "quota", "too many requests",
               "503", "unavailable", "overloaded", "high demand", "internalservererror")


def _error_kuota(exc: Exception) -> bool:
    """True jika error berasal dari kuota/rate limit (bukan salah kunci, dll)."""
    teks = f"{type(exc).__name__}: {exc}".lower()
    return any(k in teks for k in _KATA_KUOTA)


def get_llm_terakhir() -> str:
    """Nama model yang terakhir dipakai (untuk ditampilkan di UI)."""
    p = _LLM_TERAKHIR["provider"]
    if not p:
        return "-"
    return p + (" (cadangan)" if _LLM_TERAKHIR["cadangan"] else "")


def _dengan_fallback(buat_dan_jalankan: Callable) -> str:
    """Coba model utama; jika kuota habis, ulangi tahap yang sama dengan model cadangan."""
    urutan = _urutan_provider()
    for i, prov in enumerate(urutan):
        terakhir = (i == len(urutan) - 1)
        try:
            # Model utama: sedikit retry saja agar cepat pindah. Model terakhir: retry penuh.
            llm, _ = _build_llm_and_tools(prov, retries=10 if terakhir else 2)
            print(f"[LLM] mencoba '{prov}' -> model={getattr(llm, 'model', '?')} "
                  f"base_url={getattr(llm, 'base_url', None)}")
            hasil = buat_dan_jalankan(llm)
            _LLM_TERAKHIR.update(provider=prov, cadangan=(i > 0))
            return hasil
        except Exception as exc:
            if not terakhir and _error_kuota(exc):
                print(f"[LLM] {prov} kena batas kuota -> pindah ke {urutan[i + 1]}")
                continue
            raise


def _jalankan_aman(buat_dan_jalankan: Callable) -> Tuple[bool, str]:
    try:
        return True, _dengan_fallback(buat_dan_jalankan)
    except Exception as exc:
        traceback.print_exc()   # tampil di terminal: lokasi persis penyebab error
        if _error_kuota(exc):
            return False, (
                "⏳ Semua model AI sedang habis kuota / dibatasi / sibuk. Tunggu beberapa menit "
                "(atau sampai kuota harian pulih), lalu coba lagi.\n\n"
                f"Detail: {str(exc)[:300]}"
            )
        return False, f"{type(exc).__name__}: {exc}"


def _max_iter() -> int:
    return int(os.getenv("AGENT_MAX_ITER", "5"))


# ==========================================================
# AGEN
# ==========================================================
def _make_analis(llm, max_iter: int) -> Agent:
    return Agent(
        role="Analis Data Toko Online",
        goal="Membaca data marketplace (Shopee/TikTok), menghitung metrik, dan mengidentifikasi SKU bermasalah.",
        backstory="Anda analis data e-commerce. HANYA gunakan angka dari tool. JANGAN mengarang.",
        llm=llm,
        tools=[
            baca_data_toko,
            hitung_metrik_sku,
            get_tiktok_products
        ],
        verbose=False,
        allow_delegation=False,
        max_iter=max_iter
    )

def _make_pengusul(llm, max_iter: int) -> Agent:
    return Agent(
        role="Pengusul Tindakan Bisnis",
        goal="Berdasarkan diagnosis, usulkan tindakan konkret dengan alasan dan estimasi dampak.",
        backstory=(
            "Anda konsultan e-commerce. ATURAN WAJIB:\n"
            "1. Setiap usulan: SKU, tindakan konkret (angka), alasan, dampak.\n"
            "2. JANGAN mengarang angka.\n"
            "3. SEBELUM mengusulkan tindakan untuk suatu SKU, WAJIB panggil tool 'Baca Riwayat Tindakan SKU'."
        ),
        llm=llm,
        tools=[baca_riwayat_sku],
        verbose=False,
        allow_delegation=False,
        max_iter=max_iter
    )

def _make_eksekutor(llm, max_iter: int) -> Agent:
    return Agent(
        role="Eksekutor Tindakan Toko",
        goal="Menjalankan rencana persis sesuai instruksi JSON.",
        backstory="Anda operator patuh. Jangan menambah/mengurangi item dari rencana.",
        llm=llm,
        tools=[baca_data_toko, hitung_metrik_sku, jalankan_tindakan],
        verbose=False,
        allow_delegation=False,
        max_iter=max_iter
    )


# ==========================================================
# 4 TAHAP ALUR (tiap tahap otomatis punya fallback)
# ==========================================================
def run_diagnosis() -> Tuple[bool, str]:
    def _jalankan(llm) -> str:
        analis = _make_analis(llm, _max_iter())
        tugas = Task(
            description="Baca data toko via 'Baca Data Toko'. Hitung metrik SKU bermasalah. Susun laporan diagnosis.",
            expected_output="Laporan diagnosis SKU bermasalah dan sehat.",
            agent=analis
        )
        crew = Crew(agents=[analis], tasks=[tugas], process=Process.sequential, verbose=False)
        time.sleep(3)
        return str(crew.kickoff())
    return _jalankan_aman(_jalankan)

def run_usulan(diagnosis_text: str) -> Tuple[bool, str]:
    def _jalankan(llm) -> str:
        pengusul = _make_pengusul(llm, _max_iter())
        tugas = Task(
            description=(
                f"Berdasarkan diagnosis:\n\n{diagnosis_text}\n\n"
                "Susun maksimal 5 usulan. Panggil 'Baca Riwayat Tindakan SKU' untuk cek memori sebelum mengusulkan.\n"
                "Format: N. [PRIORITAS] SKU-XXX — <nama>\nTindakan: <aksi>\nAlasan: <alasan>\nDampak: <estimasi>"
            ),
            expected_output="Daftar usulan tindakan.",
            agent=pengusul
        )
        crew = Crew(agents=[pengusul], tasks=[tugas], process=Process.sequential, verbose=False)
        time.sleep(3)
        return str(crew.kickoff())
    return _jalankan_aman(_jalankan)

def run_rencana(usulan_text: str) -> Tuple[bool, str]:
    def _jalankan(llm) -> str:
        eksekutor = _make_eksekutor(llm, _max_iter())
        tugas = Task(
            description=(
                f"Berdasarkan usulan:\n\n{usulan_text}\n\n"
                "Susun JSON list yang HANYA berisi format ini: [{\"sku\": \"SKU-XXX\", \"jenis\": \"...\", \"nilai\": \"...\"}].\n"
                "ATURAN KETAT UNTUK FIELD 'jenis': Anda HANYA BOLEH memilih salah satu dari 3 kata ini: 'stok', 'harga', atau 'iklan'.\n"
                "DILARANG menulis 'restock', 'pause iklan', atau 'diskon'. Gunakan kata mesinnya!\n"
                "Contoh: Jika usulan 'restock 50 unit', tulis jenis: 'stok'. Jika usulan 'hentikan iklan', tulis jenis: 'iklan'.\n\n"
                "KONVERSI ANGKA: 'turunkan harga 10%' harga 175000 -> nilai '157500'. 'restock 60 unit' stok 5 -> nilai '65'."
            ),
            expected_output="Payload JSON murni tanpa teks tambahan.",
            agent=eksekutor
        )
        crew = Crew(agents=[eksekutor], tasks=[tugas], process=Process.sequential, verbose=False)
        time.sleep(3)
        return str(crew.kickoff())
    return _jalankan_aman(_jalankan)

def run_eksekusi(payload_json: str) -> Tuple[bool, str]:
    def _jalankan(llm) -> str:
        eksekutor = _make_eksekutor(llm, _max_iter())
        tugas = Task(
            description=(
                f"Berikut adalah payload JSON yang disetujui:\n\n{payload_json}\n\n"
                "TUGAS ANDA: Panggil tool 'Jalankan Tindakan Database' untuk SETIAP item di dalam JSON.\n"
                "PERINGATAN KERAS: Parameter 'jenis' di dalam tool HANYA menerima 'stok', 'harga', atau 'iklan'. "
                "Jika JSON berisi 'restock', ubah menjadi 'stok'. Jika berisi 'pause iklan', ubah menjadi 'iklan'.\n"
                "JANGAN hanya membalas dengan teks. Anda WAJIB memanggil tool tersebut satu per satu. Rangkum hasil dari tool."
            ),
            expected_output="Laporan eksekusi.",
            agent=eksekutor
        )
        crew = Crew(agents=[eksekutor], tasks=[tugas], process=Process.sequential, verbose=False)
        time.sleep(3)
        return str(crew.kickoff())
    return _jalankan_aman(_jalankan)
