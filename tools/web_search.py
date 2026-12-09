"""
tools/web_search.py
-------------------
Tool pencarian web menggunakan DuckDuckGo (gratis, tanpa API key).
Mengembalikan hanya URL asli (http/https absolut), membuang redirect/ad tracker.
"""

from crewai.tools import tool


def _run_ddg(query: str, max_results: int = 8) -> list:
    """
    Cari via DuckDuckGo dan FILTER hanya URL asli.
    Redirect link (path relatif '/go/...', '/url?...', adclick) dibuang.
    Return: list of dict {title, href, body}.
    """
    DDGS = None
    try:
        from ddgs import DDGS  # paket modern
    except ImportError:
        try:
            from duckduckgo_search import DDGS  # paket lama
        except ImportError:
            raise RuntimeError(
                "Library pencarian tidak ditemukan. "
                "Jalankan: pip install ddgs"
            )

    with DDGS() as ddgs:
        # Ambil lebih banyak agar setelah filter masih cukup
        raw = list(ddgs.text(query, max_results=max_results * 2))

    clean = []
    for r in raw:
        href = (r.get("href") or r.get("url") or "").strip()
        # Tolak URL yang bukan http/https absolut
        if not (href.startswith("http://") or href.startswith("https://")):
            continue
        # Tolak redirect / ad tracker yang umum
        if any(x in href for x in (
            "/go/v1/", "/url?", "adclick", "doubleclick",
            "googleadservices", "bing.com/aclick",
        )):
            continue
        clean.append(r)
        if len(clean) >= max_results:
            break

    return clean


@tool("Cari di Web")
def web_search_tool(query: str) -> str:
    """
    Cari artikel berita di web menggunakan DuckDuckGo.
    Gunakan tool ini SETIAP KALI perlu informasi terbaru dari internet.
    Hanya mengembalikan URL http/https absolut (redirect/ad tracker dibuang).
    Input: kata kunci pencarian (string).
    Output: daftar hasil (judul, URL, ringkasan singkat) atau pesan error.
    """
    try:
        results = _run_ddg(query, max_results=8)
    except Exception as exc:
        return f"Pencarian gagal: {type(exc).__name__}: {exc}"

    if not results:
        return (
            f"Tidak ada hasil URL asli untuk '{query}'. "
            "Coba kata kunci lain atau lebih spesifik."
        )

    lines = [f"Hasil pencarian untuk: {query}", ""]
    for i, r in enumerate(results, 1):
        title = r.get("title", "(tanpa judul)")
        url = r.get("href") or r.get("url") or "(tanpa URL)"
        body = (r.get("body") or r.get("snippet") or "").strip()
        if len(body) > 250:
            body = body[:250] + "..."
        lines.append(f"{i}. {title}")
        lines.append(f"   URL: {url}")
        lines.append(f"   {body}")
        lines.append("")

    return "\n".join(lines)