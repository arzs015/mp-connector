import os
from typing import Any, Dict, List, Optional, Union
from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, BaseLLM, LLM
from langchain_claude_cli import ChatClaudeCli

from tools.db_actions import baca_data_toko, hitung_metrik_sku, baca_riwayat_sku, jalankan_tindakan

load_dotenv()

def _extract_text_from_content(content: Union[str, List[Dict[str, Any]]]) -> str:
    if isinstance(content, str): return content
    if isinstance(content, list):
        return "\n".join([b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]).strip()
    return str(content)

def _parse_tool_list(env_value: str) -> Optional[List[str]]:
    items = [t.strip() for t in (env_value or "").split(",") if t.strip()]
    return items or None

class ClaudeCliLLM(BaseLLM):
    def __init__(self, client: ChatClaudeCli):
        super().__init__(model=client.model)
        self.client = client
    def call(self, messages, tools=None, callbacks=None, available_functions=None, from_task=None, from_agent=None, response_model=None, **kwargs) -> str:
        return _extract_text_from_content(self.client.invoke(messages).content)
    def supports_function_calling(self) -> bool: return False
    def get_context_window_size(self) -> int: return 200_000

def _build_claude_client() -> ChatClaudeCli:
    return ChatClaudeCli(
        model=os.getenv("CLAUDE_MODEL", "opus"),
        builtin_tools=_parse_tool_list(os.getenv("CLAUDE_BUILTIN_TOOLS", "")),
        allowed_tools=_parse_tool_list(os.getenv("CLAUDE_ALLOWED_TOOLS", "")),
        permission_mode=os.getenv("CLAUDE_PERMISSION_MODE", "bypassPermissions"),
        thinking={"type": "disabled"} if os.getenv("CLAUDE_THINKING_DISABLED", "true").lower() == "true" else None,
        max_turns=int(os.getenv("CLAUDE_MAX_TURNS", "30")), verbose=True,
    )

def _all_tools() -> list:
    return [baca_data_toko, hitung_metrik_sku, baca_riwayat_sku, jalankan_tindakan]


# ------------------------------------------------------------------
# Urutan model: utama dulu, lalu cadangan (otomatis saat kuota habis)
# CATATAN: LiteLLM Proxy sudah punya fallback sendiri (di config.yaml).
#          Jika memakai proxy, set LLM_FALLBACK=none di .env agar tidak dobel.
# ------------------------------------------------------------------
def _proxy_url() -> str:
    """Alamat LiteLLM Proxy. KOSONG = panggil Gemini/Groq langsung (mis. di Streamlit Cloud)."""
    return (os.getenv("LITELLM_PROXY_URL") or "").strip()


def _urutan_provider() -> List[str]:
    """
    LLM_PROVIDER = model utama (default: gemini)
    LLM_FALLBACK = model cadangan. Kosongkan/isi 'none' untuk mematikan.
                   Default: gemini -> groq, groq -> gemini.
    """
    utama = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    cadangan = os.getenv("LLM_FALLBACK")
    if cadangan is None:
        # Dengan proxy, fallback diurus proxy (config.yaml). Tanpa proxy, fallback diurus kode ini.
        cadangan = "" if _proxy_url() else {"gemini": "groq", "groq": "gemini"}.get(utama, "")
    cadangan = cadangan.strip().lower()

    urutan = [utama]
    if cadangan and cadangan not in ("none", "off") and cadangan != utama:
        urutan.append(cadangan)
    return urutan


def _llm_lewat_proxy(alias: str, retries: int):
    """LLM yang dipanggil lewat LiteLLM Proxy. Awalan 'openai/' wajib."""
    return LLM(
        model=f"openai/{alias}",
        base_url=_proxy_url(),
        # Kunci proxy dibaca dari .env (JANGAN ditulis di kode / di-push ke GitHub)
        api_key=os.getenv("LITELLM_API_KEY") or os.getenv("LITELLM_MASTER_KEY") or "kunci-proxy-belum-diisi",
        temperature=0.2,
        max_tokens=1024,
        num_retries=min(retries, 2),   # proxy sudah punya retry & fallback sendiri
    )


def _llm_langsung(provider: str, retries: int):
    """LLM yang dipanggil LANGSUNG ke Gemini / Groq (tanpa proxy)."""
    if provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY belum diisi di .env / Secrets.")
        model = os.getenv("GROQ_MODEL") or "groq/openai/gpt-oss-20b"
    else:
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY belum diisi di .env / Secrets.")
        model = os.getenv("GEMINI_MODEL") or "gemini/gemini-3.8-flash"
    return LLM(model=model, api_key=api_key, temperature=0.2, max_tokens=1024, num_retries=retries)


def _build_llm_and_tools(provider: Optional[str] = None, retries: int = 10):
    provider = (provider or _urutan_provider()[0]).lower()

    if provider in ("gemini", "groq", "proxy"):
        if provider == "proxy":
            provider = "gemini"
        if _proxy_url():
            alias = os.getenv("PROXY_MODEL_CADANGAN", "groq-cadangan") if provider == "groq" \
                else os.getenv("PROXY_MODEL_UTAMA", "gemini-utama")
            return _llm_lewat_proxy(alias, retries), _all_tools()
        return _llm_langsung(provider, retries), _all_tools()

    # Provider lain (mis. 'claude') -> Claude CLI
    return ClaudeCliLLM(_build_claude_client()), []


def main():
    pass

if __name__ == "__main__":
    main()
