"""
crew_runner.py
--------------
Fungsi bertahap untuk menjalankan CrewAI dari Streamlit.
Setiap fungsi mengembalikan (status, output_text) agar UI bisa menampilkan hasil.
"""

import os
from typing import Tuple

from crewai import Agent, Task, Crew, Process
from dotenv import load_dotenv

from mp_connector import _build_llm_and_tools
from tools.marketplace_data import baca_data_toko, hitung_metrik_sku
from tools.marketplace_actions import (
    tulis_rencana_eksekusi,
    baca_rencana_eksekusi,
    jalankan_tindakan,
    PENDING_PATH,
)

load_dotenv()


def _make_analis(llm, max_iter: int) -> Agent:
    return Agent(
        role="Analis Data Toko Online",
        goal=(
            "Membaca data marketplace, menghitung metrik untuk setiap SKU, "
            "dan mengidentifikasi SKU yang bermasalah."
        ),
        backstory=(
            "Anda adalah analis data e-commerce. ATURAN WAJIB:\n"
            "1. HANYA gunakan angka dari tool. JANGAN mengarang.\n"
            "2. Setiap masalah HARUS disertai SKU dan metrik pendukung.\n"
            "3. Anda tidak mengusulkan tindakan."
        ),
        llm=llm,
        tools=[baca_data_toko, hitung_metrik_sku],
        verbose=False,
        allow_delegation=False,
        max_iter=max_iter,
    )


def _make_pengusul(llm, max_iter: int) -> Agent:
    return Agent(
        role="Pengusul Tindakan Bisnis",
        goal=(
            "Berdasarkan diagnosis, usulkan tindakan konkret untuk setiap "
            "SKU bermasalah, dengan alasan dan estimasi dampak."
        ),
        backstory=(
            "Anda adalah konsultan e-commerce. ATURAN WAJIB:\n"
            "1. Setiap usulan: SKU, tindakan konkret dengan angka, alasan, dampak.\n"
            "2. JANGAN mengarang angka.\n"
            "3. Prioritas: TINGGI / SEDANG / RENDAH."
        ),
        llm=llm,
        tools=[],
        verbose=False,
        allow_delegation=False,
        max_iter=max_iter,
    )


def _make_eksekutor(llm, max_iter: int) -> Agent:
    return Agent(
        role="Eksekutor Tindakan Toko",
        goal=(
            "Menyiapkan rencana eksekusi JSON, lalu menjalankannya persis "
            "sesuai rencana. TIDAK menyimpang."
        ),
        backstory=(
            "Anda operator patuh. ATURAN MUTLAK:\n"
            "1. Fase PERSIAPAN: HANYA panggil 'Tulis Rencana Eksekusi'.\n"
            "2. Fase EKSEKUSI: baca rencana, panggil 'Jalankan Tindakan' PERSIS.\n"
            "3. Jika rencana kosong: laporkan dan berhenti."
        ),
        llm=llm,
        tools=[
            baca_data_toko, hitung_metrik_sku,
            tulis_rencana_eksekusi, baca_rencana_eksekusi, jalankan_tindakan,
        ],
        verbose=False,
        allow_delegation=False,
        max_iter=max_iter,
    )


