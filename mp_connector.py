"""
mp_connector.py
---------------
Entry point MP-Connector — Fase 8a (Sequential + Double Gate).

Alur sequential (tidak bisa dilewati):
  1. tugas_diagnosis  → Analis baca data, identifikasi SKU bermasalah
  2. tugas_usulan     → Pengusul susun usulan (gate #1: persetujuan)
  3. tugas_rencana    → Eksekutor tulis payload JSON (gate #2: persetujuan)
  4. tugas_eksekusi   → Eksekutor jalankan tindakan (ubah CSV)
"""

import os
from typing import Any, Dict, List, Optional, Union

from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, BaseLLM, LLM
from langchain_claude_cli import ChatClaudeCli

from hardening import setup_logging
from tools.marketplace_data import baca_data_toko, hitung_metrik_sku
from tools.marketplace_actions import (
    tulis_rencana_eksekusi,
    baca_rencana_eksekusi,
    jalankan_tindakan,
    PENDING_PATH,
    LOG_PATH,
    BACKUP_PATH,
)

load_dotenv()


# ---------------------------------------------------------------------------
# Utilitas
# ---------------------------------------------------------------------------

def _extract_text_from_content(content: Union[str, List[Dict[str, Any]]]) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        texts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                texts.append(block.get("text", ""))
        return "\n".join(texts).strip()
    return str(content)


def _parse_tool_list(env_value: str) -> Optional[List[str]]:
    items = [t.strip() for t in (env_value or "").split(",") if t.strip()]
    return items or None


# ---------------------------------------------------------------------------
# Adapter CrewAI <-> ChatClaudeCli
# ---------------------------------------------------------------------------

class ClaudeCliLLM(BaseLLM):
    def __init__(self, client: ChatClaudeCli):
        super().__init__(model=client.model)
        self.client = client

    def call(
        self,
        messages: Union[str, List[Dict[str, str]]],
        tools: Optional[List[dict]] = None,
        callbacks: Optional[List[Any]] = None,
        available_functions: Optional[Dict[str, Any]] = None,
        from_task: Optional[Any] = None,
        from_agent: Optional[Any] = None,
        response_model: Optional[Any] = None,
        **kwargs: Any,
    ) -> str:
        response = self.client.invoke(messages)
        return _extract_text_from_content(response.content)

    def supports_function_calling(self) -> bool:
        return False

    def get_context_window_size(self) -> int:
        return 200_000


# ---------------------------------------------------------------------------
# Konfigurasi provider
# ---------------------------------------------------------------------------

def _build_claude_client() -> ChatClaudeCli:
    return ChatClaudeCli(
        model=os.getenv("CLAUDE_MODEL", "opus"),
        builtin_tools=_parse_tool_list(os.getenv("CLAUDE_BUILTIN_TOOLS", "")),
        allowed_tools=_parse_tool_list(os.getenv("CLAUDE_ALLOWED_TOOLS", "")),
        permission_mode=os.getenv("CLAUDE_PERMISSION_MODE", "bypassPermissions"),
        thinking={"type": "disabled"}
            if os.getenv("CLAUDE_THINKING_DISABLED", "true").lower() == "true" else None,
        max_turns=int(os.getenv("CLAUDE_MAX_TURNS", "30")),
        verbose=True,
    )


def _all_tools() -> list:
    return [
        baca_data_toko, hitung_metrik_sku,
        tulis_rencana_eksekusi, baca_rencana_eksekusi, jalankan_tindakan,
    ]


def _build_llm_and_tools():
    provider = os.getenv("LLM_PROVIDER", "groq").lower()

    if provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY belum di-set di .env")
        llm = LLM(
            model=os.getenv("GROQ_MODEL", "groq/openai/gpt-oss-20b"),
            api_key=api_key,
            temperature=0.2,
            max_tokens=1024,
            num_retries=10,
        )
        return llm, _all_tools()

    if provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY belum di-set di .env")
        llm = LLM(
            model=os.getenv("GEMINI_MODEL", "gemini/gemini-3.5-flash-lite"),
            api_key=api_key,
            temperature=0.2,
            max_tokens=1024,
            num_retries=10,
        )
        return llm, _all_tools()

    return ClaudeCliLLM(_build_claude_client()), []


# ---------------------------------------------------------------------------
# Alur utama
# ---------------------------------------------------------------------------

