"""
mp_connector.py (Fase 10 - Database)
"""
import os
from typing import Any, Dict, List, Optional, Union
from dotenv import load_dotenv
from crewai import Agent, Task, Crew, Process, BaseLLM, LLM
from langchain_claude_cli import ChatClaudeCli

from hardening import setup_logging
# HANYA import dari db_actions (tidak ada lagi tulis_rencana_eksekusi)
from tools.db_actions import (
    baca_data_toko, hitung_metrik_sku, baca_riwayat_sku, jalankan_tindakan
)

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
    # Hanya 4 tool database ini yang dipakai
    return [baca_data_toko, hitung_metrik_sku, baca_riwayat_sku, jalankan_tindakan]

def _build_llm_and_tools():
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()
    if provider == "groq":
        return LLM(model=os.getenv("GROQ_MODEL", "groq/openai/gpt-oss-20b"), api_key=os.getenv("GROQ_API_KEY"), temperature=0.2, max_tokens=1024, num_retries=10), _all_tools()
    if provider == "gemini":
        return LLM(model=os.getenv("GEMINI_MODEL", "gemini/gemini-3.5-flash-lite"), api_key=os.getenv("GEMINI_API_KEY"), temperature=0.2, max_tokens=1024, num_retries=10), _all_tools()
    return ClaudeCliLLM(_build_claude_client()), []

def main():
    pass

if __name__ == "__main__":
    main()