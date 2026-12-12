"""
crew_runner.py (Fase 12 - Memori, Database, & Multi-Platform)
"""
import os
import time
from typing import Tuple
from crewai import Agent, Task, Crew, Process
from dotenv import load_dotenv

from mp_connector import _build_llm_and_tools
from tools.db_actions import baca_data_toko, hitung_metrik_sku, baca_riwayat_sku, jalankan_tindakan

load_dotenv()

def _make_analis(llm, max_iter: int) -> Agent:
    return Agent(
        role="Analis Data Toko Online",
        goal="Membaca data marketplace, menghitung metrik, dan mengidentifikasi SKU bermasalah.",
        backstory="Anda analis data e-commerce. HANYA gunakan angka dari tool. JANGAN mengarang.",
        llm=llm, 
        tools=[baca_data_toko, hitung_metrik_sku], 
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

def run_diagnosis(platform: str = "Marketplace") -> Tuple[bool, str]:
    try:
        llm, _ = _build_llm_and_tools()
        analis = _make_analis(llm, int(os.getenv("AGENT_MAX_ITER", "5")))
        tugas = Task(
            description=(
                f"Baca data toko menggunakan 'Baca Data Toko'. "
                f"Toko ini adalah milik platform {platform}. "
                f"Hitung metrik SKU bermasalah. Susun laporan diagnosis."
            ),
            expected_output=f"Laporan diagnosis SKU bermasalah dan sehat untuk {platform}.",
            agent=analis
        )
        crew = Crew(agents=[analis], tasks=[tugas], process=Process.sequential, verbose=False)
        time.sleep(2) 
        return True, str(crew.kickoff())
    except Exception as exc: 
        return False, f"{type(exc).__name__}: {exc}"

def run_usulan(diagnosis_text: str) -> Tuple[bool, str]:
    try:
        llm, _ = _build_llm_and_tools()
        pengusul = _make_pengusul(llm, int(os.getenv("AGENT_MAX_ITER", "5")))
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
        time.sleep(2)
        return True, str(crew.kickoff())
    except Exception as exc: 
        return False, f"{type(exc).__name__}: {exc}"

def run_rencana(usulan_text: str) -> Tuple[bool, str]:
    try:
        llm, _ = _build_llm_and_tools()
        eksekutor = _make_eksekutor(llm, int(os.getenv("AGENT_MAX_ITER", "5")))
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
        time.sleep(2)
        return True, str(crew.kickoff())
    except Exception as exc: 
        return False, f"{type(exc).__name__}: {exc}"

def run_eksekusi(payload_json: str) -> Tuple[bool, str]:
    try:
        llm, _ = _build_llm_and_tools()
        eksekutor = _make_eksekutor(llm, int(os.getenv("AGENT_MAX_ITER", "5")))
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
        time.sleep(2)
        return True, str(crew.kickoff())
    except Exception as exc: 
        return False, f"{type(exc).__name__}: {exc}"