def main():
    logger = setup_logging()

    try:
        llm, tools_list = _build_llm_and_tools()
        provider = os.getenv("LLM_PROVIDER", "groq")
        max_iter = int(os.getenv("AGENT_MAX_ITER", "5"))
        enable_approval = os.getenv("ENABLE_HUMAN_APPROVAL", "true").lower() == "true"

        logger.info(
            f"Provider: {provider} | Tools: {[t.name for t in tools_list]} | "
            f"max_iter: {max_iter} | approval: {enable_approval}"
        )

        # === AGEN 1: ANALIS ===
        analis = Agent(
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
            verbose=True,
            allow_delegation=False,
            max_iter=max_iter,
        )

        # === AGEN 2: PENGUSUL ===
        pengusul = Agent(
            role="Pengusul Tindakan Bisnis",
            goal=(
                "Berdasarkan diagnosis, usulkan tindakan konkret untuk setiap "
                "SKU bermasalah, dengan alasan dan estimasi dampak."
            ),
            backstory=(
                "Anda adalah konsultan e-commerce. ATURAN WAJIB:\n"
                "1. Setiap usulan WAJIB: SKU, tindakan konkret dengan angka, "
                "alasan berbasis metrik, estimasi dampak.\n"
                "2. JANGAN mengarang angka yang tidak ada di diagnosis.\n"
                "3. Prioritas: TINGGI / SEDANG / RENDAH."
            ),
            llm=llm,
            tools=[],
            verbose=True,
            allow_delegation=False,
            max_iter=max_iter,
        )

        # === AGEN 3: EKSEKUTOR ===
        eksekutor = Agent(
            role="Eksekutor Tindakan Toko",
            goal=(
                "Menyiapkan rencana eksekusi JSON, lalu menjalankannya persis "
                "sesuai rencana. TIDAK menyimpang."
            ),
            backstory=(
                "Anda adalah operator patuh. ATURAN MUTLAK:\n"
                "1. Di fase PERSIAPAN: HANYA panggil 'Tulis Rencana Eksekusi'. "
                "JANGAN panggil 'Jalankan Tindakan'.\n"
                "2. Di fase EKSEKUSI: baca rencana, panggil 'Jalankan Tindakan' "
                "PERSIS untuk setiap item.\n"
                "3. Jika rencana kosong/tidak ada: laporkan dan berhenti."
            ),
            llm=llm,
            tools=[
                baca_data_toko, hitung_metrik_sku,
                tulis_rencana_eksekusi, baca_rencana_eksekusi, jalankan_tindakan,
            ],
            verbose=True,
            allow_delegation=False,
            max_iter=max_iter,
        )

        # === TUGAS 1: DIAGNOSIS ===
        tugas_diagnosis = Task(
            description=(
                "Baca data toko menggunakan 'Baca Data Toko'. "
                "Untuk setiap SKU dengan gejala: stok < 10, ACOS > 50%, "
                "konversi < 2%, atau tidak laku 30 hari dengan stok > 20 — "
                "panggil 'Hitung Metrik SKU'.\n\n"
                "Susun laporan: daftar SKU bermasalah + metrik, dan SKU sehat.\n"
                "JANGAN mengarang angka."
            ),
            expected_output=(
                "Laporan diagnosis: SKU bermasalah dengan metrik pendukung, "
                "dan SKU sehat."
            ),
            agent=analis,
        )

        # === TUGAS 2: USULAN (gate #1) ===
        tugas_usulan = Task(
            description=(
                "Berdasarkan diagnosis, susun usulan tindakan.\n\n"
                "Format:\n"
                "  N. [PRIORITAS] SKU-XXX — <nama>\n"
                "     Tindakan: <aksi konkret dengan angka>\n"
                "     Alasan: <1-2 kalimat berbasis metrik>\n"
                "     Estimasi dampak: <omzet/profit>\n\n"
                "Maksimal 5 usulan. JANGAN mengarang angka."
            ),
            expected_output=(
                "Daftar 1-5 usulan dengan SKU, tindakan, alasan, dampak."
            ),
            agent=pengusul,
            context=[tugas_diagnosis],
            human_input=enable_approval,
        )

        # === TUGAS 3: RENCANA EKSEKUSI (gate #2) ===
        tugas_rencana = Task(
            description=(
                "Berdasarkan usulan yang disetujui, susun payload JSON.\n\n"
                "LANGKAH WAJIB:\n"
                "1. Panggil 'Baca Data Toko' SEKALI untuk mendapat harga/stok/"
                "iklan saat ini (jika belum tahu dari tugas sebelumnya).\n"
                "2. Hitung nilai absolut setiap tindakan.\n"
                "3. Susun JSON list: [{\"sku\":..., \"jenis\":..., \"nilai\":...}]\n"
                "4. Panggil 'Tulis Rencana Eksekusi' dengan JSON tersebut.\n\n"
                "KONVERSI PERSEN ke ABSOLUT:\n"
                "- 'turunkan harga 10%', harga 175000 → nilai '157500'\n"
                "- 'diskon 15%', harga 189000 → nilai '160650'\n"
                "- 'restock 60 unit', stok 5 → nilai '65'\n"
                "- 'hentikan iklan' → jenis 'iklan', nilai '0'\n\n"
                "ATURAN MUTLAK: nilai HARUS integer. JANGAN tulis 'diskon_15%'. "
                "JANGAN panggil 'Jalankan Tindakan' di tugas ini."
            ),
            expected_output=(
                "Konfirmasi payload tersimpan + isi JSON. Data asli BELUM diubah."
            ),
            agent=eksekutor,
            context=[tugas_usulan],
            human_input=enable_approval,
        )

        # === TUGAS 4: EKSEKUSI ===
        tugas_eksekusi = Task(
            description=(
                "Panggil 'Baca Rencana Eksekusi' untuk membaca payload yang "
                "sudah disetujui. Untuk SETIAP item, panggil 'Jalankan Tindakan' "
                "dengan argumen PERSIS dari payload.\n\n"
                "Jangan menambah/mengurangi item. Jika satu gagal, lanjutkan. "
                "Rangkum: berapa berhasil, berapa gagal."
            ),
            expected_output=(
                "Laporan eksekusi per SKU + total berhasil/gagal."
            ),
            agent=eksekutor,
            context=[tugas_rencana],
        )

        # === CREW (SEQUENTIAL) ===
        kru = Crew(
            agents=[analis, pengusul, eksekutor],
            tasks=[tugas_diagnosis, tugas_usulan, tugas_rencana, tugas_eksekusi],
            process=Process.sequential,
            verbose=True,
        )

        topik = os.getenv("TOPIK_DEFAULT", "analisis toko")
        print(f"\n### MP-Connector (sequential) aktif. Provider: {provider} ###")
        print(f"### Misi: '{topik}' ###\n")
        logger.info(f"Run dimulai. Misi: {topik}")

        hasil = kru.kickoff(inputs={"topik": topik})
        hasil_text = str(hasil)

        # === VERIFIKASI PASCA-EKSEKUSI ===
        pending_ok = os.path.exists(PENDING_PATH)
        log_ok = os.path.exists(LOG_PATH)
        backup_ok = os.path.exists(BACKUP_PATH)
        logger.info(
            f"Pasca-eksekusi: pending={pending_ok} | log={log_ok} | backup={backup_ok}"
        )

        if not pending_ok:
            logger.warning(
                "pending_execution.json TIDAK ADA — tugas_rencana gagal atau "
                "gate #2 ditolak. Data asli tidak berubah."
            )

    except Exception as exc:
        logger.exception("Eksekusi agen GAGAL")
        print("\n#############################################")
        print("## EKSEKUSI GAGAL ##")
        print("#############################################\n")
        print(f"Penyebab: {type(exc).__name__}: {exc}")
        return

    print("\n#############################################")
    print("## HASIL AKHIR MP-CONNECTOR ##")
    print("#############################################\n")
    print(hasil_text)

    print("\n#############################################")
    print("## RINGKASAN ##")
    print("#############################################")
    print(f"Provider    : {provider}")
    print(f"Proses      : sequential (deterministik)")
    print(f"Agen        : 3 (Analis + Pengusul + Eksekutor)")
    print(f"Approval    : {'MANUAL (2 gate)' if enable_approval else 'OFF'}")
    print(f"Pending file: {'ADA' if pending_ok else 'TIDAK ADA'}")
    print(f"Audit log   : {'ADA' if log_ok else 'TIDAK ADA'}")
    print(f"Backup      : {'ADA' if backup_ok else 'TIDAK ADA'}")
    print(f"Log lengkap : logs/")
    print()


if __name__ == "__main__":
    main()