def run_diagnosis() -> Tuple[bool, str]:
    """Tahap 1: Analis membaca data dan mendiagnosis."""
    try:
        llm, _ = _build_llm_and_tools()
        max_iter = int(os.getenv("AGENT_MAX_ITER", "5"))
        analis = _make_analis(llm, max_iter)

        tugas = Task(
            description=(
                "Baca data toko menggunakan 'Baca Data Toko'. "
                "Untuk setiap SKU dengan gejala: stok < 10, ACOS > 50%, "
                "konversi < 2%, atau tidak laku 30 hari dengan stok > 20 — "
                "panggil 'Hitung Metrik SKU'.\n\n"
                "Susun laporan: SKU bermasalah + metrik, dan SKU sehat."
            ),
            expected_output="Laporan diagnosis terstruktur.",
            agent=analis,
        )
        crew = Crew(agents=[analis], tasks=[tugas], process=Process.sequential, verbose=False)
        hasil = crew.kickoff()
        return True, str(hasil)
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def run_usulan(diagnosis_text: str) -> Tuple[bool, str]:
    """Tahap 2: Pengusul menyusun usulan berdasarkan diagnosis."""
    try:
        llm, _ = _build_llm_and_tools()
        max_iter = int(os.getenv("AGENT_MAX_ITER", "5"))
        pengusul = _make_pengusul(llm, max_iter)

        tugas = Task(
            description=(
                f"Berdasarkan diagnosis berikut:\n\n{diagnosis_text}\n\n"
                "Susun usulan tindakan. Format:\n"
                "  N. [PRIORITAS] SKU-XXX — <nama>\n"
                "     Tindakan: <aksi konkret dengan angka>\n"
                "     Alasan: <1-2 kalimat berbasis metrik>\n"
                "     Estimasi dampak: <omzet/profit>\n\n"
                "Maksimal 5 usulan. JANGAN mengarang angka."
            ),
            expected_output="Daftar 1-5 usulan.",
            agent=pengusul,
        )
        crew = Crew(agents=[pengusul], tasks=[tugas], process=Process.sequential, verbose=False)
        hasil = crew.kickoff()
        return True, str(hasil)
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def run_rencana(usulan_text: str) -> Tuple[bool, str]:
    """Tahap 3: Eksekutor menyusun payload JSON."""
    try:
        llm, _ = _build_llm_and_tools()
        max_iter = int(os.getenv("AGENT_MAX_ITER", "5"))
        eksekutor = _make_eksekutor(llm, max_iter)

        tugas = Task(
            description=(
                f"Berdasarkan usulan:\n\n{usulan_text}\n\n"
                "Panggil 'Baca Data Toko' untuk mendapat harga/stok/iklan aktual. "
                "Susun JSON list: [{\"sku\":..., \"jenis\":..., \"nilai\":...}]. "
                "Panggil 'Tulis Rencana Eksekusi' dengan JSON tersebut.\n\n"
                "KONVERSI: 'turunkan harga 10%' harga 175000 → '157500'. "
                "'restock 60 unit' stok 5 → '65'. 'hentikan iklan' → '0'.\n"
                "Nilai HARUS integer. JANGAN panggil 'Jalankan Tindakan'."
            ),
            expected_output="Konfirmasi payload tersimpan.",
            agent=eksekutor,
        )
        crew = Crew(agents=[eksekutor], tasks=[tugas], process=Process.sequential, verbose=False)
        hasil = crew.kickoff()

        if not os.path.exists(PENDING_PATH):
            return False, "Eksekutor tidak memanggil 'Tulis Rencana Eksekusi'."

        return True, str(hasil)
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def run_eksekusi() -> Tuple[bool, str]:
    """Tahap 4: Eksekutor menjalankan payload yang sudah disetujui."""
    try:
        if not os.path.exists(PENDING_PATH):
            return False, "Tidak ada rencana eksekusi (file pending tidak ditemukan)."

        llm, _ = _build_llm_and_tools()
        max_iter = int(os.getenv("AGENT_MAX_ITER", "5"))
        eksekutor = _make_eksekutor(llm, max_iter)

        tugas = Task(
            description=(
                "Panggil 'Baca Rencana Eksekusi', lalu untuk SETIAP item "
                "panggil 'Jalankan Tindakan' dengan argumen PERSIS. "
                "Rangkum: berapa berhasil, berapa gagal."
            ),
            expected_output="Laporan eksekusi per SKU + total.",
            agent=eksekutor,
        )
        crew = Crew(agents=[eksekutor], tasks=[tugas], process=Process.sequential, verbose=False)
        hasil = crew.kickoff()
        return True, str(hasil)
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def read_pending_payload() -> str:
    """Baca payload JSON untuk ditampilkan di UI sebelum eksekusi."""
    if not os.path.exists(PENDING_PATH):
        return "(tidak ada payload)"
    try:
        with open(PENDING_PATH, encoding="utf-8") as f:
            return f.read()
    except Exception as exc:
        return f"(gagal baca: {exc})"